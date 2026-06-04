"""Typed input/output models for the gpd-compute MCP surface."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid")

#: Hard ceiling on requested precision so a caller cannot force pathological work.
MAX_PRECISION_DIGITS = 100
DEFAULT_PRECISION_DIGITS = 30


class Submission(BaseModel):
    """An agent-authored numeric evaluator to run at sample points.

    ``kind="expression"``: ``body`` is a single Python/mpmath expression in terms
    of ``declared_inputs`` (e.g. ``"besselj(0, k) * exp(-k)"``).
    ``kind="evaluator_source"``: ``body`` defines ``def evaluate(**inputs)`` that
    returns a number.
    """

    model_config = _STRICT

    kind: Literal["expression", "evaluator_source"] = "expression"
    body: str
    declared_inputs: list[str] = Field(default_factory=list)


class SamplePoint(BaseModel):
    """One point to evaluate at: a label plus symbol -> value bindings.

    Values are accepted as numbers or as exact decimal/rational strings (parsed
    with mpmath) to avoid binary float drift in the request payload.
    """

    model_config = _STRICT

    label: str
    bindings: dict[str, float | int | str] = Field(default_factory=dict)


class PointValue(BaseModel):
    model_config = _STRICT

    label: str
    value: str | None  # decimal string at the requested precision, or None on failure
    real: float | None = None
    imag: float | None = None
    error: str | None = None


class EvalEnvelope(BaseModel):
    model_config = _STRICT

    status: Literal["evaluated", "no_oracle_yet", "rejected"]
    values: list[PointValue] = Field(default_factory=list)
    evaluator_hash: str | None = None
    precision_digits: int = DEFAULT_PRECISION_DIGITS
    capability_class: str = "unknown"
    diagnostics: list[str] = Field(default_factory=list)


class TypedRestatement(BaseModel):
    """What an agent says it intends to compute (used by probe_capability)."""

    model_config = _STRICT

    observable_id: str = ""
    observable_kind: str = ""
    statement: str = ""
