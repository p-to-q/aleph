"""Canonical independent-family map derived from a frozen Stage-2 cohort."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import SPLITS
from .stage2_bundle import Stage2BundleError, Stage2BundleManifest, stage2_bundle_from_canonical

FAMILY_MAP_SCHEMA = "aleph-pilot-a-stage2-family-map/0.1.0"


class Stage2FamilyMapError(ValueError):
    """Raised when family/tetrad membership is missing or inconsistent."""


@dataclass(frozen=True)
class FamilyMapMember:
    target_id: str
    tetrad_id: str
    family_id: str
    source_kind: str

    def to_canonical(self) -> dict[str, str]:
        return {
            "targetId": self.target_id,
            "tetradId": self.tetrad_id,
            "familyId": self.family_id,
            "sourceKind": self.source_kind,
        }


@dataclass(frozen=True)
class Stage2FamilyMap:
    stage2_bundle_digest: str
    split: str
    members: tuple[FamilyMapMember, ...]

    def __post_init__(self) -> None:
        if self.split not in SPLITS:
            raise Stage2FamilyMapError(f"familyMap.split must be one of {SPLITS!r}")
        if not is_digest(self.stage2_bundle_digest):
            raise Stage2FamilyMapError("familyMap.stage2BundleDigest must be a sha256 digest")
        if not self.members:
            raise Stage2FamilyMapError("familyMap.members must not be empty")
        if any(
            not isinstance(member, FamilyMapMember)
            or any(
                not isinstance(getattr(member, name), str) or not getattr(member, name)
                for name in ("target_id", "tetrad_id", "family_id", "source_kind")
            )
            for member in self.members
        ):
            raise Stage2FamilyMapError("familyMap members must contain non-empty identities")
        target_ids = [member.target_id for member in self.members]
        if len(target_ids) != len(set(target_ids)):
            raise Stage2FamilyMapError("familyMap must have one unique entry per target")

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": FAMILY_MAP_SCHEMA,
            "stage2BundleDigest": self.stage2_bundle_digest,
            "split": self.split,
            "members": [member.to_canonical() for member in sorted(self.members, key=lambda item: item.target_id)],
        }
        if include_digest:
            value["familyMapDigest"] = digest(value)
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))

    @property
    def target_ids(self) -> tuple[str, ...]:
        return tuple(sorted(member.target_id for member in self.members))

    @property
    def family_ids(self) -> tuple[str, ...]:
        return tuple(sorted({member.family_id for member in self.members}))

    @property
    def family_by_target(self) -> dict[str, str]:
        return {member.target_id: member.family_id for member in self.members}

    @property
    def has_independent_family_ids(self) -> bool:
        """Stage-2 `family` values are construct strata, not template identities."""
        return False


def _bundle(value: Stage2BundleManifest | Mapping[str, Any]) -> Stage2BundleManifest:
    if isinstance(value, Stage2BundleManifest):
        try:
            return stage2_bundle_from_canonical(value.to_canonical())
        except Stage2BundleError as exc:
            raise Stage2FamilyMapError(f"invalid Stage-2 bundle: {exc}") from exc
    if isinstance(value, Mapping):
        try:
            return stage2_bundle_from_canonical(dict(value))
        except Stage2BundleError as exc:
            raise Stage2FamilyMapError(f"invalid Stage-2 bundle: {exc}") from exc
    raise Stage2FamilyMapError("stage2_bundle must be a validated Stage2BundleManifest or canonical mapping")


def build_stage2_family_map(
    stage2_bundle: Stage2BundleManifest | Mapping[str, Any],
    *,
    split: str,
) -> Stage2FamilyMap:
    """Derive a canonical target-to-family map from frozen Stage-2 metadata."""
    bundle = _bundle(stage2_bundle)
    if split not in SPLITS:
        raise Stage2FamilyMapError(f"familyMap.split must be one of {SPLITS!r}")
    targets = tuple(target for target in bundle.targets if target.split == split)
    if not targets:
        raise Stage2FamilyMapError(f"Stage-2 bundle has no targets in split {split!r}")
    return Stage2FamilyMap(
        stage2_bundle_digest=bundle.digest,
        split=split,
        members=tuple(
            FamilyMapMember(
                target_id=target.target_id,
                tetrad_id=target.tetrad_id,
                family_id=target.family,
                source_kind=target.source_kind,
            )
            for target in targets
        ),
    )


def validate_stage2_family_map(
    family_map: Stage2FamilyMap | Mapping[str, Any],
    stage2_bundle: Stage2BundleManifest | Mapping[str, Any],
    *,
    split: str,
) -> Stage2FamilyMap:
    """Prove the map is exactly the family/tetrad assignment in the bundle."""
    bundle = _bundle(stage2_bundle)
    expected = build_stage2_family_map(bundle, split=split)
    if isinstance(family_map, Stage2FamilyMap):
        actual = family_map
    elif isinstance(family_map, Mapping):
        try:
            mapping = dict(family_map)
            required = {"schema", "stage2BundleDigest", "split", "members", "familyMapDigest"}
            if set(mapping) != required:
                raise Stage2FamilyMapError("familyMap fields do not match schema")
            declared = mapping["familyMapDigest"]
            body = {key: value for key, value in mapping.items() if key != "familyMapDigest"}
            if declared != digest(body):
                raise Stage2FamilyMapError("familyMapDigest does not bind canonical mapping")
            if mapping["schema"] != FAMILY_MAP_SCHEMA or mapping["split"] != split:
                raise Stage2FamilyMapError("family map schema or split disagrees with request")
            members_raw = mapping["members"]
            if not isinstance(members_raw, list):
                raise Stage2FamilyMapError("familyMap.members must be a list")
            members: list[FamilyMapMember] = []
            for row in members_raw:
                if not isinstance(row, Mapping) or set(row) != {"targetId", "tetradId", "familyId", "sourceKind"}:
                    raise Stage2FamilyMapError("familyMap member fields do not match schema")
                if any(not isinstance(row[key], str) or not row[key] for key in row):
                    raise Stage2FamilyMapError("familyMap member values must be non-empty strings")
                members.append(FamilyMapMember(row["targetId"], row["tetradId"], row["familyId"], row["sourceKind"]))
            actual = Stage2FamilyMap(mapping["stage2BundleDigest"], mapping["split"], tuple(members))
            if canonicalize(mapping) != actual.to_canonical():
                raise Stage2FamilyMapError("family map is not canonical")
        except (KeyError, TypeError) as exc:
            raise Stage2FamilyMapError("malformed family map") from exc
    else:
        raise Stage2FamilyMapError("family_map must be a Stage2FamilyMap or canonical mapping")

    if actual.to_canonical() != expected.to_canonical():
        raise Stage2FamilyMapError("family map does not exactly bind Stage-2 family/tetrad membership")
    # The bundle parser enforces one full four-source-kind tetrad with fixed family and split.
    # These checks make the grouping boundary explicit for estimator callers.
    by_tetrad: dict[str, list[FamilyMapMember]] = {}
    for member in actual.members:
        by_tetrad.setdefault(member.tetrad_id, []).append(member)
    for tetrad_id, members in by_tetrad.items():
        if len({member.family_id for member in members}) != 1:
            raise Stage2FamilyMapError(f"tetrad {tetrad_id!r} crosses family units")
    if actual.stage2_bundle_digest != bundle.digest:
        raise Stage2FamilyMapError("family map is stale for supplied Stage-2 bundle")
    return actual


__all__ = [
    "FAMILY_MAP_SCHEMA",
    "Stage2FamilyMapError",
    "FamilyMapMember",
    "Stage2FamilyMap",
    "build_stage2_family_map",
    "validate_stage2_family_map",
]
