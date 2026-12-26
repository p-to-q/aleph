"""Append-only, archive-bound sidecars for synthetic calibration observations.

The paired archive remains digest-only.  This sidecar binds each calibration
observation to its archived record, source-receipt and source-output digests,
then binds the evaluator protocol, status, and metrics in a separate
digest-addressed receipt. Parsing checks those links and returns rows for the
exact/semantic smoke analysis.
Receipt digests make the asserted values tamper-evident within this artifact,
but do not independently prove that the evaluator or source payload was valid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .calibration_analysis import CalibrationRow, METHODS, PHASES, STATUSES, TARGET_CLASSES
from .paired import MethodRunRecord, PairedArchive
from .synthetic_calibration import build_synthetic_calibration_bundle


OBSERVATION_ARTIFACT_SCHEMA = "aleph-pilot-a-calibration-observations/0.2.0"
OBSERVATION_LINK_SCHEMA = "aleph-pilot-a-calibration-observation-link/0.2.0"
EVALUATOR_RECEIPT_SCHEMA = "aleph-pilot-a-calibration-evaluator-receipt/0.2.0"
OBSERVATION_PURPOSE = "synthetic calibration smoke only"
SYNTHETIC_CLASSES = ("exact", "semantic", "behavior")
SYNTHETIC_RELIABILITY_METRIC_ID = "synthetic-calibration/reliability-v1"
SYNTHETIC_PROMPT_LENGTH_METRIC_ID = "synthetic-calibration/prompt-length-tokens-v1"
_SYNTHETIC_BUNDLE = build_synthetic_calibration_bundle()
SYNTHETIC_CALIBRATION_DIGEST = _SYNTHETIC_BUNDLE.digest
SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST = digest({
    "protocol": "synthetic-calibration-evaluator",
    "version": "0.2.0",
})
SYNTHETIC_TARGET_CLASSES = {
    target.target_id: target.calibration_class
    for target in _SYNTHETIC_BUNDLE.targets
}


class CalibrationObservationError(ValueError):
    """Raised when an observation sidecar is not bound to its archive safely."""


def _mapping(value: Any, where: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        raise CalibrationObservationError(f"{where} must be a string-keyed mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise CalibrationObservationError(f"{where} has unknown field(s): {', '.join(unknown)}")
    if missing:
        raise CalibrationObservationError(f"{where} is missing field(s): {', '.join(missing)}")


def _optional_digest(value: Any, where: str) -> str | None:
    if value is not None and (not isinstance(value, str) or not is_digest(value)):
        raise CalibrationObservationError(f"{where} must be null or a sha256:<64 hex> digest")
    return value


@dataclass(frozen=True)
class CalibrationEvaluatorReceipt:
    """One evaluator assertion linked to one archived record and source receipt."""

    record_id: str
    source_receipt_digest: str | None
    source_output_digest: str | None
    evaluator_protocol_digest: str
    status: str
    reliable: bool | None
    prompt_length_tokens: int | None
    phase: str
    target_class: str
    length_stratum: str
    target_block: str | None = None

    def __post_init__(self) -> None:
        if not is_digest(self.record_id):
            raise CalibrationObservationError("evaluatorReceipt.recordId must be a sha256 digest")
        if self.source_receipt_digest is not None and not is_digest(self.source_receipt_digest):
            raise CalibrationObservationError(
                "evaluatorReceipt.sourceReceiptDigest must be null or a sha256 digest"
            )
        if self.source_output_digest is not None and not is_digest(self.source_output_digest):
            raise CalibrationObservationError(
                "evaluatorReceipt.sourceOutputDigest must be null or a sha256 digest"
            )
        if not is_digest(self.evaluator_protocol_digest):
            raise CalibrationObservationError(
                "evaluatorReceipt.evaluatorProtocolDigest must be a sha256 digest"
            )
        if self.evaluator_protocol_digest != SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST:
            raise CalibrationObservationError(
                "evaluatorReceipt.evaluatorProtocolDigest disagrees with synthetic protocol"
            )
        if self.status not in STATUSES:
            raise CalibrationObservationError(f"evaluatorReceipt.status must be one of {STATUSES!r}")
        if self.status == "completed":
            if self.source_receipt_digest is None:
                raise CalibrationObservationError("completed evaluator receipts require sourceReceiptDigest")
            if self.source_output_digest is None:
                raise CalibrationObservationError("completed evaluator receipts require sourceOutputDigest")
            if not isinstance(self.reliable, bool):
                raise CalibrationObservationError("completed evaluator receipts require boolean reliability")
            if (
                isinstance(self.prompt_length_tokens, bool)
                or not isinstance(self.prompt_length_tokens, int)
                or self.prompt_length_tokens < 0
            ):
                raise CalibrationObservationError(
                    "completed evaluator receipts require non-negative promptLengthTokens"
                )
        elif (
            self.reliable is not None
            or self.prompt_length_tokens is not None
            or self.source_output_digest is not None
        ):
            raise CalibrationObservationError(
                "incomplete evaluator receipts must have null metrics and sourceOutputDigest"
            )
        if self.phase not in PHASES:
            raise CalibrationObservationError(f"evaluatorReceipt.phase must be one of {PHASES!r}")
        if self.target_class not in SYNTHETIC_CLASSES:
            raise CalibrationObservationError(f"evaluatorReceipt.targetClass must be one of {SYNTHETIC_CLASSES!r}")
        if not isinstance(self.length_stratum, str) or not self.length_stratum:
            raise CalibrationObservationError("evaluatorReceipt.lengthStratum must be a non-empty string")
        if self.target_block is not None and (
            not isinstance(self.target_block, str) or not self.target_block
        ):
            raise CalibrationObservationError("evaluatorReceipt.targetBlock must be null or a non-empty string")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": EVALUATOR_RECEIPT_SCHEMA,
            "recordId": self.record_id,
            "sourceReceiptDigest": self.source_receipt_digest,
            "sourceOutputDigest": self.source_output_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
            "status": self.status,
            "reliability": self.reliable,
            "promptLengthTokens": self.prompt_length_tokens,
            "phase": self.phase,
            "targetClass": self.target_class,
            "lengthStratum": self.length_stratum,
            "targetBlock": self.target_block,
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def evaluator_receipt_from_canonical(value: Any) -> CalibrationEvaluatorReceipt:
    mapping = _mapping(value, "evaluatorReceipt")
    required = (
        "schema", "recordId", "sourceReceiptDigest", "sourceOutputDigest",
        "evaluatorProtocolDigest", "status", "reliability",
        "promptLengthTokens", "phase", "targetClass", "lengthStratum", "targetBlock",
    )
    _fields(mapping, required, "evaluatorReceipt")
    if mapping["schema"] != EVALUATOR_RECEIPT_SCHEMA:
        raise CalibrationObservationError(f"evaluatorReceipt.schema must be {EVALUATOR_RECEIPT_SCHEMA!r}")
    if not isinstance(mapping["recordId"], str):
        raise CalibrationObservationError("evaluatorReceipt.recordId must be a sha256 digest")
    receipt = CalibrationEvaluatorReceipt(
        record_id=mapping["recordId"],
        source_receipt_digest=_optional_digest(
            mapping["sourceReceiptDigest"], "evaluatorReceipt.sourceReceiptDigest"
        ),
        source_output_digest=_optional_digest(
            mapping["sourceOutputDigest"], "evaluatorReceipt.sourceOutputDigest"
        ),
        evaluator_protocol_digest=mapping["evaluatorProtocolDigest"],
        status=mapping["status"],
        reliable=mapping["reliability"],
        prompt_length_tokens=mapping["promptLengthTokens"],
        phase=mapping["phase"],
        target_class=mapping["targetClass"],
        length_stratum=mapping["lengthStratum"],
        target_block=mapping["targetBlock"],
    )
    if canonicalize(mapping) != receipt.to_canonical():
        raise CalibrationObservationError("evaluatorReceipt is not in canonical form")
    return receipt


@dataclass(frozen=True)
class CalibrationObservationLink:
    """A record-to-source-to-evaluator receipt reference in the sidecar."""

    record_id: str
    source_receipt_digest: str | None
    source_output_digest: str | None
    evaluator_receipt_digest: str
    evaluator_protocol_digest: str

    def __post_init__(self) -> None:
        if not is_digest(self.record_id):
            raise CalibrationObservationError("observation.recordId must be a sha256 digest")
        if self.source_receipt_digest is not None and not is_digest(self.source_receipt_digest):
            raise CalibrationObservationError("observation.sourceReceiptDigest must be null or a sha256 digest")
        if self.source_output_digest is not None and not is_digest(self.source_output_digest):
            raise CalibrationObservationError("observation.sourceOutputDigest must be null or a sha256 digest")
        if not is_digest(self.evaluator_receipt_digest):
            raise CalibrationObservationError("observation.evaluatorReceiptDigest must be a sha256 digest")
        if not is_digest(self.evaluator_protocol_digest):
            raise CalibrationObservationError("observation.evaluatorProtocolDigest must be a sha256 digest")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": OBSERVATION_LINK_SCHEMA,
            "recordId": self.record_id,
            "sourceReceiptDigest": self.source_receipt_digest,
            "sourceOutputDigest": self.source_output_digest,
            "evaluatorReceiptDigest": self.evaluator_receipt_digest,
            "evaluatorProtocolDigest": self.evaluator_protocol_digest,
        })


def observation_link_from_canonical(value: Any) -> CalibrationObservationLink:
    mapping = _mapping(value, "observation")
    required = (
        "schema", "recordId", "sourceReceiptDigest", "sourceOutputDigest",
        "evaluatorReceiptDigest", "evaluatorProtocolDigest",
    )
    _fields(mapping, required, "observation")
    if mapping["schema"] != OBSERVATION_LINK_SCHEMA:
        raise CalibrationObservationError(f"observation.schema must be {OBSERVATION_LINK_SCHEMA!r}")
    if not isinstance(mapping["recordId"], str) or not isinstance(mapping["evaluatorReceiptDigest"], str):
        raise CalibrationObservationError("observation record and evaluator receipt IDs must be digests")
    link = CalibrationObservationLink(
        record_id=mapping["recordId"],
        source_receipt_digest=_optional_digest(
            mapping["sourceReceiptDigest"], "observation.sourceReceiptDigest"
        ),
        source_output_digest=_optional_digest(
            mapping["sourceOutputDigest"], "observation.sourceOutputDigest"
        ),
        evaluator_receipt_digest=mapping["evaluatorReceiptDigest"],
        evaluator_protocol_digest=mapping["evaluatorProtocolDigest"],
    )
    if canonicalize(mapping) != link.to_canonical():
        raise CalibrationObservationError("observation is not in canonical form")
    return link


@dataclass(frozen=True)
class CalibrationObservationArtifact:
    """Immutable, append-only observation sidecar for one paired archive digest."""

    archive_digest: str
    calibration_digest: str = SYNTHETIC_CALIBRATION_DIGEST
    rows: tuple[CalibrationObservationLink, ...] = ()
    evaluator_receipts: tuple[CalibrationEvaluatorReceipt, ...] = ()

    def __post_init__(self) -> None:
        if not is_digest(self.archive_digest):
            raise CalibrationObservationError("artifact.archiveDigest must be a sha256 digest")
        if self.calibration_digest != SYNTHETIC_CALIBRATION_DIGEST:
            raise CalibrationObservationError("artifact.calibrationDigest disagrees with synthetic calibration bundle")
        if not isinstance(self.rows, tuple) or not all(
            isinstance(row, CalibrationObservationLink) for row in self.rows
        ):
            raise CalibrationObservationError("artifact.rows must be a tuple of observation links")
        if not isinstance(self.evaluator_receipts, tuple) or not all(
            isinstance(receipt, CalibrationEvaluatorReceipt) for receipt in self.evaluator_receipts
        ):
            raise CalibrationObservationError("artifact.evaluatorReceipts must be a tuple of evaluator receipts")
        record_ids = [row.record_id for row in self.rows]
        if len(record_ids) != len(set(record_ids)):
            raise CalibrationObservationError("artifact contains duplicate recordId")
        receipt_by_digest = {receipt.digest: receipt for receipt in self.evaluator_receipts}
        if len(receipt_by_digest) != len(self.evaluator_receipts):
            raise CalibrationObservationError("artifact contains duplicate evaluatorReceiptDigest")
        if {row.evaluator_receipt_digest for row in self.rows} != set(receipt_by_digest):
            raise CalibrationObservationError("artifact rows and evaluator receipts must have a one-to-one binding")
        for row in self.rows:
            receipt = receipt_by_digest[row.evaluator_receipt_digest]
            if (
                receipt.record_id != row.record_id
                or receipt.source_receipt_digest != row.source_receipt_digest
                or receipt.source_output_digest != row.source_output_digest
                or receipt.evaluator_protocol_digest != row.evaluator_protocol_digest
            ):
                raise CalibrationObservationError("observation link disagrees with its evaluator receipt")

    @classmethod
    def for_archive(cls, archive: PairedArchive) -> "CalibrationObservationArtifact":
        if not isinstance(archive, PairedArchive):
            raise CalibrationObservationError("archive must be a PairedArchive")
        return cls(archive.digest)

    def append(
        self,
        record: MethodRunRecord,
        evaluator_receipt: CalibrationEvaluatorReceipt,
    ) -> "CalibrationObservationArtifact":
        """Return a new artifact with one validated append; existing rows stay unchanged."""
        if not isinstance(record, MethodRunRecord):
            raise CalibrationObservationError("record must be a MethodRunRecord")
        if not isinstance(evaluator_receipt, CalibrationEvaluatorReceipt):
            raise CalibrationObservationError("evaluator_receipt must be a CalibrationEvaluatorReceipt")
        if evaluator_receipt.record_id != record.record_id:
            raise CalibrationObservationError("evaluator receipt recordId disagrees with archive record")
        if evaluator_receipt.source_receipt_digest != record.receipt_digest:
            raise CalibrationObservationError("evaluator receipt sourceReceiptDigest disagrees with archive record")
        if evaluator_receipt.status != record.status:
            raise CalibrationObservationError("evaluator receipt status disagrees with archive record")
        target_class = SYNTHETIC_TARGET_CLASSES.get(record.target_id)
        if target_class is None:
            raise CalibrationObservationError("record target is outside the synthetic calibration bundle")
        if evaluator_receipt.target_class != target_class:
            raise CalibrationObservationError("evaluator receipt targetClass disagrees with archive record")
        if record.method_id not in METHODS:
            raise CalibrationObservationError("record method is outside the calibration analysis scope")
        link = CalibrationObservationLink(
            record_id=record.record_id,
            source_receipt_digest=record.receipt_digest,
            source_output_digest=evaluator_receipt.source_output_digest,
            evaluator_receipt_digest=evaluator_receipt.digest,
            evaluator_protocol_digest=evaluator_receipt.evaluator_protocol_digest,
        )
        return CalibrationObservationArtifact(
            archive_digest=self.archive_digest,
            calibration_digest=self.calibration_digest,
            rows=self.rows + (link,),
            evaluator_receipts=self.evaluator_receipts + (evaluator_receipt,),
        )

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": OBSERVATION_ARTIFACT_SCHEMA,
            "scientificUse": False,
            "purpose": OBSERVATION_PURPOSE,
            "archiveDigest": self.archive_digest,
            "calibrationDigest": self.calibration_digest,
            "rows": [row.to_canonical() for row in self.rows],
            "evaluatorReceipts": [receipt.to_canonical() for receipt in self.evaluator_receipts],
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


@dataclass(frozen=True)
class BoundCalibrationObservation:
    """A parsed evaluator row retaining its full archive and receipt linkage."""

    record_id: str
    source_receipt_digest: str | None
    source_output_digest: str | None
    evaluator_receipt_digest: str
    evaluator_protocol_digest: str
    status: str
    calibration_row: CalibrationRow | None


@dataclass(frozen=True)
class ParsedCalibrationObservations:
    archive_digest: str
    artifact_digest: str
    observations: tuple[BoundCalibrationObservation, ...]

    @property
    def analysis_rows(self) -> tuple[CalibrationRow, ...]:
        """Return only exact/semantic rows supported by calibration_analysis."""
        return tuple(
            observation.calibration_row
            for observation in self.observations
            if observation.calibration_row is not None
        )


def calibration_observations_from_canonical(
    value: Any,
    *,
    archive: PairedArchive,
) -> ParsedCalibrationObservations:
    """Strictly bind sidecar receipts to every record in a synthetic archive.

    Behavior-class observations are validated and retained in ``observations``
    but are omitted from ``analysis_rows`` because the current analysis computes
    only exact and semantic frontiers.  Every archive record must still have a
    matching observation link and evaluator receipt, including failures.
    """
    if not isinstance(archive, PairedArchive):
        raise CalibrationObservationError("archive must be a PairedArchive")
    mapping = _mapping(value, "artifact")
    required = (
        "schema", "scientificUse", "purpose", "archiveDigest", "calibrationDigest",
        "rows", "evaluatorReceipts",
    )
    _fields(mapping, required, "artifact")
    if mapping["schema"] != OBSERVATION_ARTIFACT_SCHEMA:
        raise CalibrationObservationError(f"artifact.schema must be {OBSERVATION_ARTIFACT_SCHEMA!r}")
    if mapping["scientificUse"] is not False:
        raise CalibrationObservationError("artifact.scientificUse must be false")
    if mapping["purpose"] != OBSERVATION_PURPOSE:
        raise CalibrationObservationError("artifact.purpose must identify synthetic calibration smoke only")
    if mapping["archiveDigest"] != archive.digest:
        raise CalibrationObservationError("artifact.archiveDigest disagrees with paired archive")
    if mapping["calibrationDigest"] != SYNTHETIC_CALIBRATION_DIGEST:
        raise CalibrationObservationError("artifact.calibrationDigest disagrees with synthetic calibration bundle")
    if not isinstance(mapping["rows"], list):
        raise CalibrationObservationError("artifact.rows must be a list")
    if not isinstance(mapping["evaluatorReceipts"], list):
        raise CalibrationObservationError("artifact.evaluatorReceipts must be a list")

    rows = tuple(observation_link_from_canonical(item) for item in mapping["rows"])
    receipts = tuple(evaluator_receipt_from_canonical(item) for item in mapping["evaluatorReceipts"])
    artifact = CalibrationObservationArtifact(
        archive_digest=archive.digest,
        calibration_digest=mapping["calibrationDigest"],
        rows=rows,
        evaluator_receipts=receipts,
    )
    if canonicalize(mapping) != artifact.to_canonical():
        raise CalibrationObservationError("artifact is not in canonical form")

    archive_by_id = {record.record_id: record for record in archive.records}
    if len(archive_by_id) != len(archive.records):
        raise CalibrationObservationError("paired archive contains duplicate recordId")
    if set(archive_by_id) != {row.record_id for row in rows}:
        raise CalibrationObservationError("artifact must contain exactly one observation for every archive record")
    receipt_by_digest = {receipt.digest: receipt for receipt in receipts}
    block_by_target: dict[str, str | None] = {}
    bound: list[BoundCalibrationObservation] = []

    for link in rows:
        record = archive_by_id[link.record_id]
        if link.source_receipt_digest != record.receipt_digest:
            raise CalibrationObservationError("observation sourceReceiptDigest disagrees with archive record")
        receipt = receipt_by_digest[link.evaluator_receipt_digest]
        if receipt.status != record.status:
            raise CalibrationObservationError("evaluator receipt status disagrees with archive record")
        target_class = SYNTHETIC_TARGET_CLASSES.get(record.target_id)
        if target_class is None:
            raise CalibrationObservationError("paired archive target is outside the synthetic calibration bundle")
        if receipt.target_class != target_class:
            raise CalibrationObservationError("evaluator receipt targetClass disagrees with archive target")
        if record.method_id not in METHODS:
            raise CalibrationObservationError("paired archive method is outside the calibration analysis scope")
        if record.target_id in block_by_target and block_by_target[record.target_id] != receipt.target_block:
            raise CalibrationObservationError("targetBlock must be stable for each target")
        block_by_target[record.target_id] = receipt.target_block

        analysis_row = None
        if target_class in TARGET_CLASSES:
            analysis_row = CalibrationRow(
                target_id=record.target_id,
                target_class=target_class,
                method_id=record.method_id,
                phase=receipt.phase,
                seed=record.seed,
                length_stratum=receipt.length_stratum,
                status=record.status,
                reliable=receipt.reliable,
                length_tokens=receipt.prompt_length_tokens,
                target_block=receipt.target_block,
            )
        bound.append(BoundCalibrationObservation(
            record_id=record.record_id,
            source_receipt_digest=record.receipt_digest,
            source_output_digest=receipt.source_output_digest,
            evaluator_receipt_digest=receipt.digest,
            evaluator_protocol_digest=receipt.evaluator_protocol_digest,
            status=record.status,
            calibration_row=analysis_row,
        ))

    return ParsedCalibrationObservations(
        archive_digest=archive.digest,
        artifact_digest=artifact.digest,
        observations=tuple(bound),
    )


__all__ = [
    "CalibrationEvaluatorReceipt",
    "CalibrationObservationArtifact",
    "CalibrationObservationError",
    "CalibrationObservationLink",
    "BoundCalibrationObservation",
    "EVALUATOR_RECEIPT_SCHEMA",
    "OBSERVATION_ARTIFACT_SCHEMA",
    "OBSERVATION_LINK_SCHEMA",
    "OBSERVATION_PURPOSE",
    "ParsedCalibrationObservations",
    "SYNTHETIC_CALIBRATION_DIGEST",
    "SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST",
    "calibration_observations_from_canonical",
    "evaluator_receipt_from_canonical",
    "observation_link_from_canonical",
]
