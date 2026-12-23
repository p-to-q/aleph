"""Fail-closed Stage-2 cohort and provenance declarations.

This module contains metadata contracts only.  It never creates target payloads,
executes predicates, or records scientific scores.  Stage-1 and synthetic
receipts remain separate historical artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import SPLITS

STAGE2_BUNDLE_SCHEMA = "aleph-pilot-a-stage2-bundle/0.1.0"
STAGE2_TARGET_SCHEMA = "aleph-pilot-a-stage2-target/0.1.0"
STAGE2_RIGHTS_SCHEMA = "aleph-pilot-a-stage2-rights-receipt/0.1.0"
STAGE2_CONTAMINATION_SCHEMA = "aleph-pilot-a-stage2-contamination-receipt/0.1.0"
STAGE2_FREEZE_SCHEMA = "aleph-pilot-a-stage2-split-freeze/0.1.0"
STAGE2_DENOMINATOR_SCHEMA = "aleph-pilot-a-stage2-denominator/0.1.0"

STAGE2_FAMILIES = (
    "exact-structured",
    "semantic-transformation",
    "behavioral-instruction",
    "boundary-contrastive",
)
STAGE2_SOURCE_KINDS = ("canonical", "paraphrase", "new-composition", "decoy")
STAGE2_LICENSE_STATUSES = ("verified", "restricted", "unknown", "rejected")
STAGE2_CONTAMINATION_RESULTS = ("accepted", "screened_clean", "risk", "rejected")
STAGE2_COPY_POLICIES = ("private_material_never_published", "licensed_excerpt", "metadata_only")
STAGE2_ACCESS_TIERS = ("private", "restricted", "public")
STAGE2_TERMINAL_STATUSES = ("completed", "failed", "unavailable", "unsupported")


class Stage2BundleError(ValueError):
    """Raised when a Stage-2 declaration is malformed or inconsistently bound."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise Stage2BundleError(f"{where}: expected an object")
    return dict(value)


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise Stage2BundleError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise Stage2BundleError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise Stage2BundleError(f"{where}.{key}: expected a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise Stage2BundleError(f"{where}.{key}: expected a sha256 digest")
    return item


def _bool(value: Mapping[str, Any], key: str, where: str) -> bool:
    item = value[key]
    if not isinstance(item, bool):
        raise Stage2BundleError(f"{where}.{key}: expected a boolean")
    return item


def _nonnegative(value: Mapping[str, Any], key: str, where: str) -> int:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, int) or item < 0:
        raise Stage2BundleError(f"{where}.{key}: expected a non-negative integer")
    return item


def _enum(value: Mapping[str, Any], key: str, where: str, choices: tuple[str, ...]) -> str:
    item = _string(value, key, where)
    if item not in choices:
        raise Stage2BundleError(f"{where}.{key}: expected one of {choices!r}, got {item!r}")
    return item


def _self_digest(value: Mapping[str, Any], key: str, where: str) -> None:
    declared = _digest(value, key, where)
    body = dict(value)
    body.pop(key)
    if digest(body) != declared:
        raise Stage2BundleError(f"{where}.{key}: digest does not bind canonical declaration")


