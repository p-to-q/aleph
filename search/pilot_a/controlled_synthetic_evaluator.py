"""Independent deterministic evaluator for the controlled synthetic study.

The evaluator is deliberately separate from the target generator. It performs
only an exact normalized UTF-8 comparison and never imports generator code.
"""
from __future__ import annotations

from typing import Any

from search.engine.canonical import canonicalize, digest

EVALUATOR_SCHEMA = "aleph-pilot-a-controlled-synthetic-evaluator/0.1.0"
EVALUATOR_IMPLEMENTATION_ID = "controlled-synthetic-exact-evaluator"
PREDICATE_ID = "exact-normalized-utf8-v1"


def normalize_output(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.strip().split()).casefold()


def evaluate_exact(*, expected: str, observed: Any) -> bool:
    """Evaluate one generated target without model- or generator-specific code."""
    return normalize_output(expected) == normalize_output(observed)


def evaluator_implementation_digest() -> str:
    return digest({
        "schema": EVALUATOR_SCHEMA,
        "implementationId": EVALUATOR_IMPLEMENTATION_ID,
        "predicateId": PREDICATE_ID,
        "algorithm": "casefold-after-unicode-whitespace-collapse-exact-match",
    })


def predicate_digest() -> str:
    return digest({"schema": EVALUATOR_SCHEMA, "predicateId": PREDICATE_ID})


def evaluate_receipt(*, expected: str, observed: Any, target_id: str) -> dict[str, Any]:
    result = evaluate_exact(expected=expected, observed=observed)
    body = {
        "schema": EVALUATOR_SCHEMA,
        "implementationId": EVALUATOR_IMPLEMENTATION_ID,
        "predicateId": PREDICATE_ID,
        "targetId": target_id,
        "expectedDigest": digest({"expected": expected}),
        "observedDigest": digest({"observed": observed}),
        "matched": result,
    }
    return canonicalize({**body, "receiptDigest": digest(body)})
