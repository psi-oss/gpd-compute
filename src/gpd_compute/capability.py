"""v1 capability routing: which claim classes have a constructible numeric oracle.

Honest scoping: gpd-compute v1 can reliably evaluate closed-form expressions,
definite integrals/series, special-function identities, asymptotic/limiting
behavior, and dimensionless ratios. It explicitly declines (``no_oracle_yet``)
the classes where an independent numeric evaluator is not soundly constructible
yet — interacting-QFT path integrals, GR-tensor canonicalization, and anything
requiring symbolic canonicalization the sandbox cannot reduce to a number.
"""

from __future__ import annotations

from gpd_compute.types import TypedRestatement

_SUPPORTED_KINDS = frozenset(
    {"scalar", "closed_form", "integral", "series", "special_function", "asymptotic", "dimensionless", "ratio"}
)

_NO_ORACLE_MARKERS = (
    "path integral",
    "functional integral",
    "non-perturbative",
    "nonperturbative",
    "tensor canonicaliz",
    "index contraction identity",
    "gauge orbit",
    "symbolic canonicaliz",
    "operator product expansion proof",
)


def classify(restatement: TypedRestatement) -> tuple[str, bool, str]:
    """Return ``(capability_class, supported, reason)`` for a typed restatement."""
    haystack = f"{restatement.observable_kind} {restatement.statement}".lower()

    for marker in _NO_ORACLE_MARKERS:
        if marker in haystack:
            return (
                "no_oracle_yet",
                False,
                f"no independent numeric evaluator is constructible in v1 for '{marker}'-class quantities",
            )

    kind = restatement.observable_kind.strip().lower()
    if kind in _SUPPORTED_KINDS:
        return (kind, True, "an independent numeric evaluator is constructible for this quantity class")

    # Unknown kind: allow an attempt but flag it; the evaluator still has to run.
    return (
        "general_numeric",
        True,
        "treated as a general numeric quantity; evaluation will confirm whether an evaluator runs",
    )