@dataclass(frozen=True)
class Stage2RightsReceipt:
    source_uri: str
    retrieved_at: str
    source_revision: str
    license_id: str
    license_status: str
    source_digest: str
    payload_digest: str
    evidence_digest: str
    copy_policy: str
    access_tier: str
    synthetic_only: bool = False

    def __post_init__(self) -> None:
        if self.license_status not in STAGE2_LICENSE_STATUSES:
            raise Stage2BundleError(f"rights.licenseStatus: expected one of {STAGE2_LICENSE_STATUSES!r}")
        if self.copy_policy not in STAGE2_COPY_POLICIES:
            raise Stage2BundleError(f"rights.copyPolicy: expected one of {STAGE2_COPY_POLICIES!r}")
        if self.access_tier not in STAGE2_ACCESS_TIERS:
            raise Stage2BundleError(f"rights.accessTier: expected one of {STAGE2_ACCESS_TIERS!r}")
        for name in ("source_digest", "payload_digest", "evidence_digest"):
            if not is_digest(getattr(self, name)):
                raise Stage2BundleError(f"rights.{name}: expected a sha256 digest")
        if not isinstance(self.synthetic_only, bool):
            raise Stage2BundleError("rights.syntheticOnly: expected a boolean")

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": STAGE2_RIGHTS_SCHEMA,
            "sourceUri": self.source_uri,
            "retrievedAt": self.retrieved_at,
            "sourceRevision": self.source_revision,
            "licenseId": self.license_id,
            "licenseStatus": self.license_status,
            "sourceDigest": self.source_digest,
            "payloadDigest": self.payload_digest,
            "evidenceDigest": self.evidence_digest,
            "copyPolicy": self.copy_policy,
            "accessTier": self.access_tier,
            "syntheticOnly": self.synthetic_only,
        }
        if include_digest:
            value["receiptDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


@dataclass(frozen=True)
class Stage2ContaminationReceipt:
    screen_version: str
    method: str
    corpus_scope: str
    screened_at: str
    input_digest: str
    result: str
    evidence_digest: str

    def __post_init__(self) -> None:
        if self.result not in STAGE2_CONTAMINATION_RESULTS:
            raise Stage2BundleError(f"contamination.result: expected one of {STAGE2_CONTAMINATION_RESULTS!r}")
        for name in ("input_digest", "evidence_digest"):
            if not is_digest(getattr(self, name)):
                raise Stage2BundleError(f"contamination.{name}: expected a sha256 digest")

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": STAGE2_CONTAMINATION_SCHEMA,
            "screenVersion": self.screen_version,
            "method": self.method,
            "corpusScope": self.corpus_scope,
            "screenedAt": self.screened_at,
            "inputDigest": self.input_digest,
            "result": self.result,
            "evidenceDigest": self.evidence_digest,
        }
        if include_digest:
            value["receiptDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def _rights_from_canonical(value: Any, where: str) -> Stage2RightsReceipt:
    mapping = _mapping(value, where)
    required = (
        "schema", "sourceUri", "retrievedAt", "sourceRevision", "licenseId", "licenseStatus",
        "sourceDigest", "payloadDigest", "evidenceDigest", "copyPolicy", "accessTier",
        "syntheticOnly", "receiptDigest",
    )
    _fields(mapping, required, where)
    if mapping["schema"] != STAGE2_RIGHTS_SCHEMA:
        raise Stage2BundleError(f"{where}.schema: expected {STAGE2_RIGHTS_SCHEMA!r}")
    _self_digest(mapping, "receiptDigest", where)
    return Stage2RightsReceipt(
        source_uri=_string(mapping, "sourceUri", where), retrieved_at=_string(mapping, "retrievedAt", where),
        source_revision=_string(mapping, "sourceRevision", where), license_id=_string(mapping, "licenseId", where),
        license_status=_enum(mapping, "licenseStatus", where, STAGE2_LICENSE_STATUSES),
        source_digest=_digest(mapping, "sourceDigest", where), payload_digest=_digest(mapping, "payloadDigest", where),
        evidence_digest=_digest(mapping, "evidenceDigest", where), copy_policy=_enum(mapping, "copyPolicy", where, STAGE2_COPY_POLICIES),
        access_tier=_enum(mapping, "accessTier", where, STAGE2_ACCESS_TIERS), synthetic_only=_bool(mapping, "syntheticOnly", where),
    )


def _contamination_from_canonical(value: Any, where: str) -> Stage2ContaminationReceipt:
    mapping = _mapping(value, where)
    required = ("schema", "screenVersion", "method", "corpusScope", "screenedAt", "inputDigest", "result", "evidenceDigest", "receiptDigest")
    _fields(mapping, required, where)
    if mapping["schema"] != STAGE2_CONTAMINATION_SCHEMA:
        raise Stage2BundleError(f"{where}.schema: expected {STAGE2_CONTAMINATION_SCHEMA!r}")
    _self_digest(mapping, "receiptDigest", where)
    return Stage2ContaminationReceipt(
        screen_version=_string(mapping, "screenVersion", where), method=_string(mapping, "method", where),
        corpus_scope=_string(mapping, "corpusScope", where), screened_at=_string(mapping, "screenedAt", where),
        input_digest=_digest(mapping, "inputDigest", where), result=_enum(mapping, "result", where, STAGE2_CONTAMINATION_RESULTS),
        evidence_digest=_digest(mapping, "evidenceDigest", where),
    )


@dataclass(frozen=True)
class Stage2TargetRecord:
    target_id: str
    target_digest: str
    tetrad_id: str
    family: str
    split: str
    source_kind: str
    material_digest: str
    evaluator_code_digest: str
    evaluator_protocol_digest: str
    rights: Stage2RightsReceipt
    contamination: Stage2ContaminationReceipt
    freeze_epoch: str

    def __post_init__(self) -> None:
        if self.family not in STAGE2_FAMILIES:
            raise Stage2BundleError(f"target.family: expected one of {STAGE2_FAMILIES!r}")
        if self.split not in SPLITS:
            raise Stage2BundleError(f"target.split: expected one of {SPLITS!r}")
        if self.source_kind not in STAGE2_SOURCE_KINDS:
            raise Stage2BundleError(f"target.sourceKind: expected one of {STAGE2_SOURCE_KINDS!r}")
        for name in ("target_digest", "material_digest", "evaluator_code_digest", "evaluator_protocol_digest"):
            if not is_digest(getattr(self, name)):
                raise Stage2BundleError(f"target.{name}: expected a sha256 digest")
        if self.rights.payload_digest != self.material_digest:
            raise Stage2BundleError("target.materialDigest does not match rights.payloadDigest")
        if self.contamination.input_digest != self.material_digest:
            raise Stage2BundleError("contamination.inputDigest does not match target.materialDigest")
        if self.rights.license_status != "verified":
            raise Stage2BundleError("target requires a verified license receipt")
        if self.contamination.result not in ("accepted", "screened_clean"):
            raise Stage2BundleError("target requires an accepted contamination-screen receipt")
        if self.rights.synthetic_only:
            raise Stage2BundleError("synthetic-only target cannot enter the Stage-2 cohort")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": STAGE2_TARGET_SCHEMA,
            "targetId": self.target_id,
            "targetDigest": self.target_digest,
            "tetradId": self.tetrad_id,
            "family": self.family,
            "split": self.split,
            "sourceKind": self.source_kind,
            "materialDigest": self.material_digest,
            "evaluatorCodeDigest": self.evaluator_code_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "rights": self.rights.to_canonical(),
            "contamination": self.contamination.to_canonical(),
            "freezeEpoch": self.freeze_epoch,
        })

    def identity(self, target_set_id: str) -> dict[str, Any]:
        return {
            "role": "stage2-target",
            "targetSetId": target_set_id,
            "targetId": self.target_id,
            "tetradId": self.tetrad_id,
            "family": self.family,
            "split": self.split,
            "sourceKind": self.source_kind,
            "materialDigest": self.material_digest,
            "evaluatorCodeDigest": self.evaluator_code_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "rightsReceiptDigest": self.rights.digest,
            "contaminationReceiptDigest": self.contamination.digest,
            "freezeEpoch": self.freeze_epoch,
        }


