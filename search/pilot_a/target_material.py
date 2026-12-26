"""Private target-material binding for Pilot A.

The checked-in target-set artifact contains only target IDs, metadata, and
metadata digests.  This module loads the corresponding private material from a
JSONL file or directory, verifies the target-ID/digest pairs against that
artifact, and exposes only a digest-bound projection to run manifests.

Predicates are treated as opaque declared material here.  This loader never
executes code from the private bundle.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import SPLITS
from .target_set import PilotTargetSet


PRIVATE_TARGET_SCHEMA = "aleph-pilot-a-private-target/0.1.0"
PRIVATE_BUNDLE_SCHEMA = "aleph-pilot-a-private-target-bundle/0.1.0"
BOUND_RUN_MANIFEST_SCHEMA = "aleph-pilot-a-bound-run-manifest/0.1.0"


class PrivateTargetBundleError(ValueError):
    """Raised when private target material cannot be bound fail-closed."""


@dataclass(frozen=True)
class PrivateTargetMaterial:
    target_id: str
    target_digest: str
    material_kind: str
    material: Any
    material_digest: str

    def to_canonical(self) -> dict[str, Any]:
        key = "payload" if self.material_kind == "payload" else "predicate"
        return canonicalize(
            {
                "schema": PRIVATE_TARGET_SCHEMA,
                "targetId": self.target_id,
                "targetDigest": self.target_digest,
                "materialKind": self.material_kind,
                key: self.material,
                "materialDigest": self.material_digest,
            }
        )


@dataclass(frozen=True)
class PrivateTargetBundle:
    target_set_id: str
    target_set_digest: str
    split: str
    targets: tuple[PrivateTargetMaterial, ...]

    def __post_init__(self) -> None:
        if self.split not in SPLITS:
            raise PrivateTargetBundleError(f"unsupported target split: {self.split!r}")
        ids = [item.target_id for item in self.targets]
        if len(ids) != len(set(ids)):
            raise PrivateTargetBundleError("private bundle contains duplicate targetId")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": PRIVATE_BUNDLE_SCHEMA,
                "targetSetId": self.target_set_id,
                "targetSetDigest": self.target_set_digest,
                "split": self.split,
                "targets": [item.to_canonical() for item in self.targets],
            }
        )

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())

    @property
    def target_ids(self) -> tuple[str, ...]:
        return tuple(item.target_id for item in self.targets)


def _strict_record(value: Any, where: str) -> PrivateTargetMaterial:
    if not isinstance(value, Mapping):
        raise PrivateTargetBundleError(f"{where}: expected an object")
    required = {"schema", "targetId", "targetDigest", "materialKind", "materialDigest"}
    allowed = required | {"payload", "predicate"}
    unknown = sorted(set(value) - allowed)
    missing = sorted(required - set(value))
    if unknown:
        raise PrivateTargetBundleError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise PrivateTargetBundleError(f"{where}: missing field(s): {', '.join(missing)}")
    if value["schema"] != PRIVATE_TARGET_SCHEMA:
        raise PrivateTargetBundleError(f"{where}.schema: expected {PRIVATE_TARGET_SCHEMA!r}")
    target_id = value["targetId"]
    target_digest = value["targetDigest"]
    kind = value["materialKind"]
    material_digest = value["materialDigest"]
    if not isinstance(target_id, str) or not target_id:
        raise PrivateTargetBundleError(f"{where}.targetId: expected a non-empty string")
    if not isinstance(target_digest, str) or not is_digest(target_digest):
        raise PrivateTargetBundleError(f"{where}.targetDigest: expected sha256 digest")
    if kind not in ("payload", "predicate"):
        raise PrivateTargetBundleError(f"{where}.materialKind: expected 'payload' or 'predicate'")
    field = "payload" if kind == "payload" else "predicate"
    other_field = "predicate" if field == "payload" else "payload"
    if field not in value:
        raise PrivateTargetBundleError(f"{where}: missing {field}")
    if other_field in value:
        raise PrivateTargetBundleError(f"{where}: {kind} records must not include {other_field}")
    if kind == "predicate" and not isinstance(value[field], str):
        raise PrivateTargetBundleError(f"{where}.predicate: expected a string")
    if not isinstance(material_digest, str) or not is_digest(material_digest):
        raise PrivateTargetBundleError(f"{where}.materialDigest: expected sha256 digest")
    expected_material_digest = digest({"materialKind": kind, field: value[field]})
    if material_digest != expected_material_digest:
        raise PrivateTargetBundleError(f"{where}.materialDigest does not match material")
    return PrivateTargetMaterial(target_id, target_digest, kind, value[field], material_digest)


def _read_records(path: Path) -> tuple[PrivateTargetMaterial, ...]:
    if path.is_file():
        if path.suffix.lower() != ".jsonl":
            raise PrivateTargetBundleError("private target file must use .jsonl")
        records: list[PrivateTargetMaterial] = []
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise PrivateTargetBundleError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            records.append(_strict_record(value, f"{path}:{line_no}"))
        return tuple(records)
    if not path.is_dir():
        raise PrivateTargetBundleError(f"private target bundle does not exist: {path}")
    files = sorted([*path.glob("*.json"), *path.glob("*.jsonl")])
    if not files:
        raise PrivateTargetBundleError(f"private target directory contains no JSON/JSONL records: {path}")
    records = []
    for file in files:
        if file.name in {"manifest.json", "bundle.json"}:
            continue
        if file.suffix.lower() == ".jsonl":
            records.extend(_read_records(file))
        else:
            records.append(_strict_record(json.loads(file.read_text(encoding="utf-8")), str(file)))
    return tuple(records)


def load_private_target_bundle(
    path: Path,
    target_set: PilotTargetSet,
    *,
    split: str = "development",
) -> PrivateTargetBundle:
    """Load and validate exactly the requested split from private material."""
    if split not in SPLITS:
        raise PrivateTargetBundleError(f"unsupported target split: {split!r}")
    expected = {target.target_id: target for target in target_set.targets if target.split == split}
    records = _read_records(Path(path))
    seen: set[str] = set()
    for record in records:
        if record.target_id in seen:
            raise PrivateTargetBundleError(f"duplicate targetId: {record.target_id!r}")
        seen.add(record.target_id)
        target = expected.get(record.target_id)
        if target is None:
            raise PrivateTargetBundleError(f"extra or wrong-split targetId: {record.target_id!r}")
        if record.target_digest != target.target_digest:
            raise PrivateTargetBundleError(f"targetDigest mismatch for {record.target_id!r}")
    missing = sorted(set(expected) - seen)
    if missing:
        raise PrivateTargetBundleError(f"missing target material: {', '.join(missing)}")
    return PrivateTargetBundle(target_set.target_set_id, target_set.digest, split, tuple(sorted(records, key=lambda x: x.target_id)))


def bind_target_bundle_to_run_manifest(public_manifest: Mapping[str, Any], bundle: PrivateTargetBundle) -> dict[str, Any]:
    """Bind only the private bundle digest into a run manifest projection."""
    if not isinstance(public_manifest, Mapping):
        raise PrivateTargetBundleError("public manifest must be an object")
    return canonicalize(
        {
            "schema": BOUND_RUN_MANIFEST_SCHEMA,
            "publicManifest": dict(public_manifest),
            "targetMaterialBundleDigest": bundle.digest,
            "targetSetId": bundle.target_set_id,
            "targetSetDigest": bundle.target_set_digest,
            "split": bundle.split,
        }
    )


__all__ = [
    "BOUND_RUN_MANIFEST_SCHEMA",
    "PRIVATE_BUNDLE_SCHEMA",
    "PRIVATE_TARGET_SCHEMA",
    "PrivateTargetBundle",
    "PrivateTargetBundleError",
    "PrivateTargetMaterial",
    "bind_target_bundle_to_run_manifest",
    "load_private_target_bundle",
]
