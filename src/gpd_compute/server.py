"""FastMCP server exposing the no-network numeric oracle tools.

Tools (all read-only / deterministic):
- ``evaluate_expression``: evaluate a submission at sample points; returns values
  plus a content hash of the executed source.
- ``evaluator_hash``: hash-only (no execution) so a consumer can re-confirm a
  returned hash corresponds to the source.
- ``probe_capability``: cheap pre-check returning whether v1 can build an oracle
  for a quantity class (lets callers route to INCONCLUSIVE fast).
- ``describe_runtime``: static self-description (asserts ``no_network``).
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from gpd_compute import __version__
from gpd_compute.capability import classify
from gpd_compute.evaluator import evaluate_submission
from gpd_compute.hashing import build_evaluator_source, canonical_source, content_hash
from gpd_compute.sandbox import DEFAULT_MAX_MEMORY_MB, DEFAULT_TIMEOUT_SECONDS, MAX_TIMEOUT_SECONDS
from gpd_compute.types import (
    DEFAULT_PRECISION_DIGITS,
    MAX_PRECISION_DIGITS,
    EvalEnvelope,
    SamplePoint,
    Submission,
    TypedRestatement,
)
from gpd_compute.validation import EvaluatorValidationError, validate_source

mcp = FastMCP("gpd-compute")

_ALLOWED_MODULES = ("math", "cmath", "mpmath", "numpy")
_ALLOWED_BUILTINS = ("abs", "min", "max", "sum", "len", "range", "float", "int", "complex", "round", "pow")


def _clamp_precision(precision: int | None) -> int:
    if not isinstance(precision, int) or precision <= 0:
        return DEFAULT_PRECISION_DIGITS
    return min(precision, MAX_PRECISION_DIGITS)


@mcp.tool()
def evaluate_expression(
    submission: dict[str, Any],
    sample_points: list[dict[str, Any]],
    precision: int = DEFAULT_PRECISION_DIGITS,
) -> dict[str, Any]:
    """Evaluate an agent-authored expression/evaluator at the given sample points.

    Returns an envelope with per-point decimal values, the executed-source
    content hash, and diagnostics. No network access; bounded time and memory.
    """
    try:
        parsed = Submission.model_validate(submission)
        points = [SamplePoint.model_validate(point) for point in sample_points]
    except Exception as exc:
        return EvalEnvelope(status="rejected", diagnostics=[f"invalid request: {exc}"]).model_dump()

    if not points:
        return EvalEnvelope(status="rejected", diagnostics=["sample_points must be non-empty"]).model_dump()

    envelope = evaluate_submission(parsed, points, precision_digits=_clamp_precision(precision))
    return envelope.model_dump()


@mcp.tool()
def evaluator_hash(submission: dict[str, Any]) -> dict[str, Any]:
    """Return the content hash of a submission's executed source without running it."""
    try:
        parsed = Submission.model_validate(submission)
        source = build_evaluator_source(parsed)
        validate_source(source)
        return {
            "evaluator_hash": content_hash(source),
            "normalized_source_preview": canonical_source(source)[:400],
        }
    except (EvaluatorValidationError, SyntaxError) as exc:
        return {"evaluator_hash": None, "error": str(exc)}
    except Exception as exc:
        return {"evaluator_hash": None, "error": f"invalid submission: {exc}"}


@mcp.tool()
def probe_capability(restatement: dict[str, Any]) -> dict[str, Any]:
    """Return whether v1 can construct a numeric oracle for a quantity class."""
    try:
        parsed = TypedRestatement.model_validate(restatement)
    except Exception as exc:
        return {"capability_class": "unknown", "supported": False, "reason": f"invalid restatement: {exc}"}
    capability_class, supported, reason = classify(parsed)
    return {"capability_class": capability_class, "supported": supported, "reason": reason}


@mcp.tool()
def describe_runtime() -> dict[str, Any]:
    """Static self-description of the sandbox (asserts no_network)."""
    return {
        "version": __version__,
        "no_network": True,
        "allowed_modules": list(_ALLOWED_MODULES),
        "builtins_allowed": list(_ALLOWED_BUILTINS),
        "default_timeout_seconds": DEFAULT_TIMEOUT_SECONDS,
        "max_timeout_seconds": MAX_TIMEOUT_SECONDS,
        "max_memory_mb": DEFAULT_MAX_MEMORY_MB,
        "default_precision_digits": DEFAULT_PRECISION_DIGITS,
        "max_precision_digits": MAX_PRECISION_DIGITS,
    }


def main() -> None:
    """Console entry point: run the gpd-compute MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
