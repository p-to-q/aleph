"""Archive-aware provenance checks for block-level Pilot-A analyses.

``block_analysis`` intentionally validates only the self-contained analysis
schema.  This module adds the cross-artifact checks needed before an analysis
is allowed to consume an archive-bound calibration sidecar.  It performs no
new scoring and never changes denominator policy.  For the two registered
synthetic metrics, it also checks each completed numeric outcome against the
value in its bound evaluator receipt.  A mismatch anywhere in the manifest,
archive, source record, source receipt, evaluator receipt, metric value, or
target block fails closed.  New metrics require a receipt schema and binding
before they can be passed to the public estimator.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .block_analysis import (
    BlockAnalysisArtifact,
    BlockAnalysisError,
    PairedOutcome,
    block_analysis_from_canonical,
)
from .calibration_observations import (
    CalibrationObservationError,
    ParsedCalibrationObservations,
    SYNTHETIC_PROMPT_LENGTH_METRIC_ID,
    SYNTHETIC_RELIABILITY_METRIC_ID,
    calibration_observations_from_canonical,
)
from .paired import PairedArchive


class BlockAnalysisBindingError(ValueError):
    """Raised when a block analysis cannot be proven archive-aware."""


def _analysis(value: BlockAnalysisArtifact | Mapping[str, Any]) -> BlockAnalysisArtifact:
    if isinstance(value, BlockAnalysisArtifact):
        return value
    if isinstance(value, Mapping):
        try:
            return block_analysis_from_canonical(value)
        except BlockAnalysisError as exc:
            raise BlockAnalysisBindingError(str(exc)) from exc
    raise BlockAnalysisBindingError("analysis must be a BlockAnalysisArtifact or canonical mapping")


def _observations(
    value: ParsedCalibrationObservations | Mapping[str, Any],
    *,
    archive: PairedArchive,
) -> ParsedCalibrationObservations:
    if isinstance(value, ParsedCalibrationObservations):
        return value
    if isinstance(value, Mapping):
        try:
            return calibration_observations_from_canonical(value, archive=archive)
        except CalibrationObservationError as exc:
            # Keep the public binding error independent of the sidecar parser's
            # implementation-specific exception class while retaining context.
            raise BlockAnalysisBindingError(str(exc)) from exc
    raise BlockAnalysisBindingError(
        "observations must be ParsedCalibrationObservations or a canonical mapping"
    )


def _check_pair(
    pair: PairedOutcome,
    *,
    metric_id: str,
    archive_by_id: dict[str, Any],
    observation_by_id: dict[str, Any],
    used_record_ids: set[str],
    used_evaluator_receipt_digests: set[str],
) -> None:
    for suffix, method in (("a", pair.method_a), ("b", pair.method_b)):
        record_id = getattr(pair, f"source_record_digest_{suffix}")
        record = archive_by_id.get(record_id)
        if record is None:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} sourceRecordDigest{suffix.upper()} is not in archive"
            )
        if record_id in used_record_ids:
            raise BlockAnalysisBindingError(
                f"archive record {record_id} is reused across block-analysis pairs"
            )
        used_record_ids.add(record_id)

        if record.method_id != method:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} method{suffix.upper()} disagrees with archive record"
            )
        if record.status != getattr(pair, f"status_{suffix}"):
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} status{suffix.upper()} disagrees with archive record"
            )

        observation = observation_by_id.get(record_id)
        if observation is None:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} has no calibration observation for source record"
            )
        row = observation.calibration_row
        if row is None:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} source record has no analyzable calibration row"
            )
        if observation.status != record.status or row.status != record.status:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} observation status disagrees with archive record"
            )
        if row.method_id != record.method_id or row.target_id != record.target_id:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} observation identity disagrees with archive record"
            )
        if row.seed != record.seed:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} observation seed disagrees with archive record"
            )
        if row.target_block != pair.block_id:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} blockId disagrees with observation targetBlock"
            )

        if record.status == "completed":
            if metric_id == SYNTHETIC_RELIABILITY_METRIC_ID:
                if row.reliable is None:
                    raise BlockAnalysisBindingError(
                        f"pair {pair.block_id!r} completed reliability receipt has no value"
                    )
                expected_outcome = float(row.reliable)
            elif metric_id == SYNTHETIC_PROMPT_LENGTH_METRIC_ID:
                if row.length_tokens is None:
                    raise BlockAnalysisBindingError(
                        f"pair {pair.block_id!r} completed prompt-length receipt has no value"
                    )
                expected_outcome = float(row.length_tokens)
            else:
                raise BlockAnalysisBindingError(
                    f"metricId {metric_id!r} has no registered evaluator-receipt binding"
                )
            observed_outcome = getattr(pair, f"outcome_{suffix}")
            if observed_outcome != expected_outcome:
                raise BlockAnalysisBindingError(
                    f"pair {pair.block_id!r} outcome{suffix.upper()} disagrees with evaluator receipt metric"
                )

        if getattr(pair, f"source_receipt_digest_{suffix}") != observation.source_receipt_digest:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} sourceReceiptDigest{suffix.upper()} disagrees with observation"
            )
        if getattr(pair, f"source_receipt_digest_{suffix}") != record.receipt_digest:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} sourceReceiptDigest{suffix.upper()} disagrees with archive record"
            )
        if getattr(pair, f"source_output_digest_{suffix}") != observation.source_output_digest:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} sourceOutputDigest{suffix.upper()} disagrees with evaluator receipt"
            )
        if getattr(pair, f"evaluator_receipt_digest_{suffix}") != observation.evaluator_receipt_digest:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} evaluatorReceiptDigest{suffix.upper()} disagrees with observation"
            )
        evaluator_digest = observation.evaluator_receipt_digest
        if evaluator_digest in used_evaluator_receipt_digests:
            raise BlockAnalysisBindingError(
                f"evaluator receipt {evaluator_digest} is reused across block-analysis pairs"
            )
        used_evaluator_receipt_digests.add(evaluator_digest)
        if getattr(pair, f"evaluator_protocol_digest_{suffix}") != observation.evaluator_protocol_digest:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} evaluatorProtocolDigest{suffix.upper()} disagrees with evaluator receipt"
            )


def validate_archive_aware_block_analysis(
    analysis: BlockAnalysisArtifact | Mapping[str, Any],
    archive: PairedArchive,
    observations: ParsedCalibrationObservations | Mapping[str, Any],
) -> BlockAnalysisArtifact:
    """Validate an analysis against its exact archive and observation sidecar.

    The returned object is the parsed or supplied artifact after all checks
    pass.  This function does not infer scores, re-evaluate outcomes, or alter
    the artifact.  It rejects canonical tampering even when a caller has
    recomputed the analysis digest, because provenance is checked independently
    of the analysis's self-digest.
    """
    if not isinstance(archive, PairedArchive):
        raise BlockAnalysisBindingError("archive must be a PairedArchive")
    artifact = _analysis(analysis)
    if artifact.metric_id not in {
        SYNTHETIC_RELIABILITY_METRIC_ID,
        SYNTHETIC_PROMPT_LENGTH_METRIC_ID,
    }:
        raise BlockAnalysisBindingError(
            f"metricId {artifact.metric_id!r} has no registered evaluator-receipt binding"
        )
    if artifact.manifest_digest != archive.manifest_digest:
        raise BlockAnalysisBindingError("analysis.manifestDigest disagrees with paired archive")
    if artifact.archive_digest != archive.digest:
        raise BlockAnalysisBindingError("analysis.archiveDigest disagrees with paired archive")

    parsed = _observations(observations, archive=archive)
    if parsed.archive_digest != archive.digest:
        raise BlockAnalysisBindingError("observations.archiveDigest disagrees with paired archive")
    archive_by_id = {record.record_id: record for record in archive.records}
    if len(archive_by_id) != len(archive.records):
        raise BlockAnalysisBindingError("paired archive contains duplicate recordId")
    observation_by_id = {observation.record_id: observation for observation in parsed.observations}
    if len(observation_by_id) != len(parsed.observations):
        raise BlockAnalysisBindingError("observations contain duplicate recordId")
    if set(observation_by_id) != set(archive_by_id):
        raise BlockAnalysisBindingError(
            "observations must contain exactly one entry for every archive record"
        )

    used_record_ids: set[str] = set()
    used_evaluator_receipt_digests: set[str] = set()
    pair_keys: set[tuple[str, str]] = set()
    for pair in artifact.pairs:
        before_records = set(used_record_ids)
        _check_pair(
            pair,
            metric_id=artifact.metric_id,
            archive_by_id=archive_by_id,
            observation_by_id=observation_by_id,
            used_record_ids=used_record_ids,
            used_evaluator_receipt_digests=used_evaluator_receipt_digests,
        )
        side_records = [archive_by_id[pair.source_record_digest_a], archive_by_id[pair.source_record_digest_b]]
        if side_records[0].target_id != side_records[1].target_id:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} methods are not paired on the same target"
            )
        if side_records[0].seed != side_records[1].seed:
            raise BlockAnalysisBindingError(
                f"pair {pair.block_id!r} methods are not paired on the same seed"
            )
        pair_key = (side_records[0].target_id, side_records[0].seed)
        if pair_key in pair_keys:
            raise BlockAnalysisBindingError("target and seed are reused across block-analysis pairs")
        pair_keys.add(pair_key)
        if len(used_record_ids) != len(before_records) + 2:
            raise BlockAnalysisBindingError("each pair must bind two distinct archive records")

    return artifact


__all__ = ["BlockAnalysisBindingError", "validate_archive_aware_block_analysis"]
