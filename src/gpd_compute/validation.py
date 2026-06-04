"""AST allow-list validation for agent-authored evaluator source.

This is the first line of defense (the subprocess sandbox is the second): it
rejects imports, attribute access to dunder members, and calls to dangerous
builtins before any code is executed. Fail-closed: anything unrecognized that
could escape the numeric sandbox is rejected.
"""

from __future__ import annotations

import ast

_FORBIDDEN_CALL_NAMES = frozenset(
    {
        "open",
        "exec",
        "eval",
        "compile",
        "__import__",
        "globals",
        "locals",
        "vars",
        "getattr",
        "setattr",
        "delattr",
        "input",
        "exit",
        "quit",
        "breakpoint",
        "memoryview",
        "help",
    }
)

_FORBIDDEN_NODES = (
    ast.Import,
    ast.ImportFrom,
    ast.With,
    ast.AsyncWith,
    ast.AsyncFunctionDef,
    ast.Await,
    ast.Global,
    ast.Nonlocal,
    ast.Yield,
    ast.YieldFrom,
)


class EvaluatorValidationError(ValueError):
    """Raised when submitted evaluator source violates the allow-list."""


def validate_source(source: str) -> None:
    """Validate evaluator source, raising EvaluatorValidationError on any violation."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:  # noqa: TRY003 - explicit message is useful
        raise EvaluatorValidationError(f"could not parse evaluator source: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, _FORBIDDEN_NODES):
            raise EvaluatorValidationError(f"disallowed construct: {type(node).__name__}")
        if isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("__") or attr.endswith("__"):
                raise EvaluatorValidationError(f"disallowed dunder attribute access: {attr}")
        if isinstance(node, ast.Name) and (node.id.startswith("__") or node.id.endswith("__")):
            raise EvaluatorValidationError(f"disallowed dunder name: {node.id}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in _FORBIDDEN_CALL_NAMES:
                raise EvaluatorValidationError(f"disallowed call: {node.func.id}")

    has_evaluate = any(
        isinstance(node, ast.FunctionDef) and node.name == "evaluate" for node in ast.walk(tree)
    )
    if not has_evaluate:
        raise EvaluatorValidationError("evaluator source must define a function named 'evaluate'")