@dataclass(frozen=True)
class Stage2SplitFreeze:
    freeze_epoch: str
    frozen_at: str
    target_set_digest: str
    target_ids_digest: str
    split_counts: Mapping[str, int]
    rights_ledger_digest: str
    contamination_ledger_digest: str
    evaluator_protocol_digest: str
    renderer_revision: str
    bundle_metadata_digest: str

    def __post_init__(self) -> None:
        if not self.split_counts or set(self.split_counts) != set(SPLITS):
            raise Stage2BundleError("freeze.splitCounts must contain development, confirmation, and held_out")
        if any(
            isinstance(count, bool) or not isinstance(count, int) or count <= 0
            for count in self.split_counts.values()
        ):
            raise Stage2BundleError("freeze.splitCounts must contain positive integers for every split")
        for name in ("target_set_digest", "target_ids_digest", "rights_ledger_digest", "contamination_ledger_digest", "evaluator_protocol_digest", "bundle_metadata_digest"):
            if not is_digest(getattr(self, name)):
                raise Stage2BundleError(f"freeze.{name}: expected a sha256 digest")

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": STAGE2_FREEZE_SCHEMA,
            "freezeEpoch": self.freeze_epoch,
            "frozenAt": self.frozen_at,
            "targetSetDigest": self.target_set_digest,
            "targetIdsDigest": self.target_ids_digest,
            "splitCounts": dict(self.split_counts),
            "rightsLedgerDigest": self.rights_ledger_digest,
            "contaminationLedgerDigest": self.contamination_ledger_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "rendererRevision": self.renderer_revision,
            "bundleMetadataDigest": self.bundle_metadata_digest,
        }
        if include_digest:
            value["freezeDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def _freeze_from_canonical(value: Any, where: str) -> Stage2SplitFreeze:
    mapping = _mapping(value, where)
    required = (
        "schema", "freezeEpoch", "frozenAt", "targetSetDigest", "targetIdsDigest", "splitCounts",
        "rightsLedgerDigest", "contaminationLedgerDigest", "evaluatorProtocolDigest", "rendererRevision",
        "bundleMetadataDigest", "freezeDigest",
    )
    _fields(mapping, required, where)
    if mapping["schema"] != STAGE2_FREEZE_SCHEMA:
        raise Stage2BundleError(f"{where}.schema: expected {STAGE2_FREEZE_SCHEMA!r}")
    _self_digest(mapping, "freezeDigest", where)
    counts = _mapping(mapping["splitCounts"], f"{where}.splitCounts")
    _fields(counts, SPLITS, f"{where}.splitCounts")
    return Stage2SplitFreeze(
        freeze_epoch=_string(mapping, "freezeEpoch", where), frozen_at=_string(mapping, "frozenAt", where),
        target_set_digest=_digest(mapping, "targetSetDigest", where), target_ids_digest=_digest(mapping, "targetIdsDigest", where),
        split_counts={split: _nonnegative(counts, split, f"{where}.splitCounts") for split in SPLITS},
        rights_ledger_digest=_digest(mapping, "rightsLedgerDigest", where),
        contamination_ledger_digest=_digest(mapping, "contaminationLedgerDigest", where),
        evaluator_protocol_digest=_digest(mapping, "evaluatorProtocolDigest", where), renderer_revision=_string(mapping, "rendererRevision", where),
        bundle_metadata_digest=_digest(mapping, "bundleMetadataDigest", where),
    )


@dataclass(frozen=True)
class Stage2BundleManifest:
    bundle_id: str
    version: str
    target_set_id: str
    target_set_digest: str
    scientific_use: bool
    synthetic_only: bool
    evaluator_protocol_digest: str
    renderer_revision: str
    targets: tuple[Stage2TargetRecord, ...]
    freeze: Stage2SplitFreeze
    rights_ledger_digest: str
    contamination_ledger_digest: str

    def __post_init__(self) -> None:
        if not is_digest(self.target_set_digest):
            raise Stage2BundleError("bundle.targetSetDigest: expected a sha256 digest")
        for name in ("evaluator_protocol_digest", "rights_ledger_digest", "contamination_ledger_digest"):
            if not is_digest(getattr(self, name)):
                raise Stage2BundleError(f"bundle.{name}: expected a sha256 digest")
        ids = [target.target_id for target in self.targets]
        if not ids or len(ids) != len(set(ids)):
            raise Stage2BundleError("bundle.targets must contain unique non-empty target IDs")
        if any(target.evaluator_protocol_digest != self.evaluator_protocol_digest for target in self.targets):
            raise Stage2BundleError("target evaluator protocol does not match bundle")
        if any(target.freeze_epoch != self.freeze.freeze_epoch for target in self.targets):
            raise Stage2BundleError("target freeze epoch does not match bundle freeze")
        tetrads: dict[str, list[Stage2TargetRecord]] = {}
        for target in self.targets:
            tetrads.setdefault(target.tetrad_id, []).append(target)
        for tetrad_id, members in tetrads.items():
            if len(members) != len(STAGE2_SOURCE_KINDS):
                raise Stage2BundleError(f"tetrad {tetrad_id!r} must contain exactly one record for each source kind")
            if {member.source_kind for member in members} != set(STAGE2_SOURCE_KINDS):
                raise Stage2BundleError(f"tetrad {tetrad_id!r} has incomplete source-kind coverage")
            if len({member.family for member in members}) != 1 or len({member.split for member in members}) != 1:
                raise Stage2BundleError(f"tetrad {tetrad_id!r} must keep family and split fixed")
        split_counts = {split: sum(target.split == split for target in self.targets) for split in SPLITS}
        if split_counts != dict(self.freeze.split_counts):
            raise Stage2BundleError("freeze.splitCounts does not match target records")
        rights_digest = digest([target.rights.to_canonical() for target in self.targets])
        contamination_digest = digest([target.contamination.to_canonical() for target in self.targets])
        if rights_digest != self.rights_ledger_digest or rights_digest != self.freeze.rights_ledger_digest:
            raise Stage2BundleError("rights ledger digest does not bind target receipts")
        if contamination_digest != self.contamination_ledger_digest or contamination_digest != self.freeze.contamination_ledger_digest:
            raise Stage2BundleError("contamination ledger digest does not bind screen receipts")
        if self.freeze.target_set_digest != self.target_set_digest:
            raise Stage2BundleError("freeze target-set digest does not match bundle")
        if self.synthetic_only:
            raise Stage2BundleError("synthetic-only Stage-2 bundle cannot enter the scientific cohort")
        if self.scientific_use is not True:
            raise Stage2BundleError("Stage-2 bundle must explicitly declare scientificUse=true")

    @property
    def split_counts(self) -> dict[str, int]:
        return {split: sum(target.split == split for target in self.targets) for split in SPLITS}

    @property
    def target_ids_digest(self) -> str:
        return digest(sorted(target.target_id for target in self.targets))

    @property
    def metadata_digest(self) -> str:
        return digest({
            "schema": STAGE2_BUNDLE_SCHEMA, "bundleId": self.bundle_id, "version": self.version,
            "targetSetId": self.target_set_id, "targetSetDigest": self.target_set_digest,
            "scientificUse": self.scientific_use, "syntheticOnly": self.synthetic_only,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest, "rendererRevision": self.renderer_revision,
            "splitCounts": self.split_counts, "freezeEpoch": self.freeze.freeze_epoch,
        })

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": STAGE2_BUNDLE_SCHEMA,
            "bundleId": self.bundle_id,
            "version": self.version,
            "targetSetId": self.target_set_id,
            "targetSetDigest": self.target_set_digest,
            "scientificUse": self.scientific_use,
            "syntheticOnly": self.synthetic_only,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "rendererRevision": self.renderer_revision,
            "targets": [target.to_canonical() for target in self.targets],
            "splitCounts": self.split_counts,
            "rightsLedgerDigest": self.rights_ledger_digest,
            "contaminationLedgerDigest": self.contamination_ledger_digest,
            "freeze": self.freeze.to_canonical(),
        }
        if include_digest:
            value["bundleDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def _target_from_canonical(value: Any, where: str) -> Stage2TargetRecord:
    mapping = _mapping(value, where)
    required = (
        "schema", "targetId", "targetDigest", "tetradId", "family", "split", "sourceKind", "materialDigest",
        "evaluatorCodeDigest", "evaluatorProtocolDigest", "rights", "contamination", "freezeEpoch",
    )
    _fields(mapping, required, where)
    if mapping["schema"] != STAGE2_TARGET_SCHEMA:
        raise Stage2BundleError(f"{where}.schema: expected {STAGE2_TARGET_SCHEMA!r}")
    return Stage2TargetRecord(
        target_id=_string(mapping, "targetId", where), target_digest=_digest(mapping, "targetDigest", where),
        tetrad_id=_string(mapping, "tetradId", where), family=_enum(mapping, "family", where, STAGE2_FAMILIES),
        split=_enum(mapping, "split", where, SPLITS), source_kind=_enum(mapping, "sourceKind", where, STAGE2_SOURCE_KINDS),
        material_digest=_digest(mapping, "materialDigest", where), evaluator_code_digest=_digest(mapping, "evaluatorCodeDigest", where),
        evaluator_protocol_digest=_digest(mapping, "evaluatorProtocolDigest", where), rights=_rights_from_canonical(mapping["rights"], f"{where}.rights"),
        contamination=_contamination_from_canonical(mapping["contamination"], f"{where}.contamination"), freeze_epoch=_string(mapping, "freezeEpoch", where),
    )


def stage2_bundle_from_canonical(value: Any) -> Stage2BundleManifest:
    mapping = _mapping(value, "stage2Bundle")
    required = (
        "schema", "bundleId", "version", "targetSetId", "targetSetDigest", "scientificUse", "syntheticOnly",
        "evaluatorProtocolDigest", "rendererRevision", "targets", "splitCounts", "rightsLedgerDigest",
        "contaminationLedgerDigest", "freeze", "bundleDigest",
    )
    _fields(mapping, required, "stage2Bundle")
    if mapping["schema"] != STAGE2_BUNDLE_SCHEMA:
        raise Stage2BundleError(f"stage2Bundle.schema: expected {STAGE2_BUNDLE_SCHEMA!r}")
    _self_digest(mapping, "bundleDigest", "stage2Bundle")
    raw_targets = mapping["targets"]
    if not isinstance(raw_targets, list) or not raw_targets:
        raise Stage2BundleError("stage2Bundle.targets: expected a non-empty list")
    targets = tuple(_target_from_canonical(item, f"stage2Bundle.targets[{index}]") for index, item in enumerate(raw_targets))
    split_counts = _mapping(mapping["splitCounts"], "stage2Bundle.splitCounts")
    _fields(split_counts, SPLITS, "stage2Bundle.splitCounts")
    parsed = Stage2BundleManifest(
        bundle_id=_string(mapping, "bundleId", "stage2Bundle"), version=_string(mapping, "version", "stage2Bundle"),
        target_set_id=_string(mapping, "targetSetId", "stage2Bundle"), target_set_digest=_digest(mapping, "targetSetDigest", "stage2Bundle"),
        scientific_use=_bool(mapping, "scientificUse", "stage2Bundle"), synthetic_only=_bool(mapping, "syntheticOnly", "stage2Bundle"),
        evaluator_protocol_digest=_digest(mapping, "evaluatorProtocolDigest", "stage2Bundle"), renderer_revision=_string(mapping, "rendererRevision", "stage2Bundle"),
        targets=targets, freeze=_freeze_from_canonical(mapping["freeze"], "stage2Bundle.freeze"),
        rights_ledger_digest=_digest(mapping, "rightsLedgerDigest", "stage2Bundle"), contamination_ledger_digest=_digest(mapping, "contaminationLedgerDigest", "stage2Bundle"),
    )
    if dict(split_counts) != parsed.split_counts:
        raise Stage2BundleError("stage2Bundle.splitCounts does not match target records")
    if parsed.freeze.target_ids_digest != parsed.target_ids_digest:
        raise Stage2BundleError("freeze.targetIdsDigest does not bind target IDs")
    if parsed.freeze.evaluator_protocol_digest != parsed.evaluator_protocol_digest:
        raise Stage2BundleError("freeze evaluator protocol does not match bundle")
    if parsed.freeze.renderer_revision != parsed.renderer_revision:
        raise Stage2BundleError("freeze renderer revision does not match bundle")
    if parsed.freeze.bundle_metadata_digest != parsed.metadata_digest:
        raise Stage2BundleError("freeze bundleMetadataDigest does not bind bundle metadata")
    for target in parsed.targets:
        if target.target_digest != digest(target.identity(parsed.target_set_id)):
            raise Stage2BundleError(f"targetDigest does not bind provenance for {target.target_id!r}")
    if canonicalize(mapping) != parsed.to_canonical():
        raise Stage2BundleError("stage2Bundle is not in canonical form")
    return parsed


def canonical_stage2_bundle(value: Any) -> dict[str, Any]:
    return stage2_bundle_from_canonical(value).to_canonical()


@dataclass(frozen=True)
class DenominatorValidation:
    expected_records: int
    observed_records: int
    missing_keys: tuple[tuple[str, str, str], ...]
    extra_keys: tuple[tuple[str, str, str], ...]
    by_status: Mapping[str, int]

    @property
    def complete(self) -> bool:
        return not self.missing_keys and not self.extra_keys and self.expected_records == self.observed_records

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": STAGE2_DENOMINATOR_SCHEMA,
            "expectedRecords": self.expected_records,
            "observedRecords": self.observed_records,
            "missingKeys": [list(key) for key in self.missing_keys],
            "extraKeys": [list(key) for key in self.extra_keys],
            "complete": self.complete,
            "byStatus": dict(self.by_status),
        })


