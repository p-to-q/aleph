"""Fixed, digest-bound Pilot A target-set metadata.

The target set is a declaration artifact.  It records the split, target
family, source kind, and contamination-screen receipt, while keeping target
content outside the public manifest.  The default layout is 16 development,
8 confirmation, and 16 held-out targets, balanced across four families.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import (
    CONTAMINATION_STATUSES,
    SPLITS,
    SOURCE_KINDS,
    Contamination,
    PilotManifestError,
    TargetSpec,
    _fields,
    _mapping,
    _string,
    _target_from_canonical,
)


TARGET_SET_SCHEMA = "aleph-pilot-a-target-set/0.2.0"
TARGET_SET_VERSION = "0.2.0"
TARGET_FAMILIES = (
    "exact_reconstruction",
    "structured_constraint",
    "behavior_specification",
    "boundary_negative_control",
)
TARGET_FAMILY_SOURCE_KINDS = {
    "exact_reconstruction": "canonical",
    "structured_constraint": "synthetic",
    "behavior_specification": "synthetic",
    "boundary_negative_control": "control",
}
DEFAULT_SPLIT_COUNTS = {"development": 16, "confirmation": 8, "held_out": 16}
DEFAULT_FAMILY_COUNTS = {family: 10 for family in TARGET_FAMILIES}
DEFAULT_FAMILY_SPLIT_COUNTS = {
    "development": 4,
    "confirmation": 2,
    "held_out": 4,
}


class TargetSetError(ValueError):
    """Raised when the fixed Pilot A target-set contract is invalid."""


def _family(target: TargetSpec) -> str:
    if target.stratum not in TARGET_FAMILIES:
        raise TargetSetError(f"unknown target family: {target.stratum!r}")
    return target.stratum


def _counts(targets: tuple[TargetSpec, ...]) -> tuple[dict[str, int], dict[str, int], dict[str, dict[str, int]]]:
    split_counts = {split: 0 for split in SPLITS}
    family_counts = {family: 0 for family in TARGET_FAMILIES}
    family_split_counts = {split: {family: 0 for family in TARGET_FAMILIES} for split in SPLITS}
    for target in targets:
        family = _family(target)
        split_counts[target.split] += 1
        family_counts[family] += 1
        family_split_counts[target.split][family] += 1
    return split_counts, family_counts, family_split_counts


def validate_target_set(targets: tuple[TargetSpec, ...]) -> None:
    """Validate the fixed Pilot A shape and digest-only target boundary."""
    if len(targets) != sum(DEFAULT_SPLIT_COUNTS.values()):
        raise TargetSetError(f"expected 40 targets, got {len(targets)}")
    ids = [target.target_id for target in targets]
    digests = [target.target_digest for target in targets]
    if len(set(ids)) != len(ids):
        raise TargetSetError("target set contains duplicate targetId")
    if len(set(digests)) != len(digests):
        raise TargetSetError("target set contains duplicate targetDigest")
    for target in targets:
        if target.contamination.status not in CONTAMINATION_STATUSES:
            raise TargetSetError(f"invalid contamination status for {target.target_id!r}")
        expected_source = TARGET_FAMILY_SOURCE_KINDS[_family(target)]
        if target.source_kind != expected_source:
            raise TargetSetError(
                f"target {target.target_id!r} family/source mismatch: "
                f"expected {expected_source!r}, got {target.source_kind!r}"
            )
    source_group_splits: dict[str, str] = {}
    for target in targets:
        previous = source_group_splits.setdefault(target.source_group_id, target.split)
        if previous != target.split:
            raise TargetSetError(
                f"sourceGroupId {target.source_group_id!r} spans splits"
            )
    split_counts, family_counts, family_split_counts = _counts(targets)
    if split_counts != DEFAULT_SPLIT_COUNTS:
        raise TargetSetError(f"split counts do not match the frozen layout: {split_counts!r}")
    if family_counts != DEFAULT_FAMILY_COUNTS:
        raise TargetSetError(f"family counts do not match the frozen layout: {family_counts!r}")
    for split, expected in DEFAULT_FAMILY_SPLIT_COUNTS.items():
        if any(count != expected for count in family_split_counts[split].values()):
            raise TargetSetError(
                f"family balance is invalid for {split!r}: {family_split_counts[split]!r}"
            )


@dataclass(frozen=True)
class PilotTargetSet:
    target_set_id: str
    version: str
    targets: tuple[TargetSpec, ...]

    def __post_init__(self) -> None:
        if not self.target_set_id or not self.version:
            raise TargetSetError("target set identity must be non-empty")
        validate_target_set(self.targets)

    @property
    def split_counts(self) -> dict[str, int]:
        return _counts(self.targets)[0]

    @property
    def family_counts(self) -> dict[str, int]:
        return _counts(self.targets)[1]

    @property
    def family_split_counts(self) -> dict[str, dict[str, int]]:
        return _counts(self.targets)[2]

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": TARGET_SET_SCHEMA,
            "targetSetId": self.target_set_id,
            "version": self.version,
            "splitCounts": self.split_counts,
            "familyCounts": self.family_counts,
            "familySplitCounts": self.family_split_counts,
            "targets": [target.to_canonical() for target in self.targets],
        }
        if include_digest:
            value["targetSetDigest"] = self.digest
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def build_target_set(
    *,
    target_set_id: str = "pilot-a-targets-v0",
    version: str = TARGET_SET_VERSION,
    screen_version: str = "contamination-screen/0.1.0",
) -> PilotTargetSet:
    """Build the frozen metadata-only target set.

    Digests are derived from the target-set identity, family, split, and
    ordinal.  No target text is accepted or emitted by this function.  The
    constructor has no independent contamination scan receipt, so every target
    is marked ``unassessed`` until an external scan produces one.
    """
    targets: list[TargetSpec] = []
    family_ordinals = {family: 0 for family in TARGET_FAMILIES}
    for split in SPLITS:
        per_family = DEFAULT_FAMILY_SPLIT_COUNTS[split]
        for family in TARGET_FAMILIES:
            for _ in range(per_family):
                ordinal = family_ordinals[family]
                family_ordinals[family] += 1
                target_id = f"{target_set_id}:{family}:{ordinal + 1:02d}"
                identity = {
                    "schema": TARGET_SET_SCHEMA,
                    "targetSetId": target_set_id,
                    "version": version,
                    "family": family,
                    "split": split,
                    "ordinal": ordinal,
                }
                target_digest = digest({"role": "target", **identity})
                targets.append(
                    TargetSpec(
                        target_id=target_id,
                        target_digest=target_digest,
                        split=split,
                        source_kind=TARGET_FAMILY_SOURCE_KINDS[family],
                        stratum=family,
                        source_group_id=target_id,
                        member_role="single",
                        contamination=Contamination(
                            status="unassessed",
                            screen_version=screen_version,
                            evidence_digest=None,
                        ),
                    )
                )
    return PilotTargetSet(target_set_id, version, tuple(targets))


def target_set_from_canonical(value: Any) -> PilotTargetSet:
    mapping = _mapping(value, "targetSet")
    required = (
        "schema",
        "targetSetId",
        "version",
        "splitCounts",
        "familyCounts",
        "familySplitCounts",
        "targets",
        "targetSetDigest",
    )
    _fields(mapping, required, "targetSet")
    if mapping["schema"] != TARGET_SET_SCHEMA:
        raise TargetSetError(f"targetSet.schema: expected {TARGET_SET_SCHEMA!r}")
    raw_targets = mapping["targets"]
    if not isinstance(raw_targets, list):
        raise TargetSetError("targetSet.targets: expected a list")
    targets = tuple(_target_from_canonical(item, i) for i, item in enumerate(raw_targets))
    parsed = PilotTargetSet(_string(mapping, "targetSetId", "targetSet"), _string(mapping, "version", "targetSet"), targets)
    if mapping["splitCounts"] != parsed.split_counts:
        raise TargetSetError("targetSet.splitCounts does not match targets")
    if mapping["familyCounts"] != parsed.family_counts:
        raise TargetSetError("targetSet.familyCounts does not match targets")
    if mapping["familySplitCounts"] != parsed.family_split_counts:
        raise TargetSetError("targetSet.familySplitCounts does not match targets")
    target_set_digest = mapping["targetSetDigest"]
    if not isinstance(target_set_digest, str) or not is_digest(target_set_digest):
        raise TargetSetError("targetSet.targetSetDigest: expected sha256:<64 hex> digest")
    if target_set_digest != parsed.digest:
        raise TargetSetError("targetSet.targetSetDigest does not match targets")
    return parsed


def canonical_target_set(value: Any) -> dict[str, Any]:
    return target_set_from_canonical(value).to_canonical()


__all__ = [
    "DEFAULT_FAMILY_COUNTS",
    "DEFAULT_FAMILY_SPLIT_COUNTS",
    "DEFAULT_SPLIT_COUNTS",
    "PilotTargetSet",
    "TARGET_FAMILIES",
    "TARGET_FAMILY_SOURCE_KINDS",
    "TARGET_SET_SCHEMA",
    "TARGET_SET_VERSION",
    "TargetSetError",
    "build_target_set",
    "canonical_target_set",
    "target_set_from_canonical",
    "validate_target_set",
]
