from __future__ import annotations

import pytest

from gpd_compute.capability import classify
from gpd_compute.evaluator import evaluate_submission
from gpd_compute.hashing import build_evaluator_source, content_hash
from gpd_compute.types import SamplePoint, Submission, TypedRestatement
from gpd_compute.validation import EvaluatorValidationError, validate_source


def _points(n: int, symbol: str = "x") -> list[SamplePoint]:
    return [SamplePoint(label=f"p{i}", bindings={symbol: i + 1}) for i in range(n)]


def test_hash_stable_under_reformatting() -> None:
    a = Submission(kind="expression", body="x**2 + 1", declared_inputs=["x"])
    b = Submission(kind="expression", body="(x ** 2) + 1", declared_inputs=["x"])
    assert content_hash(build_evaluator_source(a)) == content_hash(build_evaluator_source(b))


def test_hash_changes_with_logic() -> None:
    a = Submission(kind="expression", body="x**2", declared_inputs=["x"])
    b = Submission(kind="expression", body="x**3", declared_inputs=["x"])
    assert content_hash(build_evaluator_source(a)) != content_hash(build_evaluator_source(b))


def test_validation_rejects_import() -> None:
    with pytest.raises(EvaluatorValidationError):
        validate_source("import os\ndef evaluate(**i):\n    return 1\n")


def test_validation_rejects_dunder_and_open() -> None:
    with pytest.raises(EvaluatorValidationError):
        validate_source("def evaluate(**i):\n    return ().__class__\n")
    with pytest.raises(EvaluatorValidationError):
        validate_source("def evaluate(**i):\n    return open('/etc/passwd')\n")


def test_validation_requires_evaluate() -> None:
    with pytest.raises(EvaluatorValidationError):
        validate_source("def other():\n    return 1\n")


def test_capability_no_oracle_for_path_integral() -> None:
    cls, supported, _ = classify(
        TypedRestatement(observable_kind="scalar", statement="interacting QFT path integral amplitude")
    )
    assert cls == "no_oracle_yet"
    assert supported is False


def test_capability_supports_special_function() -> None:
    cls, supported, _ = classify(TypedRestatement(observable_kind="special_function", statement="Bessel J0"))
    assert supported is True


def test_evaluate_polynomial_matches_expected() -> None:
    submission = Submission(kind="expression", body="x**2 + 1", declared_inputs=["x"])
    envelope = evaluate_submission(submission, _points(3), precision_digits=20)
    assert envelope.status == "evaluated"
    assert envelope.evaluator_hash and envelope.evaluator_hash.startswith("sha256:")
    reals = [v.real for v in envelope.values]
    assert reals == pytest.approx([2.0, 5.0, 10.0])


def test_evaluate_special_function_runs() -> None:
    submission = Submission(kind="expression", body="besselj(0, x)", declared_inputs=["x"])
    envelope = evaluate_submission(submission, _points(2), precision_digits=20)
    assert envelope.status == "evaluated"
    assert all(v.error is None for v in envelope.values)


def test_evaluator_source_attempting_import_is_rejected() -> None:
    submission = Submission(
        kind="evaluator_source",
        body="import socket\ndef evaluate(**i):\n    return socket.gethostname()\n",
    )
    envelope = evaluate_submission(submission, _points(1), precision_digits=20)
    assert envelope.status == "rejected"
