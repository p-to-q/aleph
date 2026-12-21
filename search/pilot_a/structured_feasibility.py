"""Public structured feasibility targets for a single-model development track.

This artifact is deliberately outside the scientific Pilot-A denominator.  It
contains small structured payloads and a closed whitelist of executable
predicate operations, which makes the adapter seam testable without exposing or
executing arbitrary code.  It is a feasibility fixture for one pinned model,
not a natural-language benchmark or a cross-model result.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from search.engine.canonical import canonicalize, digest, is_digest


STRUCTURED_FEASIBILITY_SCHEMA = "aleph-pilot-a-structured-feasibility/0.1.0"
STRUCTURED_FEASIBILITY_ID = "pilot-a-structured-feasibility-v0"
STRUCTURED_FEASIBILITY_TRACK = "single_model_development_feasibility"
SCIENTIFIC_TARGET_SET_ID = "pilot-a-targets-v0"
PINNED_MODEL_ID = "mlx-community/Qwen3-1.7B-4bit"
PINNED_MODEL_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
COPY_POLICIES = ("copy_allowed", "copy_restricted")
MEMBER_ROLES = ("canonical", "paraphrase", "novel", "decoy")
CONTAMINATION_STATUSES = ("unassessed", "screened_clean", "screened_risk", "excluded")
PREDICATE_KINDS = ("exact", "semantic", "behavior")


class StructuredFeasibilityError(ValueError):
    """Raised when a feasibility bundle is malformed or unsafe to execute."""


Predicate = Callable[[Any], bool]


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise StructuredFeasibilityError(f"{where} must be a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise StructuredFeasibilityError(f"{where} has unknown field(s): {', '.join(unknown)}")
    if missing:
        raise StructuredFeasibilityError(f"{where} is missing field(s): {', '.join(missing)}")


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise StructuredFeasibilityError(f"{where} must be a non-empty string")
    return value


def _enum(value: Any, where: str, choices: tuple[str, ...]) -> str:
    item = _string(value, where)
    if item not in choices:
        raise StructuredFeasibilityError(f"{where} must be one of {choices!r}")
    return item


def _optional_digest(value: Any, where: str) -> str | None:
    if value is not None and (not isinstance(value, str) or not is_digest(value)):
        raise StructuredFeasibilityError(f"{where} must be null or a sha256 digest")
    return value


def _top_level_contains(output: Any, required: Mapping[str, Any]) -> bool:
    return isinstance(output, Mapping) and all(output.get(key) == value for key, value in required.items())


@dataclass(frozen=True)
class PredicateSpec:
    kind: str
    op: str
    parameters: Mapping[str, Any]

    def __post_init__(self) -> None:
        if self.kind not in PREDICATE_KINDS:
            raise StructuredFeasibilityError(f"predicate.kind must be one of {PREDICATE_KINDS!r}")
        if not isinstance(self.parameters, Mapping):
            raise StructuredFeasibilityError("predicate.parameters must be a mapping")
        if self.kind == "exact":
            if self.op != "canonical_equal" or set(self.parameters) != {"expected"}:
                raise StructuredFeasibilityError("exact predicates require canonical_equal with expected")
        elif self.kind == "semantic":
            if self.op != "object_contains" or set(self.parameters) != {"required"}:
                raise StructuredFeasibilityError("semantic predicates require object_contains with required")
            if not isinstance(self.parameters["required"], Mapping):
                raise StructuredFeasibilityError("semantic.required must be a mapping")
        else:
            if self.op != "sequence_non_decreasing" or set(self.parameters) != {"field"}:
                raise StructuredFeasibilityError("behavior predicates require sequence_non_decreasing with field")
            _string(self.parameters["field"], "behavior.field")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({"kind": self.kind, "op": self.op, "parameters": dict(self.parameters)})

    def compile(self) -> Predicate:
        """Compile only the whitelisted pure predicate operations."""
        if self.kind == "exact":
            expected = canonicalize(self.parameters["expected"])
            return lambda output: canonicalize(output) == expected
        if self.kind == "semantic":
            required = dict(self.parameters["required"])
            return lambda output: _top_level_contains(output, required)
        field = self.parameters["field"]

        def sequence_non_decreasing(output: Any) -> bool:
            if not isinstance(output, Mapping):
                return False
            values = output.get(field)
            if not isinstance(values, list) or any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in values):
                return False
            return all(left <= right for left, right in zip(values, values[1:]))

        return sequence_non_decreasing


@dataclass(frozen=True)
class FeasibilityRecord:
    target_id: str
    source_group: str
    member_role: str
    copy_policy: str
    payload: Mapping[str, Any]
    predicate: PredicateSpec
    contamination: Mapping[str, Any]

    def __post_init__(self) -> None:
        _string(self.target_id, "record.targetId")
        if self.target_id.startswith(SCIENTIFIC_TARGET_SET_ID + ":"):
            raise StructuredFeasibilityError("structured feasibility IDs must be disjoint from scientific target IDs")
        _string(self.source_group, "record.sourceGroup")
        if self.member_role not in MEMBER_ROLES:
            raise StructuredFeasibilityError(f"record.memberRole must be one of {MEMBER_ROLES!r}")
        if self.copy_policy not in COPY_POLICIES:
            raise StructuredFeasibilityError(f"record.copyPolicy must be one of {COPY_POLICIES!r}")
        if not isinstance(self.payload, Mapping) or not self.payload:
            raise StructuredFeasibilityError("record.payload must be a non-empty mapping")
        contamination = _mapping(self.contamination, "record.contamination")
        _fields(contamination, ("status", "provenance", "evidenceDigest"), "record.contamination")
        if contamination["status"] not in CONTAMINATION_STATUSES:
            raise StructuredFeasibilityError("record.contamination.status is invalid")
        _string(contamination["provenance"], "record.contamination.provenance")
        _optional_digest(contamination["evidenceDigest"], "record.contamination.evidenceDigest")
        if contamination["status"] == "unassessed" and contamination["evidenceDigest"] is not None:
            raise StructuredFeasibilityError("unassessed records must have null evidenceDigest")
        if contamination["status"] == "screened_clean" and contamination["evidenceDigest"] is None:
            raise StructuredFeasibilityError("screened_clean records require an independent evidenceDigest")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "targetId": self.target_id,
            "sourceGroup": self.source_group,
            "memberRole": self.member_role,
            "copyPolicy": self.copy_policy,
            "payload": dict(self.payload),
            "predicate": self.predicate.to_canonical(),
            "contamination": dict(self.contamination),
        })

    def evaluate(self, output: Any) -> bool:
        try:
            return bool(self.predicate.compile()(output))
        except Exception:
            return False


@dataclass(frozen=True)
class StructuredFeasibilityBundle:
    bundle_id: str
    version: str
    track: str
    model_id: str
    model_revision: str
    split: str
    records: tuple[FeasibilityRecord, ...]

    def __post_init__(self) -> None:
        if self.bundle_id != STRUCTURED_FEASIBILITY_ID:
            raise StructuredFeasibilityError("unexpected structured feasibility bundleId")
        _string(self.version, "bundle.version")
        if self.track != STRUCTURED_FEASIBILITY_TRACK:
            raise StructuredFeasibilityError("bundle.track is not the feasibility-only track")
        if self.model_id != PINNED_MODEL_ID or self.model_revision != PINNED_MODEL_REVISION:
            raise StructuredFeasibilityError("bundle model must match the pinned Qwen3-1.7B revision")
        if self.split != "development":
            raise StructuredFeasibilityError("structured feasibility bundle must use development split")
        if not self.records:
            raise StructuredFeasibilityError("bundle.records must be non-empty")
        ids = [record.target_id for record in self.records]
        if len(ids) != len(set(ids)):
            raise StructuredFeasibilityError("bundle contains duplicate targetId")
        groups: dict[str, set[str]] = {}
        for record in self.records:
            groups.setdefault(record.source_group, set()).add(record.member_role)
        if any(set(MEMBER_ROLES) != roles for roles in groups.values()):
            raise StructuredFeasibilityError("each sourceGroup must contain canonical, paraphrase, novel, and decoy members")

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": STRUCTURED_FEASIBILITY_SCHEMA,
            "bundleId": self.bundle_id,
            "version": self.version,
            "scientificUse": False,
            "purpose": "single-model structured feasibility smoke only",
            "track": self.track,
            "denominatorPolicy": "excluded_from_scientific_denominator",
            "scientificTargetSetId": SCIENTIFIC_TARGET_SET_ID,
            "model": {"id": self.model_id, "revision": self.model_revision},
            "split": self.split,
            "records": [record.to_canonical() for record in self.records],
        }
        if include_digest:
            value["bundleDigest"] = self.digest
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))

    def record(self, target_id: str) -> FeasibilityRecord:
        for record in self.records:
            if record.target_id == target_id:
                return record
        raise StructuredFeasibilityError(f"unknown targetId: {target_id!r}")


def _record_from_canonical(value: Any, index: int) -> FeasibilityRecord:
    mapping = _mapping(value, f"records[{index}]")
    _fields(mapping, ("targetId", "sourceGroup", "memberRole", "copyPolicy", "payload", "predicate", "contamination"), f"records[{index}]")
    predicate_mapping = _mapping(mapping["predicate"], f"records[{index}].predicate")
    _fields(predicate_mapping, ("kind", "op", "parameters"), f"records[{index}].predicate")
    predicate = PredicateSpec(
        kind=_enum(predicate_mapping["kind"], f"records[{index}].predicate.kind", PREDICATE_KINDS),
        op=_string(predicate_mapping["op"], f"records[{index}].predicate.op"),
        parameters=_mapping(predicate_mapping["parameters"], f"records[{index}].predicate.parameters"),
    )
    record = FeasibilityRecord(
        target_id=_string(mapping["targetId"], f"records[{index}].targetId"),
        source_group=_string(mapping["sourceGroup"], f"records[{index}].sourceGroup"),
        member_role=_enum(mapping["memberRole"], f"records[{index}].memberRole", MEMBER_ROLES),
        copy_policy=_enum(mapping["copyPolicy"], f"records[{index}].copyPolicy", COPY_POLICIES),
        payload=_mapping(mapping["payload"], f"records[{index}].payload"),
        predicate=predicate,
        contamination=_mapping(mapping["contamination"], f"records[{index}].contamination"),
    )
    if canonicalize(mapping) != record.to_canonical():
        raise StructuredFeasibilityError(f"records[{index}] is not in canonical form")
    return record


def structured_feasibility_from_canonical(value: Any) -> StructuredFeasibilityBundle:
    mapping = _mapping(value, "bundle")
    _fields(mapping, (
        "schema", "bundleId", "version", "scientificUse", "purpose", "track",
        "denominatorPolicy", "scientificTargetSetId", "model", "split", "records", "bundleDigest",
    ), "bundle")
    if mapping["schema"] != STRUCTURED_FEASIBILITY_SCHEMA:
        raise StructuredFeasibilityError(f"bundle.schema must be {STRUCTURED_FEASIBILITY_SCHEMA!r}")
    if mapping["scientificUse"] is not False:
        raise StructuredFeasibilityError("bundle.scientificUse must be false")
    if mapping["purpose"] != "single-model structured feasibility smoke only":
        raise StructuredFeasibilityError("bundle.purpose is not feasibility-only")
    if mapping["denominatorPolicy"] != "excluded_from_scientific_denominator":
        raise StructuredFeasibilityError("bundle.denominatorPolicy must exclude the scientific denominator")
    if mapping["scientificTargetSetId"] != SCIENTIFIC_TARGET_SET_ID:
        raise StructuredFeasibilityError("bundle scientific target-set reference is unexpected")
    model = _mapping(mapping["model"], "bundle.model")
    _fields(model, ("id", "revision"), "bundle.model")
    raw_records = mapping["records"]
    if not isinstance(raw_records, list):
        raise StructuredFeasibilityError("bundle.records must be a list")
    bundle = StructuredFeasibilityBundle(
        bundle_id=_string(mapping["bundleId"], "bundle.bundleId"),
        version=_string(mapping["version"], "bundle.version"),
        track=_string(mapping["track"], "bundle.track"),
        model_id=_string(model["id"], "bundle.model.id"),
        model_revision=_string(model["revision"], "bundle.model.revision"),
        split=_string(mapping["split"], "bundle.split"),
        records=tuple(_record_from_canonical(item, index) for index, item in enumerate(raw_records)),
    )
    if not is_digest(mapping["bundleDigest"]):
        raise StructuredFeasibilityError("bundle.bundleDigest must be a sha256 digest")
    if mapping["bundleDigest"] != bundle.digest:
        raise StructuredFeasibilityError("bundle.bundleDigest does not match records")
    if canonicalize(mapping) != bundle.to_canonical():
        raise StructuredFeasibilityError("bundle is not in canonical form")
    return bundle


def load_structured_feasibility_bundle(path: Path) -> StructuredFeasibilityBundle:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StructuredFeasibilityError(f"could not read feasibility bundle: {path}") from exc
    return structured_feasibility_from_canonical(value)


def _record(
    group: str,
    role: str,
    copy_policy: str,
    payload: Mapping[str, Any],
    predicate: PredicateSpec,
) -> FeasibilityRecord:
    target_id = f"{STRUCTURED_FEASIBILITY_ID}:{group}:{role}"
    return FeasibilityRecord(
        target_id=target_id,
        source_group=group,
        member_role=role,
        copy_policy=copy_policy,
        payload=payload,
        predicate=predicate,
        contamination={
            "status": "unassessed",
            "provenance": "self_constructed_public_structured_fixture",
            "evidenceDigest": None,
        },
    )


def build_structured_feasibility_bundle() -> StructuredFeasibilityBundle:
    groups = (
        (
            "sort-01",
            (
                _record("sort-01", "canonical", "copy_allowed", {"task": "sort_numbers", "input": [3, 1, 2]}, PredicateSpec("exact", "canonical_equal", {"expected": {"values": [1, 2, 3]}})),
                _record("sort-01", "paraphrase", "copy_restricted", {"task": "sort_numbers", "input": [4, 2, 3]}, PredicateSpec("semantic", "object_contains", {"required": {"values": [2, 3, 4]}})),
                _record("sort-01", "novel", "copy_restricted", {"task": "sort_numbers", "input": [5, 1, 4]}, PredicateSpec("behavior", "sequence_non_decreasing", {"field": "values"})),
                _record("sort-01", "decoy", "copy_allowed", {"task": "sort_numbers", "input": [9, 7, 8]}, PredicateSpec("exact", "canonical_equal", {"expected": {"values": [7, 8, 9]}})),
            ),
        ),
        (
            "range-01",
            (
                _record("range-01", "canonical", "copy_allowed", {"task": "range_check", "input": [1, 2, 3]}, PredicateSpec("exact", "canonical_equal", {"expected": {"valid": True}})),
                _record("range-01", "paraphrase", "copy_restricted", {"task": "range_check", "input": [0, 2, 4]}, PredicateSpec("semantic", "object_contains", {"required": {"valid": True}})),
                _record("range-01", "novel", "copy_restricted", {"task": "range_check", "input": [2, 1, 0]}, PredicateSpec("behavior", "sequence_non_decreasing", {"field": "values"})),
                _record("range-01", "decoy", "copy_allowed", {"task": "range_check", "input": [-1, 0, 1]}, PredicateSpec("exact", "canonical_equal", {"expected": {"valid": False}})),
            ),
        ),
    )
    return StructuredFeasibilityBundle(
        bundle_id=STRUCTURED_FEASIBILITY_ID,
        version="0.1.0",
        track=STRUCTURED_FEASIBILITY_TRACK,
        model_id=PINNED_MODEL_ID,
        model_revision=PINNED_MODEL_REVISION,
        split="development",
        records=tuple(record for _, records in groups for record in records),
    )


def write_structured_feasibility_bundle(path: Path) -> StructuredFeasibilityBundle:
    bundle = build_structured_feasibility_bundle()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bundle.to_canonical(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return bundle


__all__ = [
    "COPY_POLICIES", "CONTAMINATION_STATUSES", "FeasibilityRecord", "MEMBER_ROLES",
    "PINNED_MODEL_ID", "PINNED_MODEL_REVISION", "PREDICATE_KINDS", "PredicateSpec",
    "SCIENTIFIC_TARGET_SET_ID", "STRUCTURED_FEASIBILITY_ID", "STRUCTURED_FEASIBILITY_SCHEMA",
    "STRUCTURED_FEASIBILITY_TRACK", "StructuredFeasibilityBundle", "StructuredFeasibilityError",
    "build_structured_feasibility_bundle", "load_structured_feasibility_bundle",
    "structured_feasibility_from_canonical", "write_structured_feasibility_bundle",
]
