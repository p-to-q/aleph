"""Fail-closed contract for block-level paired Pilot-A analyses.

This module declares the independent unit and denominator policy for a future
scientific analysis.  It does not estimate an effect, choose a margin, or run a
statistical test.  Every block is represented once, with both method outcomes,
explicit failure states, and digest-bound source records.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

BLOCK_ANALYSIS_SCHEMA = "aleph-pilot-a-block-analysis/0.1.0"
PAIR_OUTCOME_SCHEMA = "aleph-pilot-a-block-pair/0.1.0"

INDEPENDENT_UNITS = ("target_block", "tetrad")
RUN_STATUSES = (
    "completed",
    "failed",
    "blocked",
    "indeterminate",
    "timed_out",
    "invalid_output",
    "unscorable",
    "cancelled",
)
DENOMINATOR_ACTIONS = ("include", "exclude", "report_only")
MISSING_PAIR_ACTIONS = ("block", "report_only")
EFFECT_SIGNS = ("a_minus_b", "b_minus_a")


class BlockAnalysisError(ValueError):
    """Raised when a block-analysis contract is malformed or inconsistent."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BlockAnalysisError(f"{where} must be a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    required_set = set(required)
    unknown = sorted(set(value) - required_set)
    missing = sorted(required_set - set(value))
    if unknown:
        raise BlockAnalysisError(f"{where} has unknown field(s): {', '.join(unknown)}")
    if missing:
        raise BlockAnalysisError(f"{where} is missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise BlockAnalysisError(f"{where}.{key} must be a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise BlockAnalysisError(f"{where}.{key} must be a sha256 digest")
    return item


def _optional_digest(value: Mapping[str, Any], key: str, where: str) -> str | None:
    item = value[key]
    if item is not None and (not isinstance(item, str) or not is_digest(item)):
        raise BlockAnalysisError(f"{where}.{key} must be null or a sha256 digest")
    return item


def _finite_number(value: Any, where: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise BlockAnalysisError(f"{where} must be a finite number")
    result = float(value)
    if minimum is not None and result < minimum:
        raise BlockAnalysisError(f"{where} must be >= {minimum}")
    return result


@dataclass(frozen=True)
class DenominatorPolicy:
    """Explicit status handling for every possible run state."""

    mode: str
    status_actions: Mapping[str, str]
    missing_pair_action: str

    def __post_init__(self) -> None:
        if not isinstance(self.mode, str) or not self.mode:
            raise BlockAnalysisError("denominatorPolicy.mode must be a non-empty string")
        actions = dict(self.status_actions)
        if set(actions) != set(RUN_STATUSES):
            missing = sorted(set(RUN_STATUSES) - set(actions))
            extra = sorted(set(actions) - set(RUN_STATUSES))
            detail = []
            if missing:
                detail.append(f"missing statuses: {missing!r}")
            if extra:
                detail.append(f"unknown statuses: {extra!r}")
            raise BlockAnalysisError("denominatorPolicy.statusActions " + "; ".join(detail))
        if any(action not in DENOMINATOR_ACTIONS for action in actions.values()):
            raise BlockAnalysisError(
                f"denominatorPolicy.statusActions values must be one of {DENOMINATOR_ACTIONS!r}"
            )
        if self.missing_pair_action not in MISSING_PAIR_ACTIONS:
            raise BlockAnalysisError(
                f"denominatorPolicy.missingPairAction must be one of {MISSING_PAIR_ACTIONS!r}"
            )
        object.__setattr__(self, "status_actions", actions)

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "mode": self.mode,
            "statusActions": dict(self.status_actions),
            "missingPairAction": self.missing_pair_action,
        })


