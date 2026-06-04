"""Child-process entry point that executes one evaluator with no network access.

Invoked as ``python -m gpd_compute._restricted_runtime``. Reads a JSON request
from stdin, executes the (already AST-validated) evaluator source against a
curated numeric namespace with restricted builtins and no network, and writes a
JSON response to stdout. Resource limits (CPU/memory/file size) and the wall
clock are enforced by the parent (see ``sandbox.py``).
"""

from __future__ import annotations

import json
import socket
import sys
from typing import Any


def _disable_network() -> None:
    def _blocked(*_args: object, **_kwargs: object) -> Any:
        raise OSError("network access is disabled in the gpd-compute sandbox")

    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]
    if hasattr(socket, "create_server"):
        socket.create_server = _blocked  # type: ignore[assignment]


def _numeric_namespace(precision_digits: int) -> dict[str, Any]:
    import mpmath
    import numpy as np

    mpmath.mp.dps = precision_digits
    names = [
        "mpf", "mpc", "pi", "e", "sqrt", "exp", "log", "sin", "cos", "tan",
        "sinh", "cosh", "tanh", "atan", "asin", "acos", "gamma", "loggamma",
        "factorial", "binomial", "besselj", "bessely", "besseli", "besselk",
        "hyp2f1", "hyp1f1", "zeta", "erf", "erfc", "ellipk", "ellipe",
        "polylog", "digamma", "quad", "quadosc", "nsum", "inf", "mpmathify",
        "re", "im", "fabs", "power",
    ]
    namespace: dict[str, Any] = {name: getattr(mpmath, name) for name in names if hasattr(mpmath, name)}
    namespace["mp"] = mpmath.mp
    namespace["np"] = np
    namespace["abs"] = abs
    return namespace


_SAFE_BUILTINS = {
    "abs": abs, "min": min, "max": max, "sum": sum, "len": len, "range": range,
    "float": float, "int": int, "complex": complex, "round": round, "pow": pow,
    "divmod": divmod, "enumerate": enumerate, "zip": zip, "map": map, "filter": filter,
    "sorted": sorted, "list": list, "tuple": tuple, "dict": dict, "set": set,
    "bool": bool, "str": str, "True": True, "False": False, "None": None,
}


def _run(request: dict[str, Any]) -> dict[str, Any]:
    import mpmath

    precision = int(request.get("precision_digits", 30))
    source = str(request["source"])
    sample_points = request.get("sample_points", [])

    namespace = _numeric_namespace(precision)
    namespace["__builtins__"] = _SAFE_BUILTINS
    exec(compile(source, "<evaluator>", "exec"), namespace)  # noqa: S102 - sandboxed namespace
    evaluate = namespace.get("evaluate")
    if not callable(evaluate):
        return {"status": "rejected", "diagnostics": ["evaluator source did not define a callable 'evaluate'"]}

    values: list[dict[str, Any]] = []
    for point in sample_points:
        label = str(point.get("label", ""))
        bindings_raw = point.get("bindings", {})
        try:
            bindings = {str(k): mpmath.mpmathify(str(v)) for k, v in bindings_raw.items()}
            result = mpmath.mpmathify(evaluate(**bindings))
            values.append(
                {
                    "label": label,
                    "value": mpmath.nstr(result, precision),
                    "real": float(mpmath.re(result)),
                    "imag": float(mpmath.im(result)),
                    "error": None,
                }
            )
        except Exception as exc:  # per-point failure is data, not a crash
            values.append({"label": label, "value": None, "real": None, "imag": None, "error": f"{type(exc).__name__}: {exc}"})

    return {"status": "evaluated", "values": values, "precision_digits": precision}


def main() -> None:
    _disable_network()
    try:
        request = json.loads(sys.stdin.read())
        response = _run(request)
    except Exception as exc:
        response = {"status": "rejected", "diagnostics": [f"{type(exc).__name__}: {exc}"]}
    sys.stdout.write(json.dumps(response))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
