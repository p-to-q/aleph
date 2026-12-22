"""Offline verifier for the six-model paired local-MLX receipt index."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from search.engine.canonical import digest
from search.pilot_a.verify_local_mlx_paired_receipt import verify_path

GRID_SCHEMA = "aleph-local-mlx-paired-mechanism-grid/0.1.0"
EXPECTED_MODEL_NAMES = (
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit",
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit",
    "mlx-community/Llama-3.2-1B-Instruct-4bit",
    "mlx-community/Llama-3.2-3B-Instruct-4bit",
    "mlx-community/Qwen3-1.7B-4bit",
    "mlx-community/Qwen3-4B-4bit",
)


class PairedGridError(ValueError):
    """Raised when the aggregate or one of its receipt bindings is invalid."""


def _raw_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def verify_grid(
    path: Path,
    *,
    expected_raw_sha256: str | None = None,
    check_source: bool = True,
) -> dict[str, Any]:
    """Replay the exact model set, raw-file hashes, and receipt bindings."""
    path = Path(path).resolve(strict=True)
    try:
        aggregate = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PairedGridError(f"cannot read paired grid: {error}") from error
    if not isinstance(aggregate, dict) or aggregate.get("schema") != GRID_SCHEMA:
        raise PairedGridError("paired grid schema is invalid")
    if aggregate.get("scientificUse") is not False or aggregate.get("syntheticOnly") is not True:
        raise PairedGridError("paired grid must remain synthetic-only")
    if aggregate.get("countsTowardScientificDenominator") is not False:
        raise PairedGridError("paired grid must be excluded from scientific denominators")
    if aggregate.get("gridSha256") != digest(
        {key: value for key, value in aggregate.items() if key != "gridSha256"}
    ):
        raise PairedGridError("paired grid self-excluding digest mismatch")
    raw_sha = _raw_sha256(path)
    sidecar = path.with_suffix(path.suffix + ".sha256")
    try:
        sidecar_sha = sidecar.read_text(encoding="ascii").strip()
    except OSError as error:
        raise PairedGridError(f"paired grid raw SHA sidecar is missing: {error}") from error
    if sidecar_sha != raw_sha:
        raise PairedGridError("paired grid raw SHA sidecar mismatch")
    if expected_raw_sha256 is not None and raw_sha != expected_raw_sha256:
        raise PairedGridError("paired grid raw SHA differs from the expected digest")

    entries = aggregate.get("receipts")
    if not isinstance(entries, list) or len(entries) != len(EXPECTED_MODEL_NAMES):
        raise PairedGridError("paired grid does not contain exactly six receipts")
    names: list[str] = []
    verified: list[dict[str, Any]] = []
    root = path.parent.resolve(strict=True)
    for entry in entries:
        if not isinstance(entry, dict):
            raise PairedGridError("paired grid receipt entry is malformed")
        name = entry.get("modelName")
        rel_path = entry.get("path")
        if not isinstance(name, str) or name not in EXPECTED_MODEL_NAMES:
            raise PairedGridError("paired grid contains an unexpected model")
        if name in names:
            raise PairedGridError("paired grid contains a duplicate model")
        if not isinstance(rel_path, str) or not rel_path:
            raise PairedGridError("paired grid receipt path is missing")
        try:
            receipt_path = (root / rel_path).resolve(strict=True)
        except OSError as error:
            raise PairedGridError(f"paired grid receipt is missing for {name}: {error}") from error
        if not receipt_path.is_relative_to(root) or not receipt_path.is_file():
            raise PairedGridError("paired grid receipt path escapes its receipt directory")
        raw = _raw_sha256(receipt_path)
        if raw != entry.get("rawFileSha256"):
            raise PairedGridError(f"raw receipt SHA mismatch for {name}")
        try:
            replay = verify_path(
                receipt_path,
                expected_raw_sha256=raw,
                check_source=check_source,
            )
            artifact = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError) as error:
            raise PairedGridError(f"receipt replay failed for {name}: {error}") from error
        if artifact.get("modelName") != name:
            raise PairedGridError(f"receipt model identity mismatch for {name}")
        if replay["receiptSha256"] != entry.get("receiptSha256"):
            raise PairedGridError(f"canonical receipt digest mismatch for {name}")
        if artifact.get("runtime", {}).get("snapshotFilesDigest") != entry.get("snapshotFilesDigest"):
            raise PairedGridError(f"snapshot digest mismatch for {name}")
        if artifact.get("modelFileSha256") != entry.get("modelFileSha256"):
            raise PairedGridError(f"weight digest mismatch for {name}")
        if len(artifact["generations"]) != 55 or len(artifact["rows"]) != 104:
            raise PairedGridError(f"paired receipt has an unexpected design size for {name}")
        completed_generation = sum(row["generationStatus"] == "completed" for row in artifact["generations"])
        completed_evaluations = sum(row["evaluationStatus"] == "completed" for row in artifact["rows"])
        completed_diagnostics = sum(row.get("diagnosticStatus") == "completed" for row in artifact["rows"])
        exact_matches = sum(row.get("matched") is True for row in artifact["rows"])
        observed = {
            "generationUnits": len(artifact["generations"]),
            "generationCompleted": completed_generation,
            "targetEvaluationPairs": len(artifact["rows"]),
            "evaluationsCompleted": completed_evaluations,
            "diagnosticPairsCompleted": completed_diagnostics,
            "exactMatches": exact_matches,
        }
        if entry.get("counts") != observed:
            raise PairedGridError(f"declared count mismatch for {name}")
        names.append(name)
        verified.append(artifact)
    if tuple(sorted(names)) != EXPECTED_MODEL_NAMES:
        raise PairedGridError("paired grid model set is incomplete")
    summary = aggregate.get("summary")
    expected_summary = {
        "modelCount": len(verified),
        "generationUnits": sum(len(a["generations"]) for a in verified),
        "targetEvaluationPairs": sum(len(a["rows"]) for a in verified),
        "generationFailures": sum(sum(g["generationStatus"] != "completed" for g in a["generations"]) for a in verified),
        "evaluationFailures": sum(sum(r["evaluationStatus"] != "completed" for r in a["rows"]) for a in verified),
        "diagnosticFailures": sum(sum(r.get("diagnosticStatus") == "failed" for r in a["rows"]) for a in verified),
        "targetBlindExactMatches": sum(
            sum(r.get("matched") is True for r in a["rows"] if r["arm"] == "target-blind-prefix")
            for a in verified
        ),
        "targetVisibleExactMatches": sum(
            sum(r.get("matched") is True for r in a["rows"] if r["arm"] == "target-visible")
            for a in verified
        ),
    }
    if summary != expected_summary:
        raise PairedGridError("paired grid summary differs from replayed receipts")
    return {
        "valid": True,
        "gridSha256": aggregate["gridSha256"],
        "rawFileSha256": raw_sha,
        "sourceChecked": check_source,
        "summary": expected_summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--raw-sha256")
    parser.add_argument("--no-check-source", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify_grid(
        args.path,
        expected_raw_sha256=args.raw_sha256,
        check_source=not args.no_check_source,
    ), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
