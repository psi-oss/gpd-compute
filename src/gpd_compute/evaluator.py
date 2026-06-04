"""High-level evaluation: validate -> hash -> run in sandbox -> envelope."""

from __future__ import annotations

from gpd_compute.hashing import build_evaluator_source, content_hash
from gpd_compute.sandbox import run_evaluator
from gpd_compute.types import EvalEnvelope, PointValue, SamplePoint, Submission
from gpd_compute.validation import EvaluatorValidationError, validate_source


def evaluate_submission(
    submission: Submission,
    sample_points: list[SamplePoint],
    *,
    precision_digits: int,
    timeout_seconds: int = 5,
) -> EvalEnvelope:
    """Validate, hash, and sandbox-evaluate a submission at the sample points."""
    try:
        source = build_evaluator_source(submission)
    except SyntaxError as exc:
        return EvalEnvelope(status="rejected", diagnostics=[f"invalid expression: {exc}"])

    try:
        validate_source(source)
    except EvaluatorValidationError as exc:
        return EvalEnvelope(status="rejected", diagnostics=[str(exc)])

    try:
        evaluator_hash = content_hash(source)
    except SyntaxError as exc:
        return EvalEnvelope(status="rejected", diagnostics=[f"could not canonicalize source: {exc}"])

    raw = run_evaluator(
        source,
        [point.model_dump() for point in sample_points],
        precision_digits,
        timeout_seconds=timeout_seconds,
    )
    if raw.get("status") != "evaluated":
        return EvalEnvelope(
            status="rejected",
            evaluator_hash=evaluator_hash,
            precision_digits=precision_digits,
            diagnostics=list(raw.get("diagnostics", ["sandbox evaluation failed"])),
        )

    values = [PointValue(**value) for value in raw.get("values", [])]
    return EvalEnvelope(
        status="evaluated",
        values=values,
        evaluator_hash=evaluator_hash,
        precision_digits=raw.get("precision_digits", precision_digits),
        capability_class="numeric",
        diagnostics=[],
    )