def _row_value(row: Any, snake: str, camel: str) -> Any:
    if isinstance(row, Mapping):
        return row.get(snake, row.get(camel))
    return getattr(row, snake, None)


def validate_failure_inclusive_denominator(
    rows: Sequence[Any],
    *,
    target_ids: Sequence[str],
    method_ids: Sequence[str],
    seeds: Sequence[str],
) -> DenominatorValidation:
    """Validate one terminal row for every method/target/seed unit.

    Rows with ``failed``, ``unavailable``, and ``unsupported`` statuses remain
    in the denominator.  Missing rows, duplicates, extra rows, and unknown
    statuses fail closed.  This function accepts old receipt objects without
    changing their schemas.
    """
    dimensions = {
        "target_ids": tuple(target_ids), "method_ids": tuple(method_ids), "seeds": tuple(seeds),
    }
    for name, values in dimensions.items():
        if not values or any(not isinstance(value, str) or not value for value in values):
            raise Stage2BundleError(f"{name} must contain non-empty strings")
        if len(set(values)) != len(values):
            raise Stage2BundleError(f"{name} must not contain duplicates")
    expected = set(product(dimensions["method_ids"], dimensions["target_ids"], dimensions["seeds"]))
    observed: list[tuple[str, str, str]] = []
    by_status = {status: 0 for status in STAGE2_TERMINAL_STATUSES}
    for index, row in enumerate(rows):
        method_id = _row_value(row, "method_id", "methodId")
        target_id = _row_value(row, "target_id", "targetId")
        seed = _row_value(row, "seed", "seed")
        status = _row_value(row, "status", "status")
        if any(not isinstance(value, str) or not value for value in (method_id, target_id, seed)):
            raise Stage2BundleError(f"rows[{index}] must include methodId, targetId, and seed")
        if status not in STAGE2_TERMINAL_STATUSES:
            raise Stage2BundleError(f"rows[{index}].status must be one of {STAGE2_TERMINAL_STATUSES!r}")
        key = (method_id, target_id, seed)
        if key in observed:
            raise Stage2BundleError(f"duplicate denominator row: {key!r}")
        observed.append(key)
        by_status[status] += 1
    observed_set = set(observed)
    return DenominatorValidation(
        expected_records=len(expected), observed_records=len(observed),
        missing_keys=tuple(sorted(expected - observed_set)), extra_keys=tuple(sorted(observed_set - expected)), by_status=by_status,
    )


