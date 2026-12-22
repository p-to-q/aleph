"""Fail-closed denominator coverage checks for scientific Pilot-A archives.

This module validates archive *coverage declarations*.  It does not score
outputs, execute evaluators, or decide whether a completed receipt is correct.
A scientific denominator is complete only when every declared target in one
split has exactly one record for every allowed method and predeclared seed.
Failure and blocked rows satisfy coverage as states, while omitted rows and
unexpected rows are rejected.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import PilotManifest, PilotManifestError, SPLITS
from .paired import PairedArchive, PairedArchiveError, RUN_STATUSES

ARCHIVE_COVERAGE_SCHEMA = "aleph-pilot-a-archive-coverage/0.1.0"
ARCHIVE_COVERAGE_RESULT_SCHEMA = "aleph-pilot-a-archive-coverage-result/0.1.0"


class ArchiveCoverageError(ValueError):
    """Raised when a scientific archive is partial or outside its declaration."""


def _coverage_mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ArchiveCoverageError(f"{where} must be a mapping")
    return value


def _coverage_strings(value: Any, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ArchiveCoverageError(f"{where} must be a list of non-empty strings")
    return tuple(value)


def _nonempty_unique(values: tuple[str, ...], where: str) -> tuple[str, ...]:
    if not values or any(not isinstance(value, str) or not value for value in values):
        raise ArchiveCoverageError(f"{where} must contain non-empty strings")
    if len(set(values)) != len(values):
        raise ArchiveCoverageError(f"{where} must not contain duplicates")
    return values


@dataclass(frozen=True)
class ArchiveCoverageSpec:
    """Pre-registered denominator keys for one target split."""

    split: str
    method_ids: tuple[str, ...]
    seeds: tuple[str, ...]
    target_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.split not in SPLITS:
            raise ArchiveCoverageError(f"coverage.split must be one of {SPLITS!r}")
        _nonempty_unique(self.method_ids, "coverage.method_ids")
        _nonempty_unique(self.seeds, "coverage.seeds")
        _nonempty_unique(self.target_ids, "coverage.target_ids")

    @property
    def key_tuples(self) -> tuple[tuple[str, str, str], ...]:
        # Canonical ordering makes the declaration and diagnostics stable.
        return tuple(sorted(product(self.method_ids, self.target_ids, self.seeds)))

    @classmethod
    def for_manifest(
        cls,
        manifest: PilotManifest,
        *,
        split: str,
        method_ids: tuple[str, ...],
        seeds: tuple[str, ...],
    ) -> "ArchiveCoverageSpec":
        if not isinstance(manifest, PilotManifest):
            raise ArchiveCoverageError("manifest must be a PilotManifest")
        targets = tuple(sorted(target.target_id for target in manifest.targets if target.split == split))
        if not targets:
            raise ArchiveCoverageError(f"manifest has no targets in split {split!r}")
        declared = {method.method_id for method in manifest.methods}
        unknown = sorted(set(method_ids) - declared)
        if unknown:
            raise ArchiveCoverageError(f"coverage.method_ids are not declared by manifest: {unknown!r}")
        return cls(split=split, method_ids=method_ids, seeds=seeds, target_ids=targets)

    @property
    def expected_count(self) -> int:
        return len(self.method_ids) * len(self.target_ids) * len(self.seeds)

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": ARCHIVE_COVERAGE_SCHEMA,
            "split": self.split,
            "targetIds": list(self.target_ids),
            "methodIds": list(self.method_ids),
            "seeds": list(self.seeds),
        }
        if include_digest:
            value["coverageDigest"] = self.digest
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def archive_coverage_from_canonical(value: Any) -> ArchiveCoverageSpec:
    """Parse and verify a canonical denominator declaration.

    The promotion gate uses this parser so a coverage declaration cannot be
    treated as an opaque digest.  The parser validates the self-digest and
    rejects unknown or reordered fields through canonical round-tripping.
    """

    mapping = _coverage_mapping(value, "coverage")
    required = {"schema", "split", "targetIds", "methodIds", "seeds", "coverageDigest"}
    unknown = sorted(set(mapping) - required)
    missing = sorted(required - set(mapping))
    if unknown:
        raise ArchiveCoverageError(f"coverage has unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ArchiveCoverageError(f"coverage is missing field(s): {', '.join(missing)}")
    if mapping["schema"] != ARCHIVE_COVERAGE_SCHEMA:
        raise ArchiveCoverageError(f"coverage.schema must be {ARCHIVE_COVERAGE_SCHEMA!r}")
    if not isinstance(mapping["split"], str):
        raise ArchiveCoverageError("coverage.split must be a string")
    spec = ArchiveCoverageSpec(
        split=mapping["split"],
        target_ids=_coverage_strings(mapping["targetIds"], "coverage.targetIds"),
        method_ids=_coverage_strings(mapping["methodIds"], "coverage.methodIds"),
        seeds=_coverage_strings(mapping["seeds"], "coverage.seeds"),
    )
    declared = mapping["coverageDigest"]
    if not isinstance(declared, str) or not is_digest(declared):
        raise ArchiveCoverageError("coverage.coverageDigest must be a sha256 digest")
    if declared != spec.digest:
        raise ArchiveCoverageError("coverage.coverageDigest does not bind the declaration")
    if canonicalize(mapping) != spec.to_canonical():
        raise ArchiveCoverageError("coverage is not in canonical form")
    return spec


@dataclass(frozen=True)
class ArchiveCoverageResult:
    """Auditable result of an exact coverage check."""

    manifest_digest: str
    archive_digest: str
    coverage_digest: str
    split: str
    expected_records: int
    observed_records: int
    missing_keys: tuple[tuple[str, str, str], ...]
    extra_keys: tuple[tuple[str, str, str], ...]
    by_status: Mapping[str, int]

    def __post_init__(self) -> None:
        for name in ("manifest_digest", "archive_digest", "coverage_digest"):
            if not is_digest(getattr(self, name)):
                raise ArchiveCoverageError(f"{name} must be a sha256 digest")
        if self.expected_records < 0 or self.observed_records < 0:
            raise ArchiveCoverageError("record counts must be non-negative")
        if set(self.by_status) != set(RUN_STATUSES):
            raise ArchiveCoverageError("by_status must include every failure-inclusive status")

    @property
    def complete(self) -> bool:
        return not self.missing_keys and not self.extra_keys and self.expected_records == self.observed_records

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": ARCHIVE_COVERAGE_RESULT_SCHEMA,
            "manifestDigest": self.manifest_digest,
            "archiveDigest": self.archive_digest,
            "coverageDigest": self.coverage_digest,
            "split": self.split,
            "expectedRecords": self.expected_records,
            "observedRecords": self.observed_records,
            "missingKeys": [list(key) for key in self.missing_keys],
            "extraKeys": [list(key) for key in self.extra_keys],
            "complete": self.complete,
            "byStatus": dict(self.by_status),
        })


def check_archive_coverage(
    archive: PairedArchive,
    manifest: PilotManifest,
    coverage: ArchiveCoverageSpec,
) -> ArchiveCoverageResult:
    """Return an exact coverage result without silently dropping any row."""

    if not isinstance(archive, PairedArchive):
        raise ArchiveCoverageError("archive must be a PairedArchive")
    if not isinstance(manifest, PilotManifest):
        raise ArchiveCoverageError("manifest must be a PilotManifest")
    if not isinstance(coverage, ArchiveCoverageSpec):
        raise ArchiveCoverageError("coverage must be an ArchiveCoverageSpec")
    try:
        archive.validate_manifest(manifest)
    except PairedArchiveError as exc:
        raise ArchiveCoverageError(str(exc)) from exc
    if archive.manifest_digest != manifest.digest:
        raise ArchiveCoverageError("archive.manifestDigest disagrees with manifest")
    if not coverage.target_ids:
        raise ArchiveCoverageError("coverage is not bound to a manifest target split")
    declared_target_ids = {target.target_id for target in manifest.targets if target.split == coverage.split}
    if set(coverage.target_ids) != declared_target_ids:
        raise ArchiveCoverageError("coverage targetIds do not match manifest split")

    expected = set(product(coverage.method_ids, coverage.target_ids, coverage.seeds))
    observed = {(record.method_id, record.target_id, record.seed) for record in archive.records}
    missing = tuple(sorted(expected - observed))
    extra = tuple(sorted(observed - expected))
    by_status = {status: 0 for status in RUN_STATUSES}
    for record in archive.records:
        by_status[record.status] += 1
    return ArchiveCoverageResult(
        manifest_digest=manifest.digest,
        archive_digest=archive.digest,
        coverage_digest=coverage.digest,
        split=coverage.split,
        expected_records=len(expected),
        observed_records=len(observed),
        missing_keys=missing,
        extra_keys=extra,
        by_status=by_status,
    )


def validate_archive_coverage(
    archive: PairedArchive,
    manifest: PilotManifest,
    coverage: ArchiveCoverageSpec,
) -> ArchiveCoverageResult:
    """Validate and reject any partial or out-of-scope scientific archive."""

    result = check_archive_coverage(archive, manifest, coverage)
    if result.missing_keys or result.extra_keys:
        details = []
        if result.missing_keys:
            details.append(f"missing expected method/target/seed rows: {list(result.missing_keys)!r}")
        if result.extra_keys:
            details.append(f"rows outside the declared denominator: {list(result.extra_keys)!r}")
        raise ArchiveCoverageError("archive coverage rejected: " + "; ".join(details))
    if not result.complete:
        raise ArchiveCoverageError("archive coverage is incomplete")
    return result


__all__ = [
    "ARCHIVE_COVERAGE_SCHEMA",
    "ARCHIVE_COVERAGE_RESULT_SCHEMA",
    "ArchiveCoverageError",
    "ArchiveCoverageSpec",
    "ArchiveCoverageResult",
    "archive_coverage_from_canonical",
    "check_archive_coverage",
    "validate_archive_coverage",
]