@dataclass(frozen=True)
class PairedOutcome:
    """One independent block with paired method outcomes."""

    independent_unit: str
    block_id: str
    method_a: str
    method_b: str
    candidate_a_id: str
    candidate_b_id: str
    status_a: str
    status_b: str
    outcome_a: float | None
    outcome_b: float | None
    source_record_digest_a: str
    source_record_digest_b: str
    source_receipt_digest_a: str | None
    source_receipt_digest_b: str | None
    source_output_digest_a: str | None
    source_output_digest_b: str | None
    evaluator_receipt_digest_a: str
    evaluator_receipt_digest_b: str
    evaluator_protocol_digest_a: str
    evaluator_protocol_digest_b: str
    included: bool
    exclusion_reason: str | None = None

    def __post_init__(self) -> None:
        if self.independent_unit not in INDEPENDENT_UNITS:
            raise BlockAnalysisError(f"pair.independentUnit must be one of {INDEPENDENT_UNITS!r}")
        for name in ("block_id", "method_a", "method_b", "candidate_a_id", "candidate_b_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise BlockAnalysisError(f"pair.{name} must be a non-empty string")
        for name in ("status_a", "status_b"):
            if getattr(self, name) not in RUN_STATUSES:
                raise BlockAnalysisError(f"pair.{name} must be one of {RUN_STATUSES!r}")
        for name in ("source_record_digest_a", "source_record_digest_b"):
            if not is_digest(getattr(self, name)):
                raise BlockAnalysisError(f"pair.{name} must be a sha256 digest")
        for name in ("source_receipt_digest_a", "source_receipt_digest_b", "source_output_digest_a", "source_output_digest_b"):
            value = getattr(self, name)
            if value is not None and not is_digest(value):
                raise BlockAnalysisError(f"pair.{name} must be null or a sha256 digest")
        for name in (
            "evaluator_receipt_digest_a", "evaluator_receipt_digest_b",
            "evaluator_protocol_digest_a", "evaluator_protocol_digest_b",
        ):
            if not is_digest(getattr(self, name)):
                raise BlockAnalysisError(f"pair.{name} must be a sha256 digest")
        if not isinstance(self.included, bool):
            raise BlockAnalysisError("pair.included must be a boolean")
        for name, status, outcome in (
            ("outcome_a", self.status_a, self.outcome_a),
            ("outcome_b", self.status_b, self.outcome_b),
        ):
            if status == "completed":
                if outcome is None:
                    raise BlockAnalysisError(f"pair.{name} is required for completed status")
                _finite_number(outcome, f"pair.{name}")
            elif outcome is not None:
                raise BlockAnalysisError(f"pair.{name} must be null when status is {status!r}")
        for suffix, status in (("a", self.status_a), ("b", self.status_b)):
            source_receipt = getattr(self, f"source_receipt_digest_{suffix}")
            source_output = getattr(self, f"source_output_digest_{suffix}")
            if status == "completed":
                if source_receipt is None or source_output is None:
                    raise BlockAnalysisError(
                        f"pair.{suffix} completed status requires sourceReceiptDigest and sourceOutputDigest"
                    )
            elif source_output is not None:
                raise BlockAnalysisError(
                    f"pair.sourceOutputDigest{suffix.upper()} must be null when status is {status!r}"
                )
        if self.included:
            if self.status_a != "completed" or self.status_b != "completed":
                raise BlockAnalysisError("included pairs require completed status for both methods")
            if self.exclusion_reason is not None:
                raise BlockAnalysisError("included pairs must not carry exclusionReason")
        elif not isinstance(self.exclusion_reason, str) or not self.exclusion_reason:
            raise BlockAnalysisError("excluded pairs require a non-empty exclusionReason")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": PAIR_OUTCOME_SCHEMA,
            "independentUnit": self.independent_unit,
            "blockId": self.block_id,
            "methodA": self.method_a,
            "methodB": self.method_b,
            "candidateAId": self.candidate_a_id,
            "candidateBId": self.candidate_b_id,
            "statusA": self.status_a,
            "statusB": self.status_b,
            "outcomeA": self.outcome_a,
            "outcomeB": self.outcome_b,
            "sourceRecordDigestA": self.source_record_digest_a,
            "sourceRecordDigestB": self.source_record_digest_b,
            "sourceReceiptDigestA": self.source_receipt_digest_a,
            "sourceReceiptDigestB": self.source_receipt_digest_b,
            "sourceOutputDigestA": self.source_output_digest_a,
            "sourceOutputDigestB": self.source_output_digest_b,
            "evaluatorReceiptDigestA": self.evaluator_receipt_digest_a,
            "evaluatorReceiptDigestB": self.evaluator_receipt_digest_b,
            "evaluatorProtocolDigestA": self.evaluator_protocol_digest_a,
            "evaluatorProtocolDigestB": self.evaluator_protocol_digest_b,
            "included": self.included,
            "exclusionReason": self.exclusion_reason,
        })