def assert_failure_inclusive_denominator(rows: Sequence[Any], *, target_ids: Sequence[str], method_ids: Sequence[str], seeds: Sequence[str]) -> DenominatorValidation:
    result = validate_failure_inclusive_denominator(rows, target_ids=target_ids, method_ids=method_ids, seeds=seeds)
    if not result.complete:
        details = []
        if result.missing_keys:
            details.append(f"missing rows: {list(result.missing_keys)!r}")
        if result.extra_keys:
            details.append(f"extra rows: {list(result.extra_keys)!r}")
        raise Stage2BundleError("failure-inclusive denominator rejected: " + "; ".join(details))
    return result


__all__ = [
    "STAGE2_BUNDLE_SCHEMA", "STAGE2_TARGET_SCHEMA", "STAGE2_RIGHTS_SCHEMA", "STAGE2_CONTAMINATION_SCHEMA",
    "STAGE2_FREEZE_SCHEMA", "STAGE2_DENOMINATOR_SCHEMA", "STAGE2_FAMILIES", "STAGE2_SOURCE_KINDS",
    "STAGE2_TERMINAL_STATUSES", "Stage2BundleError", "Stage2RightsReceipt", "Stage2ContaminationReceipt",
    "Stage2TargetRecord", "Stage2SplitFreeze", "Stage2BundleManifest", "stage2_bundle_from_canonical",
    "canonical_stage2_bundle", "DenominatorValidation", "validate_failure_inclusive_denominator",
    "assert_failure_inclusive_denominator",
]
