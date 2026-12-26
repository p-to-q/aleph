"""Versioned, failure-inclusive binary endpoint for the protected cohort.

The existing :mod:`paired_estimator` is deliberately complete-case.  This
module is a separate opt-in rule for the protected protocol's binary endpoint.
It keeps terminal statuses and evaluator receipt identities alongside binary
scores. Missing rows or receipts never become observed zeros. Until a
verifiable independent-lineage attestation protocol exists, it emits no
lineage effects or interval.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .archive_coverage import (
    ArchiveCoverageError,
    ArchiveCoverageSpec,
    validate_archive_coverage,
)
from .calibration_observations import (
    CalibrationObservationError,
    ParsedCalibrationObservations,
    calibration_observations_from_canonical,
)
from .manifest import PilotManifest
from .paired import MethodRunRecord, PairedArchive, RUN_STATUSES


BINARY_ENDPOINT_SCHEMA = "aleph-pilot-a-binary-endpoint-estimator/0.2.0"
BINARY_FAMILY_MAP_SCHEMA = "aleph-pilot-a-binary-endpoint-family-map/0.1.0"
BINARY_LINEAGE_ATTESTATION_SCHEMA = "aleph-pilot-a-independent-lineage-attestation/0.1.0"
BINARY_UNCERTAINTY_METHOD = "paired-sign-interval-v1"


class BinaryEndpointError(ValueError):
    """Raised when binary endpoint evidence is absent, malformed, or unbound."""


def validate_binary_lineage_attestation(value: Mapping[str, Any], *, family_map_digest: str,
                                        coverage_digest: str) -> None:
    """Check envelope structure and bindings without attesting independence.

    The repository has no issuer registry, signature verifier, or frozen lineage
    receipt protocol. A self-digested envelope can therefore be checked for
    structure and binding, but cannot authorize population-level estimation.
    """
    required = {"schema", "familyMapDigest", "coverageDigest", "issuerId",
                "issuerIndependenceReceiptDigest", "lineageEvidenceDigest",
                "syntheticOnly", "attestationDigest"}
    if not isinstance(value, Mapping) or set(value) != required:
        raise BinaryEndpointError("lineage attestation fields do not match versioned schema")
    if value["schema"] != BINARY_LINEAGE_ATTESTATION_SCHEMA:
        raise BinaryEndpointError("unsupported lineage attestation schema")
    for key in ("familyMapDigest", "coverageDigest", "issuerIndependenceReceiptDigest",
                "lineageEvidenceDigest", "attestationDigest"):
        _digest(value[key], f"lineageAttestation.{key}")
    if value["familyMapDigest"] != family_map_digest or value["coverageDigest"] != coverage_digest:
        raise BinaryEndpointError("lineage attestation does not bind family map and target coverage")
    _string(value["issuerId"], "lineageAttestation.issuerId")
    if not isinstance(value["syntheticOnly"], bool):
        raise BinaryEndpointError("lineageAttestation.syntheticOnly must be boolean")
    body = {key: item for key, item in value.items() if key != "attestationDigest"}
    if digest(body) != value["attestationDigest"]:
        raise BinaryEndpointError("lineage attestation digest does not bind declaration")


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise BinaryEndpointError(f"{where} must be a non-empty string")
    return value


def _digest(value: Any, where: str) -> str:
    if not isinstance(value, str) or not is_digest(value):
        raise BinaryEndpointError(f"{where} must be a sha256 digest")
    return value


@dataclass(frozen=True)
class BinaryEndpointFamilyMember:
    """One frozen target-to-independent-lineage assignment."""

    target_id: str
    lineage_id: str

    def __post_init__(self) -> None:
        _string(self.target_id, "familyMap.targetId")
        _string(self.lineage_id, "familyMap.lineageId")

    def to_canonical(self) -> dict[str, str]:
        return {"targetId": self.target_id, "lineageId": self.lineage_id}


@dataclass(frozen=True)
class BinaryEndpointFamilyMap:
    """Explicit lineage map used by the versioned binary endpoint."""

    members: tuple[BinaryEndpointFamilyMember, ...]

    def __post_init__(self) -> None:
        if not self.members:
            raise BinaryEndpointError("familyMap.members must not be empty")
        if any(not isinstance(member, BinaryEndpointFamilyMember) for member in self.members):
            raise BinaryEndpointError("familyMap.members must contain BinaryEndpointFamilyMember values")
        target_ids = [member.target_id for member in self.members]
        if len(target_ids) != len(set(target_ids)):
            raise BinaryEndpointError("familyMap contains duplicate target identity")

    @classmethod
    def from_mapping(cls, value: Mapping[str, str]) -> "BinaryEndpointFamilyMap":
        if not isinstance(value, Mapping):
            raise BinaryEndpointError("familyMap must be a BinaryEndpointFamilyMap or mapping")
        return cls(tuple(BinaryEndpointFamilyMember(target, lineage) for target, lineage in value.items()))

    @property
    def family_by_target(self) -> dict[str, str]:
        return {member.target_id: member.lineage_id for member in self.members}

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": BINARY_FAMILY_MAP_SCHEMA,
            "members": [member.to_canonical() for member in sorted(self.members, key=lambda item: item.target_id)],
        }
        if include_digest:
            value["familyMapDigest"] = self.digest
        return canonicalize(value)

    @property
    def digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def binary_family_map_digest(family_by_target: Mapping[str, str]) -> str:
    """Return the digest for a canonical target-to-lineage mapping."""

    return BinaryEndpointFamilyMap.from_mapping(family_by_target).digest


@dataclass(frozen=True)
class BinaryEndpointPair:
    """One target/seed pair with preserved statuses, receipt identities, and scores."""

    target_id: str
    seed: str
    lineage_id: str
    record_id_a: str
    record_id_b: str
    evaluator_receipt_digest_a: str
    evaluator_receipt_digest_b: str
    status_a: str
    status_b: str
    score_a: int
    score_b: int

    def __post_init__(self) -> None:
        for name in ("target_id", "seed", "lineage_id", "status_a", "status_b"):
            _string(getattr(self, name), f"pair.{name}")
        for name in ("record_id_a", "record_id_b", "evaluator_receipt_digest_a", "evaluator_receipt_digest_b"):
            _digest(getattr(self, name), f"pair.{name}")
        for name in ("score_a", "score_b"):
            value = getattr(self, name)
            if value not in (0, 1):
                raise BinaryEndpointError(f"pair.{name} must be binary")

    @property
    def difference(self) -> int:
        return self.score_a - self.score_b

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "targetId": self.target_id,
            "seed": self.seed,
            "lineageId": self.lineage_id,
            "recordIdA": self.record_id_a,
            "recordIdB": self.record_id_b,
            "evaluatorReceiptDigestA": self.evaluator_receipt_digest_a,
            "evaluatorReceiptDigestB": self.evaluator_receipt_digest_b,
            "statusA": self.status_a,
            "statusB": self.status_b,
            "scoreA": self.score_a,
            "scoreB": self.score_b,
            "difference": self.difference,
        })


@dataclass(frozen=True)
class BinaryEndpointEstimate:
    """Digest-bound result of the opt-in binary endpoint estimator."""

    analysis_id: str
    manifest_digest: str
    archive_digest: str
    observation_artifact_digest: str
    coverage_digest: str
    family_map_digest: str
    method_a: str
    method_b: str
    pairs: tuple[BinaryEndpointPair, ...]
    lineage_effects: tuple[tuple[str, float], ...]
    paired_effect: float | None
    interval: tuple[float, float] | None
    positive_lineages: int
    negative_lineages: int
    zero_lineages: int
    state: str
    reason: str | None

    def __post_init__(self) -> None:
        _string(self.analysis_id, "analysisId")
        for name in ("manifest_digest", "archive_digest", "observation_artifact_digest", "coverage_digest", "family_map_digest"):
            _digest(getattr(self, name), name)
        _string(self.method_a, "methodA")
        _string(self.method_b, "methodB")
        if self.method_a == self.method_b:
            raise BinaryEndpointError("methodA and methodB must differ")
        if self.state not in ("estimated", "inconclusive"):
            raise BinaryEndpointError("state must be estimated or inconclusive")

    @property
    def estimator_digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": BINARY_ENDPOINT_SCHEMA,
            "analysisId": self.analysis_id,
            "manifestDigest": self.manifest_digest,
            "archiveDigest": self.archive_digest,
            "observationArtifactDigest": self.observation_artifact_digest,
            "coverageDigest": self.coverage_digest,
            "familyMapDigest": self.family_map_digest,
            "methodA": self.method_a,
            "methodB": self.method_b,
            "uncertaintyMethod": BINARY_UNCERTAINTY_METHOD,
            "pairs": [pair.to_canonical() for pair in self.pairs],
            "targetBlockCount": len(self.pairs),
            "lineageCount": len(self.lineage_effects),
            "pairedCoverageNumerator": len(self.pairs),
            "pairedCoverageDenominator": len(self.pairs),
            "pairedCoverage": 1.0,
            "lineageEffects": [
                {"lineageId": lineage, "difference": difference}
                for lineage, difference in self.lineage_effects
            ],
            "pairedEffect": self.paired_effect,
            "interval": list(self.interval) if self.interval is not None else None,
            "positiveLineages": self.positive_lineages,
            "negativeLineages": self.negative_lineages,
            "zeroLineages": self.zero_lineages,
            "state": self.state,
            "reason": self.reason,
        }
        if include_digest:
            value["estimatorDigest"] = self.estimator_digest
        return canonicalize(value)


def _coerce_family_map(value: BinaryEndpointFamilyMap | Mapping[str, str]) -> BinaryEndpointFamilyMap:
    if isinstance(value, BinaryEndpointFamilyMap):
        return value
    return BinaryEndpointFamilyMap.from_mapping(value)


def _coerce_observations(
    value: ParsedCalibrationObservations | Mapping[str, Any],
    *,
    archive: PairedArchive,
) -> ParsedCalibrationObservations:
    if isinstance(value, ParsedCalibrationObservations):
        raise BinaryEndpointError("canonical observation sidecar required; parsed objects are not trusted")
    if isinstance(value, Mapping):
        try:
            return calibration_observations_from_canonical(value, archive=archive)
        except CalibrationObservationError as exc:
            raise BinaryEndpointError(f"observation validation failed: {exc}") from exc
    raise BinaryEndpointError("observations must be ParsedCalibrationObservations or canonical mapping")


def _validated_score(record: MethodRunRecord, observation: Any) -> int:
    if record.status not in RUN_STATUSES:
        raise BinaryEndpointError(f"invalid terminal status {record.status!r}")
    if observation is None:
        raise BinaryEndpointError(f"missing evaluator receipt for record {record.record_id}")
    if observation.status != record.status:
        raise BinaryEndpointError(f"evaluator receipt status disagrees with record {record.record_id}")
    _digest(observation.evaluator_receipt_digest, "evaluator receipt digest")
    if observation.source_receipt_digest != record.receipt_digest:
        raise BinaryEndpointError(f"source receipt digest disagrees with record {record.record_id}")
    if record.status == "completed":
        row = observation.calibration_row
        if row is None or not isinstance(row.reliable, bool):
            raise BinaryEndpointError(f"completed record {record.record_id} lacks a binary evaluator result")
        if record.receipt_digest is None or observation.source_receipt_digest != record.receipt_digest:
            raise BinaryEndpointError(f"completed record {record.record_id} lacks a bound source receipt")
        if observation.source_output_digest is None:
            raise BinaryEndpointError(f"completed record {record.record_id} lacks a bound source output")
        return int(row.reliable)
    if observation.source_output_digest is not None:
        raise BinaryEndpointError(f"non-completed record {record.record_id} has a source output")
    # Every known non-completed status is retained as a status and scores zero.
    # This branch is reached only after archive and observation validation, so a
    # missing row or malformed receipt cannot be mistaken for a failure-as-zero.
    return 0


def estimate_binary_endpoint(
    archive: PairedArchive,
    manifest: PilotManifest,
    observations: ParsedCalibrationObservations | Mapping[str, Any],
    coverage_spec: ArchiveCoverageSpec,
    *,
    method_a: str,
    method_b: str,
    family_map: BinaryEndpointFamilyMap | Mapping[str, str],
    family_map_digest: str | None = None,
    lineage_attestation: Mapping[str, Any] | None = None,
    analysis_id: str = "pilot-a-binary-endpoint-v1",
) -> BinaryEndpointEstimate:
    """Estimate paired confirmed success with explicit terminal failures as zero.

    The declared coverage grid and lineage map are mandatory.  The function
    derives one pair per method/target/seed cell and refuses missing rows,
    stale digests, malformed statuses, duplicate identities, and unmatched
    lineage assignments.
    """

    if not isinstance(archive, PairedArchive):
        raise BinaryEndpointError("archive must be a PairedArchive")
    if not isinstance(manifest, PilotManifest):
        raise BinaryEndpointError("manifest must be a PilotManifest")
    if not isinstance(coverage_spec, ArchiveCoverageSpec):
        raise BinaryEndpointError("coverage_spec must be an ArchiveCoverageSpec")
    # Validate statuses before the generic coverage counter indexes them, so a
    # forged/legacy object cannot turn an invalid status into a zero or a
    # low-level KeyError.
    for record in archive.records:
        if record.status not in RUN_STATUSES:
            raise BinaryEndpointError(f"invalid terminal status {record.status!r}")
    try:
        archive.validate_manifest(manifest)
        coverage = validate_archive_coverage(archive, manifest, coverage_spec)
    except (ArchiveCoverageError, ValueError) as exc:
        raise BinaryEndpointError(f"archive coverage validation failed: {exc}") from exc

    if method_a == method_b:
        raise BinaryEndpointError("methodA and methodB must differ")
    if method_a not in coverage_spec.method_ids or method_b not in coverage_spec.method_ids:
        raise BinaryEndpointError("coverage specification must include both compared methods")
    map_value = _coerce_family_map(family_map)
    expected_targets = set(coverage_spec.target_ids)
    actual_targets = set(map_value.family_by_target)
    if actual_targets != expected_targets:
        missing = sorted(expected_targets - actual_targets)
        extra = sorted(actual_targets - expected_targets)
        raise BinaryEndpointError(f"family map does not match coverage targets; missing={missing!r}, extra={extra!r}")
    if family_map_digest is not None and family_map_digest != map_value.digest:
        raise BinaryEndpointError("family map digest does not bind supplied family map")

    parsed = _coerce_observations(observations, archive=archive)
    if parsed.archive_digest != archive.digest:
        raise BinaryEndpointError("observations archive digest does not bind archive")
    archive_by_id: dict[str, MethodRunRecord] = {}
    key_by_record: dict[tuple[str, str, str], str] = {}
    for record in archive.records:
        if record.status not in RUN_STATUSES:
            raise BinaryEndpointError(f"invalid terminal status {record.status!r}")
        if record.record_id in archive_by_id:
            raise BinaryEndpointError("archive contains duplicate record identity")
        key = (record.method_id, record.target_id, record.seed)
        if key in key_by_record:
            raise BinaryEndpointError("archive contains duplicate method/target/seed identity")
        archive_by_id[record.record_id] = record
        key_by_record[key] = record.record_id

    observations_by_id = {observation.record_id: observation for observation in parsed.observations}
    if len(observations_by_id) != len(parsed.observations):
        raise BinaryEndpointError("observations contain duplicate record identity")
    if set(observations_by_id) != set(archive_by_id):
        raise BinaryEndpointError("observations must contain exactly one receipt for every archive record")
    evaluator_ids = [observation.evaluator_receipt_digest for observation in parsed.observations]
    if len(evaluator_ids) != len(set(evaluator_ids)):
        raise BinaryEndpointError("observations contain duplicate evaluator receipt identity")

    # The current Stage-2 protocol freezes construct/tetrad membership only.
    # No independently issued, verifiable lineage attestation format exists.
    # Validate any supplied envelope for provenance/binding, then remain
    # inconclusive because its self-digest cannot prove issuer independence.
    if lineage_attestation is not None:
        validate_binary_lineage_attestation(
            lineage_attestation, family_map_digest=map_value.digest,
            coverage_digest=coverage.coverage_digest,
        )

    pairs: list[BinaryEndpointPair] = []
    for target_id, seed in sorted(product(coverage_spec.target_ids, coverage_spec.seeds)):
        record_a = archive_by_id.get(key_by_record.get((method_a, target_id, seed), ""))
        record_b = archive_by_id.get(key_by_record.get((method_b, target_id, seed), ""))
        if record_a is None or record_b is None:
            raise BinaryEndpointError("missing expected method/target/seed row")
        observation_a = observations_by_id.get(record_a.record_id)
        observation_b = observations_by_id.get(record_b.record_id)
        score_a = _validated_score(record_a, observation_a)
        score_b = _validated_score(record_b, observation_b)
        pairs.append(BinaryEndpointPair(
            target_id=target_id,
            seed=seed,
            lineage_id=map_value.family_by_target[target_id],
            record_id_a=record_a.record_id,
            record_id_b=record_b.record_id,
            evaluator_receipt_digest_a=observation_a.evaluator_receipt_digest,
            evaluator_receipt_digest_b=observation_b.evaluator_receipt_digest,
            status_a=record_a.status,
            status_b=record_b.status,
            score_a=score_a,
            score_b=score_b,
        ))

    lineage_effects: tuple[tuple[str, float], ...] = ()
    paired_effect = None
    interval = None
    state = "inconclusive"
    reason = "validated_independent_lineage_attestation_unavailable"
    status_pairs = tuple(pairs)
    return BinaryEndpointEstimate(
        analysis_id=analysis_id,
        manifest_digest=manifest.digest,
        archive_digest=archive.digest,
        observation_artifact_digest=parsed.artifact_digest,
        coverage_digest=coverage.coverage_digest,
        family_map_digest=map_value.digest,
        method_a=method_a,
        method_b=method_b,
        pairs=status_pairs,
        lineage_effects=lineage_effects,
        paired_effect=paired_effect,
        interval=interval,
        positive_lineages=0,
        negative_lineages=0,
        zero_lineages=0,
        state=state,
        reason=reason,
    )


__all__ = [
    "BINARY_ENDPOINT_SCHEMA",
    "BINARY_FAMILY_MAP_SCHEMA",
    "BINARY_LINEAGE_ATTESTATION_SCHEMA",
    "BINARY_UNCERTAINTY_METHOD",
    "BinaryEndpointError",
    "BinaryEndpointFamilyMember",
    "BinaryEndpointFamilyMap",
    "binary_family_map_digest",
    "BinaryEndpointPair",
    "BinaryEndpointEstimate",
    "estimate_binary_endpoint",
    "validate_binary_lineage_attestation",
]
