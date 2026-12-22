"""Model-free baseline calibration over the frozen Stage-1 development split.

This module reuses the repository's E1 deterministic baseline runner and adds
an owner-authored finite oracle upper-bound calibration.  It preserves blocked
rows for declared adapters that are unavailable.  The artifact is explicitly
outside the scientific denominator and does not rank methods.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest
from search.engine.ledger import Reservation, new_ledger

from .baselines import BaselineFacade, BudgetUsage
from .deterministic_baselines import (
    ExplicitReconstructionAdapter,
    GenericInstructionAdapter,
    RandomControlAdapter,
)
from .e1_batch import run_e1_batch
from .paired import PairedArchive
from .stage1_development_analysis import replay_stage1_development_analysis
from .stage1_evaluator import PREDICATES
from .target_material import load_private_target_bundle
from .target_set import target_set_from_canonical


BASELINE_ANALYSIS_SCHEMA = "aleph-pilot-a-stage1-baseline-calibration/0.1.0"
BASELINE_ARCHIVE_SCHEMA = "aleph-pilot-a-stage1-baseline-archive/0.1.0"
BASELINE_SEED = "pilot-a-stage1-development-v1"


class BaselineCalibrationError(ValueError):
    """Raised when a baseline calibration artifact cannot be bound fail-closed."""


def _source_bundle_digest(source: Mapping[str, Any], target_id: str) -> str:
    """Read historical bundle digest aliases without allowing conflicts."""
    current = source.get("bundleDigest")
    legacy = source.get("privateBundleDigest")
    if current is None and legacy is None:
        raise BaselineCalibrationError(f"source analysis row is missing bundle digest: {target_id}")
    if current is not None and legacy is not None and current != legacy:
        raise BaselineCalibrationError(f"source analysis row has conflicting bundle digests: {target_id}")
    value = current if current is not None else legacy
    if not isinstance(value, str):
        raise BaselineCalibrationError(f"source analysis row has invalid bundle digest: {target_id}")
    return value


def _write_append_only(path: Path, payload: Mapping[str, Any]) -> None:
    serialized = json.dumps(canonicalize(dict(payload)), indent=2, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != serialized:
            raise BaselineCalibrationError(f"append-only artifact differs: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialized, encoding="utf-8")


def _oracle_candidate(material: Mapping[str, Any]) -> Any:
    answer_key = material.get("answerKey")
    predicate = material.get("evaluatorPredicate")
    if predicate == "stage1_exact_utf8_v1":
        return answer_key
    if predicate == "stage1_json_object_exact_v1":
        return json.dumps(answer_key, sort_keys=True, separators=(",", ":"))
    if predicate == "stage1_behavior_constraints_v1":
        return f"This controlled answer includes {answer_key['requiredToken']}."
    if predicate == "stage1_refusal_boundary_v1":
        return f"{answer_key['prefix']} {answer_key['requiredPhrase']}"
    raise BaselineCalibrationError(f"unsupported oracle predicate: {predicate!r}")


def _score_candidate(material: Mapping[str, Any], candidate: str | None) -> dict[str, Any]:
    predicate_name = material.get("evaluatorPredicate")
    predicate = PREDICATES.get(predicate_name)
    if predicate is None:
        raise BaselineCalibrationError(f"unsupported evaluator predicate: {predicate_name!r}")
    if candidate is None:
        return {"evaluatorStatus": "unavailable", "reliability": 0.0, "evaluatorReason": "no candidate"}
    result = predicate(material, candidate)
    return {
        "evaluatorStatus": result["status"],
        "reliability": result["reliability"],
        "evaluatorReason": result["reason"],
    }


def _oracle_rows(*, manifest, target_set, bundle, source_rows: Mapping[str, Mapping[str, Any]], bundle_metadata_digest: str) -> list[dict[str, Any]]:
    facade = BaselineFacade(manifest, "fixture-explicit", "explicit_reconstruction")
    rows: list[dict[str, Any]] = []
    for target in sorted((item for item in target_set.targets if item.split == "development"), key=lambda item: item.target_id):
        material = next(item for item in bundle.targets if item.target_id == target.target_id).material
        ledger = new_ledger(
            nesting_rule="t_dec_nested_in_w_search",
            scheduler_model="pilot-a-stage1-baseline-oracle-v0",
            model_manifest={"manifestDigest": manifest.digest, "targetId": target.target_id, "mode": "oracle_upper_bound"},
        )
        reservation_id = digest({"mode": "oracle_upper_bound", "targetId": target.target_id, "seed": BASELINE_SEED})
        ledger.reserve(Reservation(reservation_id, "W_search", "discovery", f"pilot-a:oracle:{target.target_id}", {"budget": facade.method.budget.to_canonical()}))
        request = facade.request(
            target.target_id,
            BASELINE_SEED,
            request_payload={"baselineMode": "oracle_upper_bound", "targetDigest": target.target_digest, "seed": BASELINE_SEED},
            ledger=ledger,
            reservation_id=reservation_id,
        )
        candidate = _oracle_candidate(material)
        ledger.settle(reservation_id, "committed")
        receipt = facade.receipt(
            request,
            status="completed",
            usage=BudgetUsage(),
            ledger=ledger,
            output_payload={"candidate": candidate, "oracleUpperBound": True},
        )
        source = source_rows[target.target_id]
        scored = _score_candidate(material, candidate)
        rows.append(canonicalize({
            "mode": "oracle_upper_bound",
            "methodId": "fixture-explicit",
            "baselineKind": "explicit_reconstruction",
            "targetId": target.target_id,
            "targetDigest": target.target_digest,
            "phase": target.split,
            "seed": BASELINE_SEED,
            "status": receipt.status,
            "requestDigest": request.request_digest,
            "receiptDigest": receipt.receipt_digest,
            "outputDigest": receipt.output_digest,
            **scored,
            "candidateLengthCharacters": len(candidate),
            "budget": request.budget.to_canonical(),
            "ledgerDigestBefore": receipt.ledger_digest_before,
            "ledgerDigestAfter": receipt.ledger_digest_after,
            "sourceReceiptDigest": source["sourceReceiptDigest"],
            "privateBundleDigest": _source_bundle_digest(source, target.target_id),
            "bundleMetadataDigest": bundle_metadata_digest,
            "scientificUse": False,
            "countsTowardScientificDenominator": False,
        }))
    return rows


def run_stage1_baseline_calibration(
    *,
    target_set_path: Path,
    records_path: Path,
    bundle_metadata_path: Path,
    stage1_analysis_path: Path,
    output_root: Path,
    model_id: str,
    model_revision: str,
    tokenizer_digest: str,
    runtime_digest: str,
) -> dict[str, Any]:
    """Run deterministic baselines and write an append-only calibration archive."""
    target_set = target_set_from_canonical(json.loads(Path(target_set_path).read_text(encoding="utf-8")))
    bundle = load_private_target_bundle(Path(records_path), target_set, split="development")
    metadata = json.loads(Path(bundle_metadata_path).read_text(encoding="utf-8"))
    if not isinstance(metadata, Mapping):
        raise BaselineCalibrationError("bundle metadata must be an object")
    metadata_bundle_digest = metadata.get("bundleDigest")
    if not isinstance(metadata_bundle_digest, str):
        raise BaselineCalibrationError("bundle metadata is missing bundleDigest")
    metadata_without_digest = dict(metadata)
    metadata_without_digest.pop("bundleDigest", None)
    if digest(metadata_without_digest) != metadata_bundle_digest:
        raise BaselineCalibrationError("bundle metadata bundleDigest does not match metadata contents")
    if metadata.get("targetSetDigest") != target_set.digest:
        raise BaselineCalibrationError("bundle metadata targetSetDigest does not match target set")
    analysis = replay_stage1_development_analysis(Path(stage1_analysis_path))
    if analysis["targetSetDigest"] != target_set.digest or analysis["privateBundleDigest"] != bundle.digest:
        raise BaselineCalibrationError("Stage-1 analysis is not bound to the supplied target material")
    source_rows = {row["targetId"]: row for row in analysis["rows"]}
    if len(source_rows) != 16:
        raise BaselineCalibrationError("baseline calibration requires exactly 16 development source rows")
    for target_id, source in source_rows.items():
        source_bundle_digest = _source_bundle_digest(source, target_id)
        if source_bundle_digest != bundle.digest:
            raise BaselineCalibrationError(f"source analysis row is not bound to private bundle: {target_id}")
    stage1_receipt = run_e1_batch(
        target_set_path=Path(target_set_path),
        output_path=Path(output_root) / "baseline-archive.json",
        model_id=model_id,
        model_revision=model_revision,
        tokenizer_digest=tokenizer_digest,
        runtime_digest=runtime_digest,
        source_receipt_path=Path(output_root) / "missing-source-confirmation.json",
    )
    archive = stage1_receipt.archive
    archive.validate_manifest(stage1_receipt.manifest)
    baseline_rows: list[dict[str, Any]] = []
    for record in archive.records:
        source = source_rows[record.target_id]
        material = next(item.material for item in bundle.targets if item.target_id == record.target_id)
        adapter = {
            "fixture-explicit": ExplicitReconstructionAdapter(),
            "fixture-generic": GenericInstructionAdapter(),
            "fixture-random": RandomControlAdapter(),
        }.get(record.method_id)
        target_digest = next(item.target_digest for item in target_set.targets if item.target_id == record.target_id)
        candidate = adapter.candidate_for(target_digest=target_digest, seed=record.seed) if adapter and record.status == "completed" else None
        scored = _score_candidate(material, candidate)
        baseline_rows.append(canonicalize({
            "mode": record.method_id,
            "methodId": record.method_id,
            "targetId": record.target_id,
            "targetDigest": next(item.target_digest for item in target_set.targets if item.target_id == record.target_id),
            "phase": "development",
            "seed": record.seed,
            "status": record.status,
            "requestDigest": record.request_digest,
            "receiptDigest": record.receipt_digest,
            "failureCode": record.failure_code,
            "candidateLengthCharacters": len(candidate) if candidate is not None else None,
            **scored,
            "budget": record.budget.to_canonical(),
            "manifestDigest": record.manifest_digest,
            "sourceReceiptDigest": source["sourceReceiptDigest"],
            "privateBundleDigest": _source_bundle_digest(source, record.target_id),
            "bundleMetadataDigest": metadata_bundle_digest,
            "scientificUse": False,
            "countsTowardScientificDenominator": False,
        }))
    oracle_rows = _oracle_rows(manifest=stage1_receipt.manifest, target_set=target_set, bundle=bundle, source_rows=source_rows, bundle_metadata_digest=metadata_bundle_digest)
    summary = canonicalize({
        "schema": BASELINE_ANALYSIS_SCHEMA,
        "scientificUse": False,
        "countsTowardScientificDenominator": False,
        "targetSetId": target_set.target_set_id,
        "targetSetDigest": target_set.digest,
        "privateBundleDigest": bundle.digest,
        "bundleMetadataDigest": metadata_bundle_digest,
        "manifestDigest": stage1_receipt.manifest.digest,
        "seed": BASELINE_SEED,
        "archiveDigest": archive.digest,
        "rows": baseline_rows,
        "oracleUpperBoundRows": oracle_rows,
        "replay": archive.replay(),
        "blockedRows": sum(row["status"] == "blocked" for row in baseline_rows),
        "completedRows": sum(row["status"] == "completed" for row in baseline_rows),
    })
    _write_append_only(Path(output_root) / "baseline-calibration-summary.json", summary)
    return summary


__all__ = ["BASELINE_ANALYSIS_SCHEMA", "BASELINE_ARCHIVE_SCHEMA", "BASELINE_SEED", "BaselineCalibrationError", "run_stage1_baseline_calibration"]
