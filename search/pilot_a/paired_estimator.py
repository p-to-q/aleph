"""Fail-closed paired block estimator for archive-bound Pilot-A artifacts.

The point estimate is the median paired difference. Uncertainty uses the
registered exact sign interval for the population median, with a fixed 95%
confidence level. No result is emitted unless archive coverage is validated,
all declared pairs are observed, and the caller attests to independent blocks.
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

ESTIMATOR_SCHEMA = "aleph-pilot-a-paired-estimator/0.1.0"
SUPPORTED_UNCERTAINTY_METHOD = "paired-sign-interval-v1"
CONFIDENCE_LEVEL = 0.95
ASSUMPTION = (
    "each declared target_block or tetrad is one independent family/seed unit; "
    "paired differences are IID across units; repeated targets from one template family "
    "must not be represented as separate units"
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
) -> PairedEstimatorArtifact:
    """Compute an estimate from inputs already validated by the public entry point.

    `coverage_spec` must be the declaration validated into `coverage`. It
    may include additional methods, but must cover both compared methods and
    exactly one declared row per pair for each target/seed combination.
    `independent_units_attested` is an explicit caller assertion that each
    target_block or tetrad represents one independent family/seed unit, with
    no repeated target rows from a template family counted separately. The
    current schema has no family identifier or cluster aggregation, so callers
    must resolve family membership upstream. False produces an inconclusive
    receipt rather than an estimate.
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

    all_pairs = artifact.pairs
    included = tuple(pair for pair in all_pairs if pair.included)
    numerator = len(included)
    denominator = len(all_pairs)
    paired_coverage = numerator / denominator
    assumptions = (ASSUMPTION,)
    reason: str | None = None
    state = "estimated"
    effect: float | None = None
    interval: tuple[float, float] | None = None
    equivalence = "not_assessed"

    if not independent_units_attested:
        state, reason = "inconclusive", "independence_assumption_not_attested"
    elif numerator != denominator:
        state, reason = "inconclusive", "failure_inclusive_paired_coverage_below_100_percent"
    else:
        sign = 1.0 if artifact.effect_sign == "a_minus_b" else -1.0
        differences = tuple(sign * (pair.outcome_a - pair.outcome_b) for pair in included)  # type: ignore[operator]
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
        independent_unit=artifact.independent_unit,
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
    independent_units_attested: bool = False,
) -> PairedEstimatorArtifact:
    """Validate the full archive/provenance/coverage boundary, then estimate.

    This is the public estimator entry point. It validates every analysis row
    against the supplied archive and observation sidecar, validates complete
    archive coverage against the manifest and exact coverage specification,
    and confirms the compared pair grid covers every declared target/seed.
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

    return _estimate_paired_blocks_validated(
        bound_artifact,
        coverage,
        coverage_spec,
        independent_units_attested=independent_units_attested,
    )


__all__ = [
    "ESTIMATOR_SCHEMA",
    "SUPPORTED_UNCERTAINTY_METHOD",
    "PairedEstimatorError",
    "PairedEstimatorArtifact",
    "estimate_paired_blocks",
]
