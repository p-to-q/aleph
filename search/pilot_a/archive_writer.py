"""Append-only writer for one declared Pilot-A scientific archive.

The writer is a declaration and coverage boundary.  It never runs a model or
an evaluator.  Every appended record must belong to the bound manifest and
coverage denominator, and ``finalize`` refuses partial archives.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .archive_coverage import (
    ArchiveCoverageError,
    ArchiveCoverageResult,
    ArchiveCoverageSpec,
    validate_archive_coverage,
)
from .manifest import PilotManifest
from .paired import MethodRunRecord, PairedArchive, PairedArchiveError


ARCHIVE_WRITER_SCHEMA = "aleph-pilot-a-archive-writer/0.1.0"


class ArchiveWriterError(ValueError):
    """Raised when a record cannot be appended to the declared denominator."""


@dataclass
class ScientificArchiveWriter:
    """Build one immutable ``PairedArchive`` under a fixed coverage spec."""

    manifest: PilotManifest
    coverage: ArchiveCoverageSpec
    _archive: PairedArchive = field(init=False)
    _keys: set[tuple[str, str, str]] = field(init=False, repr=False)
    _finalized: bool = field(init=False, default=False, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.manifest, PilotManifest):
            raise ArchiveWriterError("manifest must be a PilotManifest")
        if not isinstance(self.coverage, ArchiveCoverageSpec):
            raise ArchiveWriterError("coverage must be an ArchiveCoverageSpec")
        declared_methods = {method.method_id for method in self.manifest.methods}
        if not set(self.coverage.method_ids) <= declared_methods:
            unknown = sorted(set(self.coverage.method_ids) - declared_methods)
            raise ArchiveWriterError(f"coverage contains unknown methodId(s): {unknown!r}")
        declared_targets = {
            target.target_id for target in self.manifest.targets if target.split == self.coverage.split
        }
        if set(self.coverage.target_ids) != declared_targets:
            raise ArchiveWriterError("coverage targetIds do not match manifest split")
        self._archive = PairedArchive.for_manifest(self.manifest)
        self._keys = set()

    @property
    def archive(self) -> PairedArchive:
        """Return the current immutable archive snapshot."""
        return self._archive

    @property
    def finalized(self) -> bool:
        return self._finalized

    def append(self, record: MethodRunRecord) -> None:
        """Append one record after checking every denominator identity."""
        if self._finalized:
            raise ArchiveWriterError("cannot append after finalize")
        if not isinstance(record, MethodRunRecord):
            raise ArchiveWriterError("record must be a MethodRunRecord")
        if record.manifest_digest != self.manifest.digest:
            raise ArchiveWriterError("record manifestDigest disagrees with writer manifest")
        if record.method_id not in self.coverage.method_ids:
            raise ArchiveWriterError(f"record methodId is outside coverage: {record.method_id!r}")
        if record.target_id not in self.coverage.target_ids:
            raise ArchiveWriterError(f"record targetId is outside coverage: {record.target_id!r}")
        if record.seed not in self.coverage.seeds:
            raise ArchiveWriterError(f"record seed is outside coverage: {record.seed!r}")
        key = (record.method_id, record.target_id, record.seed)
        if key in self._keys:
            raise ArchiveWriterError(f"duplicate methodId/targetId/seed key: {key!r}")
        try:
            candidate = self._archive.append(record)
            candidate.validate_manifest(self.manifest)
        except PairedArchiveError as exc:
            raise ArchiveWriterError(str(exc)) from exc
        self._archive = candidate
        self._keys.add(key)

    def finalize(self) -> tuple[PairedArchive, ArchiveCoverageResult]:
        """Validate exact denominator coverage and return immutable outputs."""
        if self._finalized:
            raise ArchiveWriterError("archive writer is already finalized")
        try:
            result = validate_archive_coverage(self._archive, self.manifest, self.coverage)
        except ArchiveCoverageError as exc:
            raise ArchiveWriterError(str(exc)) from exc
        self._finalized = True
        return self._archive, result


__all__ = [
    "ARCHIVE_WRITER_SCHEMA",
    "ArchiveWriterError",
    "ScientificArchiveWriter",
]
