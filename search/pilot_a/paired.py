"""Failure-inclusive paired method records for Pilot A.

This module freezes the *input* to a cross-method comparison.  It does not
run a model, score a candidate, or certify a result.  A record binds one
method, target, model revision, seed, and declared budget to a digest-only
request/receipt reference.  Failed and indeterminate runs remain first-class
records so downstream analysis can use an unconditional denominator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import BudgetVector, PilotManifest, PilotManifestError

PAIRED_ARCHIVE_SCHEMA = "aleph-pilot-a-paired-archive/0.1.0"
METHOD_RECORD_SCHEMA = "aleph-pilot-a-method-record/0.1.0"
RUN_STATUSES = ("completed", "failed", "indeterminate", "blocked")


class PairedArchiveError(ValueError):
    """Raised when a paired record or archive violates its frozen contract."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PairedArchiveError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise PairedArchiveError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise PairedArchiveError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise PairedArchiveError(f"{where}.{key}: expected a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise PairedArchiveError(f"{where}.{key}: expected sha256:<64 hex> digest")
    return item


def _optional_digest(value: Mapping[str, Any], key: str, where: str) -> str | None:
    item = value[key]
    if item is not None and (not isinstance(item, str) or not is_digest(item)):
        raise PairedArchiveError(f"{where}.{key}: expected null or sha256:<64 hex> digest")
    return item


