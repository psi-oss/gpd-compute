"""Build a canonical executable form for a submission and content-hash it.

The hash is taken over the AST-normalized source, so reformatting, comments, and
whitespace do not change it, but a change in executed logic does. This lets a
consumer require a backing executed-cell hash and re-confirm it independently of
the returned values (anti-fabrication).
"""

from __future__ import annotations

import ast
import hashlib

from gpd_compute.types import Submission


def build_evaluator_source(submission: Submission) -> str:
    """Return Python source defining ``evaluate(**_inputs)`` for the submission."""
    if submission.kind == "evaluator_source":
        return submission.body
    binds = "".join(f"    {name} = _inputs[{name!r}]\n" for name in submission.declared_inputs)
    return f"def evaluate(**_inputs):\n{binds}    return ({submission.body})\n"


def canonical_source(source: str) -> str:
    """Return an AST-normalized form of the source (raises SyntaxError if invalid)."""
    tree = ast.parse(source)
    return ast.unparse(tree)


def content_hash(source: str) -> str:
    """Return ``sha256:<hex>`` over the canonical source."""
    canonical = canonical_source(source)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"