@dataclass(frozen=True)
class BlockAnalysisArtifact:
    """Declared block-level analysis inputs, without an estimated result."""

    analysis_id: str
    independent_unit: str
    metric_id: str
    method_a: str
    method_b: str
    effect_sign: str
    equivalence_margin: float
    uncertainty_method: str
    uncertainty_digest: str
    denominator_policy: DenominatorPolicy
    manifest_digest: str
    archive_digest: str
    pairs: tuple[PairedOutcome, ...]
    family_map_digest: str | None = None

    def __post_init__(self) -> None:
        for name in ("analysis_id", "metric_id", "method_a", "method_b", "uncertainty_method"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise BlockAnalysisError(f"{name} must be a non-empty string")
        if self.independent_unit not in INDEPENDENT_UNITS:
            raise BlockAnalysisError(f"independent_unit must be one of {INDEPENDENT_UNITS!r}")
        if self.effect_sign not in EFFECT_SIGNS:
            raise BlockAnalysisError(f"effect_sign must be one of {EFFECT_SIGNS!r}")
        _finite_number(self.equivalence_margin, "equivalenceMargin", minimum=0.0)
        if not is_digest(self.uncertainty_digest):
            raise BlockAnalysisError("uncertainty_digest must be a sha256 digest")
        if not is_digest(self.manifest_digest) or not is_digest(self.archive_digest):
            raise BlockAnalysisError("manifest_digest and archive_digest must be sha256 digests")
        if self.family_map_digest is not None and not is_digest(self.family_map_digest):
            raise BlockAnalysisError("family_map_digest must be null or a sha256 digest")
        if not self.pairs:
            raise BlockAnalysisError("pairs must not be empty")
        seen_blocks: set[str] = set()
        for pair in self.pairs:
            if not isinstance(pair, PairedOutcome):
                raise BlockAnalysisError("pairs must contain PairedOutcome values")
            if pair.independent_unit != self.independent_unit:
                raise BlockAnalysisError("pair.independentUnit disagrees with artifact independentUnit")
            if pair.method_a != self.method_a or pair.method_b != self.method_b:
                raise BlockAnalysisError("pair methods disagree with artifact methods")
            if pair.block_id in seen_blocks:
                raise BlockAnalysisError(f"duplicate blockId {pair.block_id!r}")
            seen_blocks.add(pair.block_id)
            if pair.included:
                actions = (
                    self.denominator_policy.status_actions[pair.status_a],
                    self.denominator_policy.status_actions[pair.status_b],
                )
                if actions != ("include", "include"):
                    raise BlockAnalysisError(
                        "included pairs require denominatorPolicy action 'include' "
                        "for both method statuses"
                    )

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": BLOCK_ANALYSIS_SCHEMA,
            "analysisId": self.analysis_id,
            "independentUnit": self.independent_unit,
            "metricId": self.metric_id,
            "methodA": self.method_a,
            "methodB": self.method_b,
            "effectSign": self.effect_sign,
            "equivalenceMargin": self.equivalence_margin,
            "uncertaintyMethod": self.uncertainty_method,
            "uncertaintyDigest": self.uncertainty_digest,
            "denominatorPolicy": self.denominator_policy.to_canonical(),
            "manifestDigest": self.manifest_digest,
            "archiveDigest": self.archive_digest,
            "pairs": [pair.to_canonical() for pair in self.pairs],
        }
        if self.family_map_digest is not None:
            value["familyMapDigest"] = self.family_map_digest
        if include_digest:
            value["analysisDigest"] = digest(value)
        return canonicalize(value)

    @property
    def analysis_digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def denominator_policy_from_canonical(value: Any) -> DenominatorPolicy:
    mapping = _mapping(value, "denominatorPolicy")
    _fields(mapping, ("mode", "statusActions", "missingPairAction"), "denominatorPolicy")
    actions = _mapping(mapping["statusActions"], "denominatorPolicy.statusActions")
    return DenominatorPolicy(
        mode=_string(mapping, "mode", "denominatorPolicy"),
        status_actions=actions,
        missing_pair_action=_string(mapping, "missingPairAction", "denominatorPolicy"),
    )