@dataclass(frozen=True)
class MethodRunRecord:
    """One method×target×seed input row, including non-success outcomes."""

    manifest_digest: str
    method_id: str
    target_id: str
    model_id: str
    model_revision: str
    seed: str
    access_tier: str
    budget: BudgetVector
    status: str
    request_digest: str
    receipt_digest: str | None = None
    failure_code: str | None = None
    failure_detail_digest: str | None = None

    def __post_init__(self) -> None:
        if not is_digest(self.manifest_digest):
            raise PairedArchiveError("record.manifestDigest must be a sha256 digest")
        for name in ("method_id", "target_id", "model_id", "model_revision", "seed", "access_tier"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise PairedArchiveError(f"record.{name} must be a non-empty string")
        if self.status not in RUN_STATUSES:
            raise PairedArchiveError(f"record.status must be one of {RUN_STATUSES!r}")
        if not is_digest(self.request_digest):
            raise PairedArchiveError("record.requestDigest must be a sha256 digest")
        for name in ("receipt_digest", "failure_detail_digest"):
            value = getattr(self, name)
            if value is not None and not is_digest(value):
                raise PairedArchiveError(f"record.{name} must be null or a sha256 digest")
        if self.status == "completed" and self.receipt_digest is None:
            raise PairedArchiveError("completed records require receiptDigest")
        if self.status in ("failed", "blocked") and not self.failure_code:
            raise PairedArchiveError(f"{self.status} records require failureCode")
        if self.failure_code is not None and (not isinstance(self.failure_code, str) or not self.failure_code):
            raise PairedArchiveError("record.failureCode must be null or a non-empty string")

    @property
    def record_id(self) -> str:
        return digest(self.to_canonical(include_id=False))

    def to_canonical(self, *, include_id: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": METHOD_RECORD_SCHEMA,
            "manifestDigest": self.manifest_digest,
            "methodId": self.method_id,
            "targetId": self.target_id,
            "model": {"id": self.model_id, "revision": self.model_revision},
            "seed": self.seed,
            "accessTier": self.access_tier,
            "budget": self.budget.to_canonical(),
            "status": self.status,
            "requestDigest": self.request_digest,
            "receiptDigest": self.receipt_digest,
            "failureCode": self.failure_code,
            "failureDetailDigest": self.failure_detail_digest,
        }
        if include_id:
            value["recordId"] = self.record_id
        return canonicalize(value)


@dataclass(frozen=True)
class MethodFacade:
    """Bind a declared manifest method before producing run records."""

    manifest: PilotManifest
    method_id: str

    def __post_init__(self) -> None:
        methods = [method for method in self.manifest.methods if method.method_id == self.method_id]
        if len(methods) != 1:
            raise PairedArchiveError(f"unknown or duplicate methodId: {self.method_id!r}")

    @property
    def method(self):
        return next(method for method in self.manifest.methods if method.method_id == self.method_id)

    def record(
        self,
        target_id: str,
        seed: str,
        status: str,
        *,
        request_payload: Mapping[str, Any],
        receipt_payload: Mapping[str, Any] | None = None,
        failure_code: str | None = None,
        failure_detail_payload: Mapping[str, Any] | None = None,
    ) -> MethodRunRecord:
        targets = [target for target in self.manifest.targets if target.target_id == target_id]
        if len(targets) != 1:
            raise PairedArchiveError(f"unknown or duplicate targetId: {target_id!r}")
        if not isinstance(request_payload, Mapping):
            raise PairedArchiveError("request_payload must be a mapping")
        if receipt_payload is not None and not isinstance(receipt_payload, Mapping):
            raise PairedArchiveError("receipt_payload must be a mapping or None")
        if failure_detail_payload is not None and not isinstance(failure_detail_payload, Mapping):
            raise PairedArchiveError("failure_detail_payload must be a mapping or None")
        return MethodRunRecord(
            manifest_digest=self.manifest.digest,
            method_id=self.method.method_id,
            target_id=target_id,
            model_id=self.manifest.model_id,
            model_revision=self.manifest.model_revision,
            seed=seed,
            access_tier=self.method.access_tier,
            budget=self.method.budget,
            status=status,
            request_digest=digest(request_payload),
            receipt_digest=digest(receipt_payload) if receipt_payload is not None else None,
            failure_code=failure_code,
            failure_detail_digest=digest(failure_detail_payload) if failure_detail_payload is not None else None,
        )


@dataclass(frozen=True)
class PairedArchive:
    """Digest-bound collection of method records for one Pilot A manifest."""

    manifest_digest: str
    records: tuple[MethodRunRecord, ...] = ()

    def __post_init__(self) -> None:
        if not is_digest(self.manifest_digest):
            raise PairedArchiveError("archive.manifestDigest must be a sha256 digest")
        ids = [record.record_id for record in self.records]
        if len(ids) != len(set(ids)):
            raise PairedArchiveError("archive contains duplicate recordId")
        keys = [(record.method_id, record.target_id, record.seed) for record in self.records]
        if len(keys) != len(set(keys)):
            raise PairedArchiveError("archive contains duplicate methodId/targetId/seed")
        for record in self.records:
            if record.manifest_digest != self.manifest_digest:
                raise PairedArchiveError("record manifestDigest disagrees with archive")

    @classmethod
    def for_manifest(cls, manifest: PilotManifest) -> "PairedArchive":
        return cls(manifest_digest=manifest.digest)

    def append(self, record: MethodRunRecord) -> "PairedArchive":
        return PairedArchive(self.manifest_digest, self.records + (record,))

    def validate_manifest(self, manifest: PilotManifest) -> None:
        """Check record-level declarations against the frozen manifest.

        The archive intentionally stores only the manifest digest so it can be
        serialized without duplicating the declaration.  Callers that have the
        declaration available should invoke this check before analysis.  It
        catches a record that is internally well-formed but uses a different
        model, target, access tier, or budget than the study declared.
        """
        if not isinstance(manifest, PilotManifest):
            raise PairedArchiveError("manifest must be a PilotManifest")
        if manifest.digest != self.manifest_digest:
            raise PairedArchiveError("archive.manifestDigest disagrees with manifest")
        methods = {method.method_id: method for method in manifest.methods}
        targets = {target.target_id for target in manifest.targets}
        for record in self.records:
            method = methods.get(record.method_id)
            if method is None:
                raise PairedArchiveError(f"record.methodId is not declared by manifest: {record.method_id!r}")
            if record.target_id not in targets:
                raise PairedArchiveError(f"record.targetId is not declared by manifest: {record.target_id!r}")
            if record.model_id != manifest.model_id or record.model_revision != manifest.model_revision:
                raise PairedArchiveError("record.model disagrees with manifest")
            if record.access_tier != method.access_tier:
                raise PairedArchiveError("record.accessTier disagrees with manifest method")
            if record.budget != method.budget:
                raise PairedArchiveError("record.budget disagrees with manifest method")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": PAIRED_ARCHIVE_SCHEMA,
            "manifestDigest": self.manifest_digest,
            "records": [record.to_canonical() for record in self.records],
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())

    def replay(self) -> dict[str, Any]:
        """Return failure-inclusive counts without interpreting scores."""
        by_status = {status: 0 for status in RUN_STATUSES}
        by_method: dict[str, dict[str, int]] = {}
        for record in self.records:
            by_status[record.status] += 1
            counts = by_method.setdefault(record.method_id, {status: 0 for status in RUN_STATUSES})
            counts[record.status] += 1
        return canonicalize({
            "schema": "aleph-pilot-a-paired-replay/0.1.0",
            "archiveDigest": self.digest,
            "records": len(self.records),
            "byStatus": by_status,
            "byMethod": by_method,
        })


