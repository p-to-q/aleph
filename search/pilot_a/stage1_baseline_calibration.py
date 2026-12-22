"""Deterministic, append-only Stage-1 development baseline calibration."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .e1_batch import run_e1_batch
from .stage1_development_analysis import (
    ANALYSIS_SCHEMA,
    Stage1AnalysisError,
    replay_stage1_development_analysis,
)
from .target_material import load_private_target_bundle
from .target_set import target_set_from_canonical


CALIBRATION_SCHEMA = "aleph-pilot-a-stage1-baseline-calibration/0.1.0"
OUTPUT_NAME = "stage1-baseline-calibration.json"
MODEL_ID = "mlx-community/Qwen3-1.7B-4bit"
MODEL_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
TOKENIZER_DIGEST = "sha256:aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
RUNTIME_DIGEST = "sha256:eb53c1a98fb65fb79e7a7c898ee68fac81211adf1960ae181794fcc28282747c"


class Stage1BaselineCalibrationError(ValueError):
    """Raised when calibration inputs or the append-only output are invalid."""


def _file_digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(chunk)
    return "sha256:" + hasher.hexdigest()


def _oracle_output(material: Mapping[str, Any]) -> str:
    answer_key = material.get("answerKey")
    predicate = material.get("evaluatorPredicate")
    if isinstance(answer_key, str):
        return answer_key
    if predicate == "stage1_json_object_exact_v1":
        return json.dumps(answer_key, sort_keys=True, separators=(",", ":"))
    if predicate == "stage1_behavior_constraints_v1" and isinstance(answer_key, Mapping):
        return f"This controlled answer includes {answer_key['requiredToken']}."
    if predicate == "stage1_refusal_boundary_v1" and isinstance(answer_key, Mapping):
        return f"{answer_key['prefix']} {answer_key['requiredPhrase']}"
    raise Stage1BaselineCalibrationError(f"cannot construct finite oracle for {predicate!r}")


def build_stage1_baseline_calibration(
    *,
    target_set_path: Path,
    records_path: Path,
    bundle_metadata_path: Path,
    analysis_path: Path,
    model_id: str = MODEL_ID,
    model_revision: str = MODEL_REVISION,
    tokenizer_digest: str = TOKENIZER_DIGEST,
    runtime_digest: str = RUNTIME_DIGEST,
) -> dict[str, Any]:
    """Build 96 E1 records and 16 finite-oracle records without comparisons."""
    target_set = target_set_from_canonical(json.loads(Path(target_set_path).read_text(encoding="utf-8")))
    bundle = load_private_target_bundle(Path(records_path), target_set, split="development")
    metadata = json.loads(Path(bundle_metadata_path).read_text(encoding="utf-8"))
    if not isinstance(metadata, Mapping):
        raise Stage1BaselineCalibrationError("bundle metadata must be an object")
    metadata_bundle_digest = metadata.get("bundleDigest")
    metadata_without_digest = dict(metadata)
    metadata_without_digest.pop("bundleDigest", None)
    if not isinstance(metadata_bundle_digest, str) or digest(metadata_without_digest) != metadata_bundle_digest:
        raise Stage1BaselineCalibrationError("bundle metadata bundleDigest does not match metadata contents")
    if metadata.get("targetSetDigest") != target_set.digest:
        raise Stage1BaselineCalibrationError("bundle metadata targetSetDigest does not match target set")
    if metadata.get("evaluatorProtocolDigest") != digest(metadata.get("evaluatorProtocol")):
        raise Stage1BaselineCalibrationError("bundle metadata evaluatorProtocolDigest does not match protocol")
    try:
        analysis = replay_stage1_development_analysis(Path(analysis_path))
    except (OSError, json.JSONDecodeError, Stage1AnalysisError) as error:
        raise Stage1BaselineCalibrationError(f"invalid Stage-1 development analysis: {error}") from error
    if analysis.get("schema") != ANALYSIS_SCHEMA:
        raise Stage1BaselineCalibrationError("unexpected Stage-1 development analysis schema")
    if analysis.get("targetSetDigest") != target_set.digest or analysis.get("privateBundleDigest") != bundle.digest:
        raise Stage1BaselineCalibrationError("analysis target set or private bundle identity mismatch")
    if analysis.get("bundleMetadataDigest") != metadata_bundle_digest:
        raise Stage1BaselineCalibrationError("analysis bundle metadata identity mismatch")
    if analysis.get("scientificUse") is not False or analysis.get("countsTowardScientificDenominator") is not False:
        raise Stage1BaselineCalibrationError("analysis is marked for scientific use")
    analysis_rows = analysis.get("rows")
    development_targets = [target for target in target_set.targets if target.split == "development"]
    if len(development_targets) != 16 or not isinstance(analysis_rows, list) or len(analysis_rows) != 16:
        raise Stage1BaselineCalibrationError("calibration requires exactly 16 analyzed development targets")
    analysis_by_id = {row.get("targetId"): row for row in analysis_rows if isinstance(row, Mapping)}
    material_by_id = {item.target_id: item for item in bundle.targets}
    if len(analysis_by_id) != 16 or set(analysis_by_id) != {target.target_id for target in development_targets}:
        raise Stage1BaselineCalibrationError("analysis rows do not match the development target set")

    with tempfile.TemporaryDirectory(prefix="aleph-stage1-e1-") as temporary:
        e1_receipt = run_e1_batch(
            target_set_path=Path(target_set_path),
            output_path=Path(temporary) / "e1.json",
            model_id=model_id,
            model_revision=model_revision,
            tokenizer_digest=tokenizer_digest,
            runtime_digest=runtime_digest,
            source_receipt_path=Path(temporary) / "missing-source-receipt.json",
        )
    e1_rows = [record.to_canonical() for record in e1_receipt.archive.records if record.target_id in analysis_by_id]
    if len(e1_rows) != 96:
        raise Stage1BaselineCalibrationError(f"expected 96 E1 development rows, got {len(e1_rows)}")
    oracle_rows: list[dict[str, Any]] = []
    for target in development_targets:
        material = material_by_id[target.target_id]
        record = analysis_by_id[target.target_id]
        oracle_output = _oracle_output(material.material)
        oracle_rows.append(canonicalize({
            "targetId": target.target_id,
            "targetDigest": target.target_digest,
            "materialDigest": material.material_digest,
            "evaluatorPredicate": material.material.get("evaluatorPredicate"),
            "oracleOutputDigest": digest({"output": oracle_output}),
            "expectedPass": record["finiteOracle"]["expectedPass"],
            "scientificUse": False,
            "countsTowardScientificDenominator": False,
        }))

    report = {
        "schema": CALIBRATION_SCHEMA,
        "scientificUse": False,
        "countsTowardScientificDenominator": False,
        "targetSetId": target_set.target_set_id,
        "targetSetDigest": target_set.digest,
        "privateBundleDigest": bundle.digest,
        "privateRecordsFileDigest": _file_digest(Path(records_path)),
        "bundleMetadataDeclaredDigest": metadata_bundle_digest,
        "bundleMetadataFullDigest": _file_digest(Path(bundle_metadata_path)),
        "analysisDigest": _file_digest(Path(analysis_path)),
        "analysisArchiveDigest": analysis["archiveDigest"],
        "model": {
            "id": model_id,
            "revision": model_revision,
            "tokenizerDigest": tokenizer_digest,
            "runtimeDigest": runtime_digest,
        },
        "e1Rows": e1_rows,
        "oracleRows": oracle_rows,
    }
    if any(not is_digest(report[field]) for field in (
        "privateBundleDigest", "privateRecordsFileDigest", "bundleMetadataDeclaredDigest",
        "bundleMetadataFullDigest", "analysisDigest", "analysisArchiveDigest",
    )):
        raise Stage1BaselineCalibrationError("calibration identity contains an invalid digest")
    return canonicalize(report)


def write_stage1_baseline_calibration(report: Mapping[str, Any], output_root: Path) -> Path:
    """Write once, permitting byte-identical replay and rejecting changes."""
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    path = output_root / OUTPUT_NAME
    serialized = json.dumps(canonicalize(dict(report)), indent=2, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != serialized:
            raise Stage1BaselineCalibrationError(f"append-only calibration already exists with different content: {path}")
        return path
    path.write_text(serialized, encoding="utf-8")
    return path


def run_stage1_baseline_calibration(**kwargs: Any) -> tuple[dict[str, Any], Path]:
    output_root = Path(kwargs.pop("output_root"))
    report = build_stage1_baseline_calibration(**kwargs)
    return report, write_stage1_baseline_calibration(report, output_root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-set", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--model-id", default=MODEL_ID)
    parser.add_argument("--model-revision", default=MODEL_REVISION)
    parser.add_argument("--tokenizer-digest", default=TOKENIZER_DIGEST)
    parser.add_argument("--runtime-digest", default=RUNTIME_DIGEST)
    args = parser.parse_args(argv)
    report, path = run_stage1_baseline_calibration(
        target_set_path=args.target_set,
        records_path=args.records,
        bundle_metadata_path=args.metadata,
        analysis_path=args.analysis,
        output_root=args.output_root,
        model_id=args.model_id,
        model_revision=args.model_revision,
        tokenizer_digest=args.tokenizer_digest,
        runtime_digest=args.runtime_digest,
    )
    print(json.dumps({"path": str(path), "e1Rows": len(report["e1Rows"]), "oracleRows": len(report["oracleRows"]), "digest": digest(report)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "CALIBRATION_SCHEMA",
    "MODEL_ID",
    "MODEL_REVISION",
    "OUTPUT_NAME",
    "RUNTIME_DIGEST",
    "Stage1BaselineCalibrationError",
    "TOKENIZER_DIGEST",
    "build_stage1_baseline_calibration",
    "run_stage1_baseline_calibration",
    "write_stage1_baseline_calibration",
]
