"""Fail-closed paired block estimator for archive-bound Pilot-A artifacts.

Target/seed paired differences are first summarized within each Stage-2 family.
The point estimate is the median family aggregate. Uncertainty uses the
registered exact sign interval for the population median, with a fixed 95%
confidence level. No estimate is emitted unless archive coverage, the canonical
family map, the exact target/seed grid, and the caller's independence
attestation all pass.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import math
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest

from .archive_coverage import (
    ArchiveCoverageError,
    ArchiveCoverageResult,
    ArchiveCoverageSpec,
    validate_archive_coverage,
)
from .block_analysis import BlockAnalysisArtifact
from .block_analysis_bindings import (
    BlockAnalysisBindingError,
    validate_archive_aware_block_analysis,
)
from .calibration_observations import ParsedCalibrationObservations
from .manifest import PilotManifest
from .paired import PairedArchive
from .stage2_bundle import Stage2BundleManifest
from .stage2_family_map import (
    Stage2FamilyMap,
    Stage2FamilyMapError,
    validate_stage2_family_map,
)

ESTIMATOR_SCHEMA = "aleph-pilot-a-paired-estimator/0.1.0"
SUPPORTED_UNCERTAINTY_METHOD = "paired-sign-interval-v1"
CONFIDENCE_LEVEL = 0.95
ASSUMPTION = (
    "paired target/seed differences are aggregated by the Stage-2 generator family; "
    "family-level aggregates are the independent units and are assumed IID; "
    "tetrads and repeated targets within one family are not independent units"
)


class PairedEstimatorError(ValueError):
    """Raised when estimator inputs are malformed or not archive-bound."""


def _median(values: tuple[float, ...]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def _binomial_lower_tail(n: int, cutoff: int) -> float:
    if cutoff < 0:
        return 0.0
    return math.fsum(math.comb(n, i) for i in range(cutoff + 1)) / (2**n)


def _median_interval(values: tuple[float, ...]) -> tuple[float, float] | None:
    """Return the central exact sign interval when it reaches 95% coverage."""
    n = len(values)
    rank = 1
    while rank <= (n + 1) // 2 and _binomial_lower_tail(n, rank - 1) > (1.0 - CONFIDENCE_LEVEL) / 2.0:
        rank += 1
    if rank > (n + 1) // 2:
        return None
    ordered = sorted(values)
    return ordered[rank - 1], ordered[n - rank]


@dataclass(frozen=True)
class PairedEstimatorArtifact:
    analysis_id: str
    analysis_digest: str
    manifest_digest: str
    archive_digest: str
    independent_unit: str
    family_map_digest: str | None
    independent_unit_count: int
    metric_id: str
    method_a: str
    method_b: str
    effect_sign: str
    target_block_count: int
    paired_coverage_numerator: int
    paired_coverage_denominator: int
    paired_coverage: float
    paired_effect: float | None
    uncertainty_method: str
    uncertainty_digest: str
    confidence_level: float
    interval: tuple[float, float] | None
    practical_equivalence_margin: float
    practical_equivalence: str
    state: str
    assumptions: tuple[str, ...]
    assumptions_attested: bool
    reason: str | None

    def to_canonical(self, *, include_digest: bool = True) -> dict[str, Any]:
        body: dict[str, Any] = {
            "schema": ESTIMATOR_SCHEMA,
            "analysisId": self.analysis_id,
            "analysisDigest": self.analysis_digest,
            "manifestDigest": self.manifest_digest,
            "archiveDigest": self.archive_digest,
            "independentUnit": self.independent_unit,
            "familyMapDigest": self.family_map_digest,
            "independentUnitCount": self.independent_unit_count,
            "metricId": self.metric_id,
            "methodA": self.method_a,
            "methodB": self.method_b,
            "effectSign": self.effect_sign,
            "targetBlockCount": self.target_block_count,
            "pairedCoverageNumerator": self.paired_coverage_numerator,
            "pairedCoverageDenominator": self.paired_coverage_denominator,
            "pairedCoverage": self.paired_coverage,
            "pairedEffect": self.paired_effect,
            "uncertaintyMethod": self.uncertainty_method,
            "uncertaintyDigest": self.uncertainty_digest,
            "confidenceLevel": self.confidence_level,
            "interval": list(self.interval) if self.interval is not None else None,
            "practicalEquivalenceMargin": self.practical_equivalence_margin,
            "practicalEquivalence": self.practical_equivalence,
            "state": self.state,
            "assumptions": list(self.assumptions),
            "assumptionsAttested": self.assumptions_attested,
            "reason": self.reason,
        }
        if include_digest:
            body["estimatorDigest"] = digest(body)
        return canonicalize(body)

    @property
    def estimator_digest(self) -> str:
        return digest(self.to_canonical(include_digest=False))


def _estimate_paired_blocks_validated(
    artifact: BlockAnalysisArtifact,
    coverage: ArchiveCoverageResult,
    coverage_spec: ArchiveCoverageSpec,
    *,
    independent_units_attested: bool = False,
    family_unit_by_block: Mapping[str, str] | None = None,
    family_map_digest: str | None = None,
) -> PairedEstimatorArtifact:
    """Compute an estimate from inputs already validated by the public entry point.

    `coverage_spec` must be the declaration validated into `coverage`. It
    may include additional methods, but must cover both compared methods and
    exactly one declared row per pair for each target/seed combination.
    When `family_unit_by_block` is provided, block differences are first
    aggregated by Stage-2 family and the median family aggregate is estimated.
    Family membership is bound by `family_map_digest`. Missing caller
    attestation or missing family mapping produces an inconclusive receipt.
    """
    if not isinstance(artifact, BlockAnalysisArtifact):
        raise PairedEstimatorError("artifact must be a BlockAnalysisArtifact")
    if not isinstance(coverage, ArchiveCoverageResult):
        raise PairedEstimatorError("coverage must be a validated ArchiveCoverageResult")
    if not isinstance(coverage_spec, ArchiveCoverageSpec):
        raise PairedEstimatorError("coverage_spec must be an ArchiveCoverageSpec")
    if coverage.coverage_digest != coverage_spec.digest:
        raise PairedEstimatorError("coverage result does not bind the supplied coverage specification")
    if coverage.expected_records != coverage_spec.expected_count:
        raise PairedEstimatorError("coverage result count disagrees with the supplied coverage specification")
    if coverage.split != coverage_spec.split:
        raise PairedEstimatorError("coverage result split disagrees with the supplied coverage specification")
    if not {artifact.method_a, artifact.method_b}.issubset(set(coverage_spec.method_ids)):
        raise PairedEstimatorError("coverage specification must include both compared methods")
    if len(coverage_spec.target_ids) * len(coverage_spec.seeds) != len(artifact.pairs):
        raise PairedEstimatorError("coverage target/seed grid must have exactly one pair per declared unit")
    if not coverage.complete:
        raise PairedEstimatorError("archive coverage must be complete before estimation")
    if coverage.manifest_digest != artifact.manifest_digest:
        raise PairedEstimatorError("coverage manifest digest does not bind block analysis")
    if coverage.archive_digest != artifact.archive_digest:
        raise PairedEstimatorError("coverage archive digest does not bind block analysis")
    if artifact.uncertainty_method != SUPPORTED_UNCERTAINTY_METHOD:
        raise PairedEstimatorError(f"unsupported uncertainty method {artifact.uncertainty_method!r}")
    if not isinstance(independent_units_attested, bool):
        raise PairedEstimatorError("independent_units_attested must be a boolean")
    if family_unit_by_block is not None:
        if set(family_unit_by_block) != {pair.block_id for pair in artifact.pairs}:
            raise PairedEstimatorError("family map must bind every analysis block exactly once")
        if not family_map_digest:
            raise PairedEstimatorError("family map digest is required for family-level inference")
        if artifact.family_map_digest != family_map_digest:
            raise PairedEstimatorError("analysis familyMapDigest does not bind supplied family map")

    all_pairs = artifact.pairs
    pair_groups: dict[str, list[PairedOutcome]] = {}
    if family_unit_by_block is None:
        pair_groups = {pair.block_id: [pair] for pair in all_pairs}
    else:
        for pair in all_pairs:
            pair_groups.setdefault(family_unit_by_block[pair.block_id], []).append(pair)
    complete_groups = {
        unit_id: pairs for unit_id, pairs in pair_groups.items()
        if all(pair.included for pair in pairs)
    }
    numerator = len(complete_groups)
    denominator = len(pair_groups)
    paired_coverage = numerator / denominator
    assumptions = (ASSUMPTION,)
    reason: str | None = None
    state = "estimated"
    effect: float | None = None
    interval: tuple[float, float] | None = None
    equivalence = "not_assessed"

    if family_unit_by_block is None:
        state, reason = "inconclusive", "independent_family_identity_unavailable"
    elif not independent_units_attested:
        state, reason = "inconclusive", "independence_assumption_not_attested"
    elif numerator != denominator:
        state, reason = "inconclusive", "failure_inclusive_paired_coverage_below_100_percent"
    else:
        sign = 1.0 if artifact.effect_sign == "a_minus_b" else -1.0
        differences = tuple(
            _median(tuple(sign * (pair.outcome_a - pair.outcome_b) for pair in pairs))  # type: ignore[operator]
            for pairs in complete_groups.values()
        )
        effect = _median(differences)
        interval = _median_interval(differences)
        if interval is None:
            state, reason = "inconclusive", "insufficient_blocks_for_95_percent_exact_sign_interval"
            equivalence = "inconclusive"
        elif interval[0] > -artifact.equivalence_margin and interval[1] < artifact.equivalence_margin:
            equivalence = "equivalent_within_margin"
        else:
            equivalence = "not_established"

    return PairedEstimatorArtifact(
        analysis_id=artifact.analysis_id,
        analysis_digest=artifact.analysis_digest,
        manifest_digest=artifact.manifest_digest,
        archive_digest=artifact.archive_digest,
        independent_unit=(
            "stage2_generator_family" if family_unit_by_block is not None else "stage2_generator_family_unresolved"
        ),
        family_map_digest=family_map_digest,
        independent_unit_count=denominator if family_unit_by_block is not None else 0,
        metric_id=artifact.metric_id,
        method_a=artifact.method_a,
        method_b=artifact.method_b,
        effect_sign=artifact.effect_sign,
        target_block_count=len(all_pairs),
        paired_coverage_numerator=numerator,
        paired_coverage_denominator=denominator,
        paired_coverage=paired_coverage,
        paired_effect=effect,
        uncertainty_method=artifact.uncertainty_method,
        uncertainty_digest=artifact.uncertainty_digest,
        confidence_level=CONFIDENCE_LEVEL,
        interval=interval,
        practical_equivalence_margin=artifact.equivalence_margin,
        practical_equivalence=equivalence,
        state=state,
        assumptions=assumptions,
        assumptions_attested=independent_units_attested,
        reason=reason,
    )


def estimate_paired_blocks(
    artifact: BlockAnalysisArtifact | Mapping[str, Any],
    archive: PairedArchive,
    manifest: PilotManifest,
    observations: ParsedCalibrationObservations | Mapping[str, Any],
    coverage_spec: ArchiveCoverageSpec,
    *,
    stage2_bundle: Stage2BundleManifest | Mapping[str, Any] | None = None,
    family_map: Stage2FamilyMap | Mapping[str, Any] | None = None,
    independent_units_attested: bool = False,
) -> PairedEstimatorArtifact:
    """Validate the full archive/provenance/coverage boundary, then estimate.

    This is the public estimator entry point. It validates every analysis row
    against the supplied archive and observation sidecar, validates complete
    archive coverage against the manifest and exact coverage specification,
    binds the Stage-2 family map digest into the analysis, and confirms the
    compared pair grid covers every declared target/seed before family-level
    aggregation.
    """
    if not isinstance(archive, PairedArchive):
        raise PairedEstimatorError("archive must be a PairedArchive")
    if not isinstance(manifest, PilotManifest):
        raise PairedEstimatorError("manifest must be a PilotManifest")
    if not isinstance(coverage_spec, ArchiveCoverageSpec):
        raise PairedEstimatorError("coverage_spec must be an ArchiveCoverageSpec")
    try:
        bound_artifact = validate_archive_aware_block_analysis(
            artifact,
            archive,
            observations,
        )
        coverage = validate_archive_coverage(archive, manifest, coverage_spec)
    except (BlockAnalysisBindingError, ArchiveCoverageError) as exc:
        raise PairedEstimatorError(f"archive-aware estimator validation failed: {exc}") from exc

    if bound_artifact.manifest_digest != manifest.digest:
        raise PairedEstimatorError("analysis manifest digest does not bind supplied manifest")
    if not {bound_artifact.method_a, bound_artifact.method_b}.issubset(set(coverage_spec.method_ids)):
        raise PairedEstimatorError("coverage specification must include both compared methods")

    archive_by_id = {record.record_id: record for record in archive.records}
    observed_pairs = set()
    for pair in bound_artifact.pairs:
        record_a = archive_by_id[pair.source_record_digest_a]
        record_b = archive_by_id[pair.source_record_digest_b]
        if record_a.method_id != bound_artifact.method_a or record_b.method_id != bound_artifact.method_b:
            raise PairedEstimatorError("paired archive rows do not match declared method order")
        observed_pairs.add((record_a.target_id, record_a.seed))
    expected_pairs = set(product(coverage_spec.target_ids, coverage_spec.seeds))
    if observed_pairs != expected_pairs:
        raise PairedEstimatorError(
            "paired analysis rows must cover exactly the declared target/seed grid"
        )

    if stage2_bundle is None or family_map is None:
        raise PairedEstimatorError("validated Stage-2 family map is required for estimation")
    try:
        bound_family_map = validate_stage2_family_map(
            family_map,
            stage2_bundle,
            split=coverage_spec.split,
        )
    except Stage2FamilyMapError as exc:
        raise PairedEstimatorError(f"Stage-2 family-map validation failed: {exc}") from exc
    bundle = stage2_bundle if isinstance(stage2_bundle, Stage2BundleManifest) else None
    if bundle is None:
        # The map validator already parsed canonical mappings, but preserve the
        # exact object/digest check without accepting unparsed bundle fields.
        from .stage2_bundle import stage2_bundle_from_canonical
        bundle = stage2_bundle_from_canonical(dict(stage2_bundle))  # type: ignore[arg-type]
    if manifest.target_set_digest != bundle.target_set_digest:
        raise PairedEstimatorError("Stage-2 target-set digest does not bind supplied Pilot-A manifest")
    manifest_targets = {target.target_id for target in manifest.targets if target.split == coverage_spec.split}
    if manifest_targets != set(bound_family_map.target_ids):
        raise PairedEstimatorError("Stage-2 family map targets do not match manifest split")
    if set(coverage_spec.target_ids) != set(bound_family_map.target_ids):
        raise PairedEstimatorError("coverage targetIds do not match Stage-2 family map")
    if bound_artifact.family_map_digest != bound_family_map.digest:
        raise PairedEstimatorError("analysis familyMapDigest does not bind supplied Stage-2 family map")

    if not bound_family_map.has_independent_family_ids:
        return _estimate_paired_blocks_validated(
            bound_artifact,
            coverage,
            coverage_spec,
            independent_units_attested=False,
            family_map_digest=bound_family_map.digest,
        )

    family_by_target = bound_family_map.family_by_target
    family_unit_by_block = {
        pair.block_id: family_by_target[archive_by_id[pair.source_record_digest_a].target_id]
        for pair in bound_artifact.pairs
    }

    return _estimate_paired_blocks_validated(
        bound_artifact,
        coverage,
        coverage_spec,
        independent_units_attested=independent_units_attested,
        family_unit_by_block=family_unit_by_block,
        family_map_digest=bound_family_map.digest,
    )


__all__ = [
    "ESTIMATOR_SCHEMA",
    "SUPPORTED_UNCERTAINTY_METHOD",
    "PairedEstimatorError",
    "PairedEstimatorArtifact",
    "estimate_paired_blocks",
]