def _budget_from_manifest(value: Any, where: str) -> BudgetVector:
    from .manifest import _budget_from_canonical  # local import keeps public surface narrow

    try:
        return _budget_from_canonical(value, where)
    except PilotManifestError as exc:
        raise PairedArchiveError(str(exc)) from exc


def method_record_from_canonical(value: Any) -> MethodRunRecord:
    mapping = _mapping(value, "record")
    required = (
        "schema", "recordId", "manifestDigest", "methodId", "targetId", "model",
        "seed", "accessTier", "budget", "status", "requestDigest", "receiptDigest",
        "failureCode", "failureDetailDigest",
    )
    _fields(mapping, required, "record")
    if mapping["schema"] != METHOD_RECORD_SCHEMA:
        raise PairedArchiveError(f"record.schema: expected {METHOD_RECORD_SCHEMA!r}")
    model = _mapping(mapping["model"], "record.model")
    _fields(model, ("id", "revision"), "record.model")
    failure_code = mapping["failureCode"]
    if failure_code is not None and (not isinstance(failure_code, str) or not failure_code):
        raise PairedArchiveError("record.failureCode must be null or a non-empty string")
    record = MethodRunRecord(
        manifest_digest=_digest(mapping, "manifestDigest", "record"),
        method_id=_string(mapping, "methodId", "record"),
        target_id=_string(mapping, "targetId", "record"),
        model_id=_string(model, "id", "record.model"),
        model_revision=_string(model, "revision", "record.model"),
        seed=_string(mapping, "seed", "record"),
        access_tier=_string(mapping, "accessTier", "record"),
        budget=_budget_from_manifest(mapping["budget"], "record.budget"),
        status=_string(mapping, "status", "record"),
        request_digest=_digest(mapping, "requestDigest", "record"),
        receipt_digest=_optional_digest(mapping, "receiptDigest", "record"),
        failure_code=failure_code,
        failure_detail_digest=_optional_digest(mapping, "failureDetailDigest", "record"),
    )
    declared = _string(mapping, "recordId", "record")
    if declared != record.record_id:
        raise PairedArchiveError("record.recordId does not match the canonical record")
    return record


def paired_archive_from_canonical(
    value: Any,
    *,
    manifest: PilotManifest | None = None,
) -> PairedArchive:
    """Parse an archive and optionally validate it against its declaration.

    Parsing alone verifies the archive's self-contained canonical contract.
    Supplying ``manifest`` additionally verifies cross-object semantics that
    cannot be inferred from the archive digest alone.
    """
    mapping = _mapping(value, "archive")
    _fields(mapping, ("schema", "manifestDigest", "records"), "archive")
    if mapping["schema"] != PAIRED_ARCHIVE_SCHEMA:
        raise PairedArchiveError(f"archive.schema: expected {PAIRED_ARCHIVE_SCHEMA!r}")
    records = mapping["records"]
    if not isinstance(records, list):
        raise PairedArchiveError("archive.records must be a list")
    archive = PairedArchive(
        manifest_digest=_digest(mapping, "manifestDigest", "archive"),
        records=tuple(method_record_from_canonical(item) for item in records),
    )
    if canonicalize(mapping) != archive.to_canonical():
        raise PairedArchiveError("archive is not in canonical form")
    if manifest is not None:
        archive.validate_manifest(manifest)
    return archive


__all__ = [
    "METHOD_RECORD_SCHEMA",
    "PAIRED_ARCHIVE_SCHEMA",
    "RUN_STATUSES",
    "MethodFacade",
    "MethodRunRecord",
    "PairedArchive",
    "PairedArchiveError",
    "method_record_from_canonical",
    "paired_archive_from_canonical",
]