def paired_outcome_from_canonical(value: Any) -> PairedOutcome:
    mapping = _mapping(value, "pair")
    _fields(
        mapping,
        (
            "schema", "independentUnit", "blockId", "methodA", "methodB",
            "candidateAId", "candidateBId", "statusA", "statusB", "outcomeA",
            "outcomeB", "sourceRecordDigestA", "sourceRecordDigestB",
            "sourceReceiptDigestA", "sourceReceiptDigestB", "sourceOutputDigestA",
            "sourceOutputDigestB", "evaluatorReceiptDigestA", "evaluatorReceiptDigestB",
            "evaluatorProtocolDigestA", "evaluatorProtocolDigestB", "included", "exclusionReason",
        ),
        "pair",
    )
    if mapping["schema"] != PAIR_OUTCOME_SCHEMA:
        raise BlockAnalysisError(f"pair.schema must be {PAIR_OUTCOME_SCHEMA!r}")
    return PairedOutcome(
        independent_unit=_string(mapping, "independentUnit", "pair"),
        block_id=_string(mapping, "blockId", "pair"),
        method_a=_string(mapping, "methodA", "pair"),
        method_b=_string(mapping, "methodB", "pair"),
        candidate_a_id=_string(mapping, "candidateAId", "pair"),
        candidate_b_id=_string(mapping, "candidateBId", "pair"),
        status_a=_string(mapping, "statusA", "pair"),
        status_b=_string(mapping, "statusB", "pair"),
        outcome_a=mapping["outcomeA"],
        outcome_b=mapping["outcomeB"],
        source_record_digest_a=_digest(mapping, "sourceRecordDigestA", "pair"),
        source_record_digest_b=_digest(mapping, "sourceRecordDigestB", "pair"),
        source_receipt_digest_a=_optional_digest(mapping, "sourceReceiptDigestA", "pair"),
        source_receipt_digest_b=_optional_digest(mapping, "sourceReceiptDigestB", "pair"),
        source_output_digest_a=_optional_digest(mapping, "sourceOutputDigestA", "pair"),
        source_output_digest_b=_optional_digest(mapping, "sourceOutputDigestB", "pair"),
        evaluator_receipt_digest_a=_digest(mapping, "evaluatorReceiptDigestA", "pair"),
        evaluator_receipt_digest_b=_digest(mapping, "evaluatorReceiptDigestB", "pair"),
        evaluator_protocol_digest_a=_digest(mapping, "evaluatorProtocolDigestA", "pair"),
        evaluator_protocol_digest_b=_digest(mapping, "evaluatorProtocolDigestB", "pair"),
        included=mapping["included"],
        exclusion_reason=mapping["exclusionReason"],
    )


def block_analysis_from_canonical(value: Any) -> BlockAnalysisArtifact:
    mapping = _mapping(value, "blockAnalysis")
    required_fields = {
        "schema", "analysisId", "independentUnit", "metricId", "methodA", "methodB",
        "effectSign", "equivalenceMargin", "uncertaintyMethod", "uncertaintyDigest",
        "denominatorPolicy", "manifestDigest", "archiveDigest", "pairs", "analysisDigest",
    }
    if set(mapping) not in (required_fields, required_fields | {"familyMapDigest"}):
        _fields(mapping, tuple(sorted(required_fields)), "blockAnalysis")
    if mapping["schema"] != BLOCK_ANALYSIS_SCHEMA:
        raise BlockAnalysisError(f"blockAnalysis.schema must be {BLOCK_ANALYSIS_SCHEMA!r}")
    raw_pairs = mapping["pairs"]
    if not isinstance(raw_pairs, list):
        raise BlockAnalysisError("blockAnalysis.pairs must be a list")
    artifact = BlockAnalysisArtifact(
        analysis_id=_string(mapping, "analysisId", "blockAnalysis"),
        independent_unit=_string(mapping, "independentUnit", "blockAnalysis"),
        metric_id=_string(mapping, "metricId", "blockAnalysis"),
        method_a=_string(mapping, "methodA", "blockAnalysis"),
        method_b=_string(mapping, "methodB", "blockAnalysis"),
        effect_sign=_string(mapping, "effectSign", "blockAnalysis"),
        equivalence_margin=_finite_number(mapping["equivalenceMargin"], "blockAnalysis.equivalenceMargin", minimum=0.0),
        uncertainty_method=_string(mapping, "uncertaintyMethod", "blockAnalysis"),
        uncertainty_digest=_digest(mapping, "uncertaintyDigest", "blockAnalysis"),
        denominator_policy=denominator_policy_from_canonical(mapping["denominatorPolicy"]),
        manifest_digest=_digest(mapping, "manifestDigest", "blockAnalysis"),
        archive_digest=_digest(mapping, "archiveDigest", "blockAnalysis"),
        pairs=tuple(paired_outcome_from_canonical(item) for item in raw_pairs),
        family_map_digest=(
            _digest(mapping, "familyMapDigest", "blockAnalysis")
            if mapping.get("familyMapDigest") is not None
            else None
        ),
    )
    declared = _digest(mapping, "analysisDigest", "blockAnalysis")
    if declared != artifact.analysis_digest:
        raise BlockAnalysisError("blockAnalysis.analysisDigest does not bind the artifact")
    if canonicalize(mapping) != artifact.to_canonical():
        raise BlockAnalysisError("blockAnalysis is not in canonical form")
    return artifact


__all__ = [
    "BLOCK_ANALYSIS_SCHEMA",
    "PAIR_OUTCOME_SCHEMA",
    "INDEPENDENT_UNITS",
    "RUN_STATUSES",
    "DENOMINATOR_ACTIONS",
    "MISSING_PAIR_ACTIONS",
    "EFFECT_SIGNS",
    "BlockAnalysisError",
    "DenominatorPolicy",
    "PairedOutcome",
    "BlockAnalysisArtifact",
    "denominator_policy_from_canonical",
    "paired_outcome_from_canonical",
    "block_analysis_from_canonical",
]
