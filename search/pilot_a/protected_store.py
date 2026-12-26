"""Fail-closed private target-store, freeze, and phase-access contracts.

These declarations bind identities and release conditions only.  They never
load target payloads, execute evaluator predicates, or create scientific rows.
Historical PilotManifest/0.1.0 records remain replayable, but a protected
scientific store requires a 0.2.0 manifest with an explicit targetSetDigest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import MANIFEST_SCHEMA_V2, PilotManifest, PilotManifestError, manifest_from_canonical


PRIVATE_STORE_SCHEMA = "aleph-pilot-a-private-store/0.1.0"
SELECTION_FREEZE_SCHEMA = "aleph-pilot-a-selection-freeze/0.1.0"
STORE_ACCESS_SCHEMA = "aleph-pilot-a-store-access/0.1.0"
PHASE_RELEASE_SCHEMA = "aleph-pilot-a-phase-release/0.1.0"

PHASES = ("discovery", "confirmation", "held_out")
STORE_SPLITS = ("development", "confirmation", "held_out")
STORE_STATUSES = ("sealed", "released", "revoked")
ACCESS_STATUSES = ("granted", "denied")


class ProtectedStoreError(ValueError):
    """Raised when a protected-store declaration or access request is invalid."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ProtectedStoreError(f"{where}: expected an object")
    return dict(value)


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise ProtectedStoreError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ProtectedStoreError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise ProtectedStoreError(f"{where}.{key}: expected a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise ProtectedStoreError(f"{where}.{key}: expected a sha256 digest")
    return item


def _integer(value: Mapping[str, Any], key: str, where: str) -> int:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, int) or item < 0:
        raise ProtectedStoreError(f"{where}.{key}: expected a non-negative integer")
    return item


def _self_digest(value: Mapping[str, Any], key: str, where: str) -> None:
    declared = _digest(value, key, where)
    payload = dict(value)
    payload.pop(key)
    if digest(payload) != declared:
        raise ProtectedStoreError(f"{where}.{key}: digest does not bind canonical declaration")


