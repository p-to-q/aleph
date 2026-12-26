"""Fail-closed simultaneous confirmation for Pilot A.

This module is deliberately independent of the model/search engine.  A Pilot A
confirmation is a fixed candidate-by-constraint matrix.  Every cell has the
same pre-declared number of fresh samples and an evidence digest.  The
Bonferroni-adjusted Hoeffding interval is used only as a conservative,
distribution-free decision rule.  It gives a simultaneous coverage statement
for the whole matrix without importing SciPy or silently dropping incomplete
cells.

The result is a receipt, not a claim about a population outside the declared
confirmation protocol.  ``confirmed`` means the lower bound is at least the
declared threshold for every constraint of that candidate.  ``rejected`` means
one constraint's upper bound is below the threshold.  Anything incomplete or
between those bounds is ``indeterminate``.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, is_digest


STATISTICS_SCHEMA = "aleph-pilot-a-confirmation/0.1.0"
POLICY_SCHEMA = "aleph-pilot-a-confirmation-policy/0.1.0"
CELL_SCHEMA = "aleph-pilot-a-confirmation-cell/0.1.0"
OUTCOMES = ("confirmed", "rejected", "indeterminate")


class ConfirmationError(ValueError):
    """Raised when a confirmation plan, matrix, or receipt is invalid."""


def _mapping(value: Any, where: str) -> dict:
    if not isinstance(value, dict):
        raise ConfirmationError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise ConfirmationError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ConfirmationError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise ConfirmationError(f"{where}.{key}: expected a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise ConfirmationError(f"{where}.{key}: expected a sha256:<64 hex> digest")
    return item


def _integer(value: Mapping[str, Any], key: str, where: str, *, minimum: int = 0) -> int:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, int) or item < minimum:
        raise ConfirmationError(f"{where}.{key}: expected an integer >= {minimum}")
    return item


def _probability(value: Mapping[str, Any], key: str, where: str, *, strict: bool = False) -> float:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(float(item)):
        raise ConfirmationError(f"{where}.{key}: expected a finite probability")
    result = float(item)
    if strict:
        valid = 0.0 < result < 1.0
    else:
        valid = 0.0 <= result <= 1.0
    if not valid:
        bound = "between 0 and 1" if not strict else "strictly between 0 and 1"
        raise ConfirmationError(f"{where}.{key}: expected a probability {bound}")
    return result


def _ids(value: Any, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ConfirmationError(f"{where}: expected a non-empty list")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item:
            raise ConfirmationError(f"{where}[{index}]: expected a non-empty string")
        if item in result:
            raise ConfirmationError(f"{where}: duplicate id {item!r}")
        result.append(item)
    return tuple(result)


@dataclass(frozen=True)
class ConfirmationPolicy:
    """Pre-registered matrix and decision rule.

    ``alpha`` is the family-wise error budget.  The implementation allocates
    ``alpha / (len(candidate_ids) * len(constraint_ids))`` to each cell.
    ``threshold`` is the minimum pass probability required by every constraint.
    ``sample_count`` is exact for every cell, including rejected cells.
    """

    policy_id: str
    candidate_ids: tuple[str, ...]
    constraint_ids: tuple[str, ...]
    sample_count: int
    threshold: float
    alpha: float

    def __post_init__(self) -> None:
        if not self.policy_id:
            raise ConfirmationError("policy_id: expected a non-empty string")
        if not isinstance(self.policy_id, str):
            raise ConfirmationError("policy_id: expected a non-empty string")
        if not isinstance(self.candidate_ids, (tuple, list)):
            raise ConfirmationError("candidate_ids: expected a sequence of unique non-empty ids")
        if not isinstance(self.constraint_ids, (tuple, list)):
            raise ConfirmationError("constraint_ids: expected a sequence of unique non-empty ids")
        candidate_ids = tuple(self.candidate_ids)
        constraint_ids = tuple(self.constraint_ids)
        if any(not isinstance(item, str) or not item for item in candidate_ids):
            raise ConfirmationError("candidate_ids: expected unique non-empty ids")
        if any(not isinstance(item, str) or not item for item in constraint_ids):
            raise ConfirmationError("constraint_ids: expected unique non-empty ids")
        if not candidate_ids or len(set(candidate_ids)) != len(candidate_ids):
            raise ConfirmationError("candidate_ids: expected unique non-empty ids")
        if not constraint_ids or len(set(constraint_ids)) != len(constraint_ids):
            raise ConfirmationError("constraint_ids: expected unique non-empty ids")
        if isinstance(self.sample_count, bool) or not isinstance(self.sample_count, int) or self.sample_count < 1:
            raise ConfirmationError("sample_count: expected an integer >= 1")
        if isinstance(self.threshold, bool) or not isinstance(self.threshold, (int, float)) or not math.isfinite(float(self.threshold)):
            raise ConfirmationError("threshold: expected a probability between 0 and 1")
        if not 0.0 <= self.threshold <= 1.0:
            raise ConfirmationError("threshold: expected a probability between 0 and 1")
        if isinstance(self.alpha, bool) or not isinstance(self.alpha, (int, float)) or not math.isfinite(float(self.alpha)):
            raise ConfirmationError("alpha: expected a probability strictly between 0 and 1")
        if not 0.0 < self.alpha < 1.0:
            raise ConfirmationError("alpha: expected a probability strictly between 0 and 1")
        object.__setattr__(self, "candidate_ids", candidate_ids)
        object.__setattr__(self, "constraint_ids", constraint_ids)
        object.__setattr__(self, "threshold", float(self.threshold))
        object.__setattr__(self, "alpha", float(self.alpha))

    @property
    def cell_count(self) -> int:
        return len(self.candidate_ids) * len(self.constraint_ids)

    @property
    def per_cell_alpha(self) -> float:
        return self.alpha / self.cell_count

    @property
    def policy_digest(self) -> str:
        return digest(self.to_canonical())

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": POLICY_SCHEMA,
            "policyId": self.policy_id,
            "candidateIds": list(self.candidate_ids),
            "constraintIds": list(self.constraint_ids),
            "sampleCount": self.sample_count,
            "threshold": self.threshold,
            "alpha": self.alpha,
        }


@dataclass(frozen=True)
class ConfirmationCell:
    """One fixed matrix cell backed by an immutable sample-set digest."""

    candidate_id: str
    constraint_id: str
    pass_count: int
    sample_count: int
    evidence_digest: str

    def __post_init__(self) -> None:
        if not isinstance(self.candidate_id, str) or not self.candidate_id:
            raise ConfirmationError("candidate_id: expected a non-empty string")
        if not isinstance(self.constraint_id, str) or not self.constraint_id:
            raise ConfirmationError("constraint_id: expected a non-empty string")
        if isinstance(self.pass_count, bool) or not isinstance(self.pass_count, int) or self.pass_count < 0:
            raise ConfirmationError("pass_count: expected a non-negative integer")
        if isinstance(self.sample_count, bool) or not isinstance(self.sample_count, int) or self.sample_count < 0:
            raise ConfirmationError("sample_count: expected a non-negative integer")
        if self.pass_count > self.sample_count:
            raise ConfirmationError("pass_count: cannot exceed sample_count")
        if not is_digest(self.evidence_digest):
            raise ConfirmationError("evidence_digest: expected a sha256:<64 hex> digest")

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": CELL_SCHEMA,
            "candidateId": self.candidate_id,
            "constraintId": self.constraint_id,
            "passCount": self.pass_count,
            "sampleCount": self.sample_count,
            "evidenceDigest": self.evidence_digest,
        }


@dataclass(frozen=True)
class CellResult:
    candidate_id: str
    constraint_id: str
    pass_count: int
    sample_count: int
    lower_bound: float
    upper_bound: float
    outcome: str
    evidence_digest: str

    def to_canonical(self) -> dict[str, Any]:
        return {
            "candidateId": self.candidate_id,
            "constraintId": self.constraint_id,
            "passCount": self.pass_count,
            "sampleCount": self.sample_count,
            "lowerBound": self.lower_bound,
            "upperBound": self.upper_bound,
            "outcome": self.outcome,
            "evidenceDigest": self.evidence_digest,
        }


@dataclass(frozen=True)
class CandidateResult:
    candidate_id: str
    outcome: str
    confirmed_constraints: tuple[str, ...]
    rejected_constraints: tuple[str, ...]
    indeterminate_constraints: tuple[str, ...]

    def to_canonical(self) -> dict[str, Any]:
        return {
            "candidateId": self.candidate_id,
            "outcome": self.outcome,
            "confirmedConstraints": list(self.confirmed_constraints),
            "rejectedConstraints": list(self.rejected_constraints),
            "indeterminateConstraints": list(self.indeterminate_constraints),
        }


@dataclass(frozen=True)
class ConfirmationReceipt:
    policy: ConfirmationPolicy
    cells: tuple[CellResult, ...]
    candidates: tuple[CandidateResult, ...]
    complete: bool

    def to_canonical(self) -> dict[str, Any]:
        body = {
            "schema": STATISTICS_SCHEMA,
            "policy": self.policy.to_canonical(),
            "policyDigest": self.policy.policy_digest,
            "familywiseAlpha": self.policy.alpha,
            "perCellAlpha": self.policy.per_cell_alpha,
            "complete": self.complete,
            "cells": [cell.to_canonical() for cell in self.cells],
            "candidates": [candidate.to_canonical() for candidate in self.candidates],
        }
        return body

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())

    @property
    def confirmed_candidate_ids(self) -> tuple[str, ...]:
        return tuple(item.candidate_id for item in self.candidates if item.outcome == "confirmed")


def _bounds(pass_count: int, sample_count: int, per_cell_alpha: float) -> tuple[float, float]:
    """Return a simultaneous-coverage Hoeffding interval for one cell."""
    if sample_count == 0:
        return 0.0, 1.0
    estimate = pass_count / sample_count
    radius = math.sqrt(math.log(2.0 / per_cell_alpha) / (2.0 * sample_count))
    return max(0.0, estimate - radius), min(1.0, estimate + radius)


def _cell_result(policy: ConfirmationPolicy, cell: ConfirmationCell) -> CellResult:
    lower, upper = _bounds(cell.pass_count, cell.sample_count, policy.per_cell_alpha)
    if cell.sample_count != policy.sample_count:
        outcome = "indeterminate"
    elif lower >= policy.threshold:
        outcome = "confirmed"
    elif upper < policy.threshold:
        outcome = "rejected"
    else:
        outcome = "indeterminate"
    return CellResult(
        candidate_id=cell.candidate_id,
        constraint_id=cell.constraint_id,
        pass_count=cell.pass_count,
        sample_count=cell.sample_count,
        lower_bound=lower,
        upper_bound=upper,
        outcome=outcome,
        evidence_digest=cell.evidence_digest,
    )


def evaluate_confirmation(policy: ConfirmationPolicy, cells: Sequence[ConfirmationCell]) -> ConfirmationReceipt:
    """Evaluate the exact declared matrix and return a canonical receipt.

    Missing cells, duplicate cells, unknown IDs, out-of-range counts, and
    mismatched sample counts raise.  Callers that have a not-yet-finished run
    should pass a cell with the declared evidence digest only after the sample
    set is materialized.  The receipt then remains explicitly indeterminate
    for an incomplete cell instead of silently treating it as a failure.
    """
    if not isinstance(policy, ConfirmationPolicy):
        raise ConfirmationError("policy: expected ConfirmationPolicy")
    if not isinstance(cells, Sequence) or isinstance(cells, (str, bytes)):
        raise ConfirmationError("cells: expected a sequence of ConfirmationCell values")
    expected = {(candidate, constraint) for candidate in policy.candidate_ids for constraint in policy.constraint_ids}
    seen: set[tuple[str, str]] = set()
    parsed: list[ConfirmationCell] = []
    for index, cell in enumerate(cells):
        if not isinstance(cell, ConfirmationCell):
            raise ConfirmationError(f"cells[{index}]: expected ConfirmationCell")
        key = (cell.candidate_id, cell.constraint_id)
        if key not in expected:
            raise ConfirmationError(f"cells[{index}]: unknown matrix cell {key!r}")
        if key in seen:
            raise ConfirmationError(f"cells[{index}]: duplicate matrix cell {key!r}")
        if not is_digest(cell.evidence_digest):
            raise ConfirmationError(f"cells[{index}].evidence_digest: expected a sha256:<64 hex> digest")
        seen.add(key)
        parsed.append(cell)
    missing = sorted(expected - seen)
    if missing:
        raise ConfirmationError(f"missing matrix cell(s): {missing!r}")

    # Canonical matrix order is declaration order, independent of caller order.
    by_key = {(cell.candidate_id, cell.constraint_id): cell for cell in parsed}
    ordered_cells: list[CellResult] = []
    candidate_results: list[CandidateResult] = []
    for candidate_id in policy.candidate_ids:
        candidate_cells = []
        for constraint_id in policy.constraint_ids:
            result = _cell_result(policy, by_key[(candidate_id, constraint_id)])
            candidate_cells.append(result)
            ordered_cells.append(result)
        confirmed = tuple(item.constraint_id for item in candidate_cells if item.outcome == "confirmed")
        rejected = tuple(item.constraint_id for item in candidate_cells if item.outcome == "rejected")
        indeterminate = tuple(item.constraint_id for item in candidate_cells if item.outcome == "indeterminate")
        if rejected:
            outcome = "rejected"
        elif not indeterminate and len(confirmed) == len(policy.constraint_ids):
            outcome = "confirmed"
        else:
            outcome = "indeterminate"
        candidate_results.append(CandidateResult(candidate_id, outcome, confirmed, rejected, indeterminate))
    complete = all(cell.sample_count == policy.sample_count for cell in ordered_cells)
    return ConfirmationReceipt(policy, tuple(ordered_cells), tuple(candidate_results), complete)


def policy_from_canonical(value: Any) -> ConfirmationPolicy:
    mapping = _mapping(value, "policy")
    required = ("schema", "policyId", "candidateIds", "constraintIds", "sampleCount", "threshold", "alpha")
    _fields(mapping, required, "policy")
    if mapping["schema"] != POLICY_SCHEMA:
        raise ConfirmationError(f"policy.schema: expected {POLICY_SCHEMA!r}")
    return ConfirmationPolicy(
        policy_id=_string(mapping, "policyId", "policy"),
        candidate_ids=_ids(mapping["candidateIds"], "policy.candidateIds"),
        constraint_ids=_ids(mapping["constraintIds"], "policy.constraintIds"),
        sample_count=_integer(mapping, "sampleCount", "policy", minimum=1),
        threshold=_probability(mapping, "threshold", "policy"),
        alpha=_probability(mapping, "alpha", "policy", strict=True),
    )


def cell_from_canonical(value: Any, position: int = 0) -> ConfirmationCell:
    where = f"cells[{position}]"
    mapping = _mapping(value, where)
    required = ("schema", "candidateId", "constraintId", "passCount", "sampleCount", "evidenceDigest")
    _fields(mapping, required, where)
    if mapping["schema"] != CELL_SCHEMA:
        raise ConfirmationError(f"{where}.schema: expected {CELL_SCHEMA!r}")
    cell = ConfirmationCell(
        candidate_id=_string(mapping, "candidateId", where),
        constraint_id=_string(mapping, "constraintId", where),
        pass_count=_integer(mapping, "passCount", where),
        sample_count=_integer(mapping, "sampleCount", where),
        evidence_digest=_digest(mapping, "evidenceDigest", where),
    )
    if cell.pass_count > cell.sample_count:
        raise ConfirmationError(f"{where}.passCount: cannot exceed sampleCount")
    return cell


def canonical_receipt(value: Any) -> dict[str, Any]:
    """Parse and canonicalize a receipt body, rejecting unsupported fields."""
    mapping = _mapping(value, "receipt")
    required = (
        "schema",
        "policy",
        "policyDigest",
        "familywiseAlpha",
        "perCellAlpha",
        "complete",
        "cells",
        "candidates",
    )
    _fields(mapping, required, "receipt")
    if mapping["schema"] != STATISTICS_SCHEMA:
        raise ConfirmationError(f"receipt.schema: expected {STATISTICS_SCHEMA!r}")
    policy = policy_from_canonical(mapping["policy"])
    if mapping["policyDigest"] != policy.policy_digest:
        raise ConfirmationError("receipt.policyDigest: does not match policy")
    if mapping["familywiseAlpha"] != policy.alpha:
        raise ConfirmationError("receipt.familywiseAlpha: does not match policy alpha")
    if mapping["perCellAlpha"] != policy.per_cell_alpha:
        raise ConfirmationError("receipt.perCellAlpha: does not match policy")
    if not isinstance(mapping["complete"], bool):
        raise ConfirmationError("receipt.complete: expected a boolean")
    raw_cells = mapping["cells"]
    if not isinstance(raw_cells, list):
        raise ConfirmationError("receipt.cells: expected a list")
    cells = []
    for index, item in enumerate(raw_cells):
        cell_mapping = _mapping(item, f"cells[{index}]")
        required_cell = (
            "candidateId",
            "constraintId",
            "passCount",
            "sampleCount",
            "lowerBound",
            "upperBound",
            "outcome",
            "evidenceDigest",
        )
        _fields(cell_mapping, required_cell, f"cells[{index}]")
        outcome = _string(cell_mapping, "outcome", f"cells[{index}]")
        if outcome not in OUTCOMES:
            raise ConfirmationError(f"cells[{index}].outcome: expected one of {OUTCOMES!r}")
        cells.append(
            ConfirmationCell(
                candidate_id=_string(cell_mapping, "candidateId", f"cells[{index}]"),
                constraint_id=_string(cell_mapping, "constraintId", f"cells[{index}]"),
                pass_count=_integer(cell_mapping, "passCount", f"cells[{index}]"),
                sample_count=_integer(cell_mapping, "sampleCount", f"cells[{index}]"),
                evidence_digest=_digest(cell_mapping, "evidenceDigest", f"cells[{index}]"),
            )
        )
        if cells[-1].pass_count > cells[-1].sample_count:
            raise ConfirmationError(f"cells[{index}].passCount: cannot exceed sampleCount")
    receipt = evaluate_confirmation(policy, cells)
    expected_cells = [cell.to_canonical() for cell in receipt.cells]
    if raw_cells != expected_cells:
        raise ConfirmationError("receipt.cells: does not match matrix")
    if mapping["complete"] != receipt.complete:
        raise ConfirmationError("receipt.complete: does not match matrix")
    raw_candidates = mapping["candidates"]
    if not isinstance(raw_candidates, list):
        raise ConfirmationError("receipt.candidates: expected a list")
    expected_candidates = [candidate.to_canonical() for candidate in receipt.candidates]
    if raw_candidates != expected_candidates:
        raise ConfirmationError("receipt.candidates: does not match matrix")
    return receipt.to_canonical()


def receipt_from_canonical(value: Any) -> ConfirmationReceipt:
    """Parse a receipt declaration and deterministically recompute all results."""
    body = canonical_receipt(value)
    policy = policy_from_canonical(body["policy"])
    cells = []
    for index, cell in enumerate(body["cells"]):
        cells.append(
            ConfirmationCell(
                candidate_id=cell["candidateId"],
                constraint_id=cell["constraintId"],
                pass_count=cell["passCount"],
                sample_count=cell["sampleCount"],
                evidence_digest=cell["evidenceDigest"],
            )
        )
    return evaluate_confirmation(policy, cells)


__all__ = [
    "CELL_SCHEMA",
    "OUTCOMES",
    "POLICY_SCHEMA",
    "STATISTICS_SCHEMA",
    "CandidateResult",
    "CellResult",
    "ConfirmationCell",
    "ConfirmationError",
    "ConfirmationPolicy",
    "ConfirmationReceipt",
    "canonical_receipt",
    "cell_from_canonical",
    "evaluate_confirmation",
    "policy_from_canonical",
    "receipt_from_canonical",
]