@dataclass(frozen=True)
class PrivateStoreManifest:
    store_id: str
    version: str
    target_set_id: str
    target_set_digest: str
    split: str
    private_bundle_digest: str
    bundle_metadata_digest: str
    rights_receipt_digest: str
    provenance_ledger_digest: str
    contamination_ledger_digest: str
    evaluator_protocol_digest: str
    renderer_revision: str
    record_count: int
    access_policy_digest: str
    status: str

    def __post_init__(self) -> None:
        if self.split not in STORE_SPLITS:
            raise ProtectedStoreError(f"store.split: expected one of {STORE_SPLITS!r}")
        if self.status not in STORE_STATUSES:
            raise ProtectedStoreError(f"store.status: expected one of {STORE_STATUSES!r}")
        if self.record_count < 0:
            raise ProtectedStoreError("store.recordCount: expected a non-negative integer")
        for field in (
            "target_set_digest", "private_bundle_digest", "bundle_metadata_digest",
            "rights_receipt_digest", "provenance_ledger_digest", "contamination_ledger_digest",
            "evaluator_protocol_digest", "access_policy_digest",
        ):
            if not is_digest(getattr(self, field)):
                raise ProtectedStoreError(f"store.{field}: expected a sha256 digest")

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": PRIVATE_STORE_SCHEMA,
            "storeId": self.store_id,
            "version": self.version,
            "targetSetId": self.target_set_id,
            "targetSetDigest": self.target_set_digest,
            "split": self.split,
            "privateBundleDigest": self.private_bundle_digest,
            "bundleMetadataDigest": self.bundle_metadata_digest,
            "rightsReceiptDigest": self.rights_receipt_digest,
            "provenanceLedgerDigest": self.provenance_ledger_digest,
            "contaminationLedgerDigest": self.contamination_ledger_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "rendererRevision": self.renderer_revision,
            "recordCount": self.record_count,
            "accessPolicyDigest": self.access_policy_digest,
            "status": self.status,
        }
        if include_digest:
            value["storeDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def private_store_from_canonical(value: Any) -> PrivateStoreManifest:
    mapping = _mapping(value, "privateStore")
    required = (
        "schema", "storeId", "version", "targetSetId", "targetSetDigest", "split",
        "privateBundleDigest", "bundleMetadataDigest", "rightsReceiptDigest",
        "provenanceLedgerDigest", "contaminationLedgerDigest", "evaluatorProtocolDigest",
        "rendererRevision", "recordCount", "accessPolicyDigest", "status", "storeDigest",
    )
    _fields(mapping, required, "privateStore")
    if mapping["schema"] != PRIVATE_STORE_SCHEMA:
        raise ProtectedStoreError(f"privateStore.schema: expected {PRIVATE_STORE_SCHEMA!r}")
    _self_digest(mapping, "storeDigest", "privateStore")
    return PrivateStoreManifest(
        store_id=_string(mapping, "storeId", "privateStore"),
        version=_string(mapping, "version", "privateStore"),
        target_set_id=_string(mapping, "targetSetId", "privateStore"),
        target_set_digest=_digest(mapping, "targetSetDigest", "privateStore"),
        split=_string(mapping, "split", "privateStore"),
        private_bundle_digest=_digest(mapping, "privateBundleDigest", "privateStore"),
        bundle_metadata_digest=_digest(mapping, "bundleMetadataDigest", "privateStore"),
        rights_receipt_digest=_digest(mapping, "rightsReceiptDigest", "privateStore"),
        provenance_ledger_digest=_digest(mapping, "provenanceLedgerDigest", "privateStore"),
        contamination_ledger_digest=_digest(mapping, "contaminationLedgerDigest", "privateStore"),
        evaluator_protocol_digest=_digest(mapping, "evaluatorProtocolDigest", "privateStore"),
        renderer_revision=_string(mapping, "rendererRevision", "privateStore"),
        record_count=_integer(mapping, "recordCount", "privateStore"),
        access_policy_digest=_digest(mapping, "accessPolicyDigest", "privateStore"),
        status=_string(mapping, "status", "privateStore"),
    )


@dataclass(frozen=True)
class SelectionFreeze:
    freeze_id: str
    manifest_digest: str
    target_set_id: str
    target_set_digest: str
    discovery_bundle_digest: str
    candidate_set_digest: str
    candidate_count: int
    selection_rule_digest: str
    confirmation_sample_set_digest: str
    confirmation_randomness_digest: str
    evaluator_protocol_digest: str
    model_identity_digest: str
    created_at: str

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": SELECTION_FREEZE_SCHEMA,
            "freezeId": self.freeze_id,
            "manifestDigest": self.manifest_digest,
            "targetSetId": self.target_set_id,
            "targetSetDigest": self.target_set_digest,
            "discoveryBundleDigest": self.discovery_bundle_digest,
            "candidateSetDigest": self.candidate_set_digest,
            "candidateCount": self.candidate_count,
            "selectionRuleDigest": self.selection_rule_digest,
            "confirmationSampleSetDigest": self.confirmation_sample_set_digest,
            "confirmationRandomnessDigest": self.confirmation_randomness_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "modelIdentityDigest": self.model_identity_digest,
            "createdAt": self.created_at,
        }
        if include_digest:
            value["freezeDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def selection_freeze_from_canonical(value: Any) -> SelectionFreeze:
    mapping = _mapping(value, "selectionFreeze")
    required = (
        "schema", "freezeId", "manifestDigest", "targetSetId", "targetSetDigest",
        "discoveryBundleDigest", "candidateSetDigest", "candidateCount", "selectionRuleDigest",
        "confirmationSampleSetDigest", "confirmationRandomnessDigest", "evaluatorProtocolDigest",
        "modelIdentityDigest", "createdAt", "freezeDigest",
    )
    _fields(mapping, required, "selectionFreeze")
    if mapping["schema"] != SELECTION_FREEZE_SCHEMA:
        raise ProtectedStoreError(f"selectionFreeze.schema: expected {SELECTION_FREEZE_SCHEMA!r}")
    _self_digest(mapping, "freezeDigest", "selectionFreeze")
    for key in (
        "manifestDigest", "targetSetDigest", "discoveryBundleDigest", "candidateSetDigest",
        "selectionRuleDigest", "confirmationSampleSetDigest", "confirmationRandomnessDigest",
        "evaluatorProtocolDigest", "modelIdentityDigest",
    ):
        _digest(mapping, key, "selectionFreeze")
    return SelectionFreeze(
        freeze_id=_string(mapping, "freezeId", "selectionFreeze"),
        manifest_digest=mapping["manifestDigest"], target_set_id=_string(mapping, "targetSetId", "selectionFreeze"),
        target_set_digest=mapping["targetSetDigest"], discovery_bundle_digest=mapping["discoveryBundleDigest"],
        candidate_set_digest=mapping["candidateSetDigest"], candidate_count=_integer(mapping, "candidateCount", "selectionFreeze"),
        selection_rule_digest=mapping["selectionRuleDigest"], confirmation_sample_set_digest=mapping["confirmationSampleSetDigest"],
        confirmation_randomness_digest=mapping["confirmationRandomnessDigest"], evaluator_protocol_digest=mapping["evaluatorProtocolDigest"],
        model_identity_digest=mapping["modelIdentityDigest"], created_at=_string(mapping, "createdAt", "selectionFreeze"),
    )


@dataclass(frozen=True)
class StoreAccessReceipt:
    access_id: str
    store_digest: str
    private_bundle_digest: str
    phase: str
    role: str
    target_ids: tuple[str, ...]
    purpose: str
    created_at: str
    status: str

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": STORE_ACCESS_SCHEMA,
            "accessId": self.access_id,
            "storeDigest": self.store_digest,
            "privateBundleDigest": self.private_bundle_digest,
            "phase": self.phase,
            "role": self.role,
            "targetIds": list(self.target_ids),
            "purpose": self.purpose,
            "createdAt": self.created_at,
            "status": self.status,
        }
        if include_digest:
            value["receiptDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def store_access_from_canonical(value: Any) -> StoreAccessReceipt:
    mapping = _mapping(value, "storeAccess")
    required = ("schema", "accessId", "storeDigest", "privateBundleDigest", "phase", "role", "targetIds", "purpose", "createdAt", "status", "receiptDigest")
    _fields(mapping, required, "storeAccess")
    if mapping["schema"] != STORE_ACCESS_SCHEMA:
        raise ProtectedStoreError(f"storeAccess.schema: expected {STORE_ACCESS_SCHEMA!r}")
    _self_digest(mapping, "receiptDigest", "storeAccess")
    phase = _string(mapping, "phase", "storeAccess")
    if phase not in PHASES or _string(mapping, "role", "storeAccess") != phase:
        raise ProtectedStoreError("storeAccess.phase/role: role must equal a supported phase")
    status = _string(mapping, "status", "storeAccess")
    if status not in ACCESS_STATUSES:
        raise ProtectedStoreError(f"storeAccess.status: expected one of {ACCESS_STATUSES!r}")
    ids = mapping["targetIds"]
    if not isinstance(ids, list) or not ids or any(not isinstance(item, str) or not item for item in ids):
        raise ProtectedStoreError("storeAccess.targetIds: expected a non-empty list of strings")
    if len(ids) != len(set(ids)):
        raise ProtectedStoreError("storeAccess.targetIds: duplicate targetId")
    return StoreAccessReceipt(
        access_id=_string(mapping, "accessId", "storeAccess"), store_digest=_digest(mapping, "storeDigest", "storeAccess"),
        private_bundle_digest=_digest(mapping, "privateBundleDigest", "storeAccess"), phase=phase,
        role=phase, target_ids=tuple(ids), purpose=_string(mapping, "purpose", "storeAccess"),
        created_at=_string(mapping, "createdAt", "storeAccess"), status=status,
    )


@dataclass(frozen=True)
class PhaseRelease:
    release_id: str
    manifest_digest: str
    phase: str
    status: str
    selection_freeze_digest: str | None
    confirmation_sample_set_digest: str | None
    confirmation_randomness_digest: str | None
    confirmation_archive_digest: str | None
    analysis_manifest_digest: str | None
    created_at: str

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": PHASE_RELEASE_SCHEMA,
            "releaseId": self.release_id, "manifestDigest": self.manifest_digest,
            "phase": self.phase, "status": self.status,
            "selectionFreezeDigest": self.selection_freeze_digest,
            "confirmationSampleSetDigest": self.confirmation_sample_set_digest,
            "confirmationRandomnessDigest": self.confirmation_randomness_digest,
            "confirmationArchiveDigest": self.confirmation_archive_digest,
            "analysisManifestDigest": self.analysis_manifest_digest, "createdAt": self.created_at,
        }
        if include_digest:
            value["releaseDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def phase_release_from_canonical(value: Any) -> PhaseRelease:
    mapping = _mapping(value, "phaseRelease")
    required = (
        "schema", "releaseId", "manifestDigest", "phase", "status", "selectionFreezeDigest",
        "confirmationSampleSetDigest", "confirmationRandomnessDigest", "confirmationArchiveDigest",
        "analysisManifestDigest", "createdAt", "releaseDigest",
    )
    _fields(mapping, required, "phaseRelease")
    if mapping["schema"] != PHASE_RELEASE_SCHEMA:
        raise ProtectedStoreError(f"phaseRelease.schema: expected {PHASE_RELEASE_SCHEMA!r}")
    _self_digest(mapping, "releaseDigest", "phaseRelease")
    phase = _string(mapping, "phase", "phaseRelease")
    if phase not in PHASES or _string(mapping, "status", "phaseRelease") != "released":
        raise ProtectedStoreError("phaseRelease: only released supported phases may authorize access")
    for key in ("manifestDigest",):
        _digest(mapping, key, "phaseRelease")
    for key in ("selectionFreezeDigest", "confirmationSampleSetDigest", "confirmationRandomnessDigest", "confirmationArchiveDigest", "analysisManifestDigest"):
        if mapping[key] is not None and (not isinstance(mapping[key], str) or not is_digest(mapping[key])):
            raise ProtectedStoreError(f"phaseRelease.{key}: expected null or sha256 digest")
    return PhaseRelease(
        release_id=_string(mapping, "releaseId", "phaseRelease"), manifest_digest=mapping["manifestDigest"], phase=phase,
        status="released", selection_freeze_digest=mapping["selectionFreezeDigest"],
        confirmation_sample_set_digest=mapping["confirmationSampleSetDigest"], confirmation_randomness_digest=mapping["confirmationRandomnessDigest"],
        confirmation_archive_digest=mapping["confirmationArchiveDigest"], analysis_manifest_digest=mapping["analysisManifestDigest"],
        created_at=_string(mapping, "createdAt", "phaseRelease"),
    )


def validate_phase_access(
    *,
    manifest: Mapping[str, Any],
    store: Mapping[str, Any],
    access: Mapping[str, Any],
    freeze: Mapping[str, Any] | None = None,
    release: Mapping[str, Any] | None = None,
) -> tuple[str, ...]:
    """Validate a private read and return checked boundary names.

    Any mismatch raises ``ProtectedStoreError``.  No payload is read and no
    scientific denominator is opened by this function.
    """
    try:
        parsed_manifest = manifest_from_canonical(manifest)
    except (PilotManifestError, TypeError, ValueError) as exc:
        raise ProtectedStoreError(f"manifest: {exc}") from exc
    if parsed_manifest.schema_version != MANIFEST_SCHEMA_V2 or parsed_manifest.target_set_digest is None:
        raise ProtectedStoreError("manifest.targetSetDigest: protected access requires manifest schema 0.2.0")
    parsed_store = private_store_from_canonical(store)
    parsed_access = store_access_from_canonical(access)
    if parsed_store.status == "revoked":
        raise ProtectedStoreError("privateStore.status: store is revoked")
    if parsed_store.target_set_id != parsed_manifest.target_set_id or parsed_store.target_set_digest != parsed_manifest.target_set_digest:
        raise ProtectedStoreError("target-set identity mismatch between manifest and private store")
    if parsed_access.store_digest != parsed_store.digest or parsed_access.private_bundle_digest != parsed_store.private_bundle_digest:
        raise ProtectedStoreError("store access receipt is bound to a different store or private bundle")
    expected_split = "development" if parsed_access.phase == "discovery" else parsed_access.phase
    if expected_split != parsed_store.split:
        raise ProtectedStoreError("store access phase does not match store split")
    target_split = {item.target_id for item in parsed_manifest.targets if item.split == expected_split}
    if not set(parsed_access.target_ids) <= target_split:
        raise ProtectedStoreError("store access names a target outside the manifest phase split")
    if parsed_access.status != "granted":
        raise ProtectedStoreError("store access receipt is denied")
    checked = ["manifest", "privateStore", "storeAccess"]
    if parsed_access.phase == "discovery":
        return tuple(checked)
    if freeze is None or release is None:
        raise ProtectedStoreError("confirmation/held_out access requires selection freeze and phase release")
    parsed_freeze = selection_freeze_from_canonical(freeze)
    parsed_release = phase_release_from_canonical(release)
    if parsed_freeze.manifest_digest != parsed_manifest.digest or parsed_release.manifest_digest != parsed_manifest.digest:
        raise ProtectedStoreError("freeze or release is bound to a different manifest")
    if parsed_freeze.target_set_id != parsed_store.target_set_id or parsed_freeze.target_set_digest != parsed_store.target_set_digest:
        raise ProtectedStoreError("selection freeze target-set identity mismatch")
    if parsed_freeze.evaluator_protocol_digest != parsed_store.evaluator_protocol_digest:
        raise ProtectedStoreError("selection freeze evaluator protocol mismatch")
    if parsed_release.phase != parsed_access.phase or parsed_release.selection_freeze_digest != parsed_freeze.digest:
        raise ProtectedStoreError("phase release does not authorize this phase or freeze")
    if parsed_release.confirmation_sample_set_digest != parsed_freeze.confirmation_sample_set_digest:
        raise ProtectedStoreError("phase release sample-set mismatch")
    if parsed_release.confirmation_randomness_digest != parsed_freeze.confirmation_randomness_digest:
        raise ProtectedStoreError("phase release randomness mismatch")
    if parsed_access.phase == "held_out" and (parsed_release.confirmation_archive_digest is None or parsed_release.analysis_manifest_digest is None):
        raise ProtectedStoreError("held_out release requires confirmation archive and analysis manifest digests")
    return tuple(checked + ["selectionFreeze", "phaseRelease"])


__all__ = [
    "ACCESS_STATUSES", "PHASES", "STORE_SPLITS", "PHASE_RELEASE_SCHEMA", "PRIVATE_STORE_SCHEMA",
    "SELECTION_FREEZE_SCHEMA", "STORE_ACCESS_SCHEMA", "ProtectedStoreError",
    "PrivateStoreManifest", "SelectionFreeze", "StoreAccessReceipt", "PhaseRelease",
    "private_store_from_canonical", "selection_freeze_from_canonical",
    "store_access_from_canonical", "phase_release_from_canonical", "validate_phase_access",
]
