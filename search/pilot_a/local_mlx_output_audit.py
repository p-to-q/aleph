"""Retained-output audit for the synthetic Qwen MLX associative-cue probe.

This diagnostic replays the existing 24-row Qwen3-1.7B association/copy/neutral
grid to retain visible nonmatching completions after removing any tagged think
blocks. It is a format/evaluator audit, not a new benchmark or a scientific
replicate.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import math
import platform
import subprocess
import time
from pathlib import Path
from typing import Any, Mapping

from search.engine.adapters import mlx
from search.engine.canonical import canonicalize, digest, digest_bytes, is_digest
from search.pilot_a.controlled_synthetic_evaluator import evaluate_receipt
from search.pilot_a.local_mlx_association_probe import (
    EXPECTED_MODEL_NAMES,
    _visible_answer,
    design_rows,
    producer_source_identity,
    validate_model_manifest,
    verify_path as verify_reference_path,
)
from search.pilot_a.local_mlx_logit_probe import render_and_tokenize

SCHEMA = "aleph-local-mlx-qwen-output-audit/0.1.0"
MODEL_NAME = "mlx-community/Qwen3-1.7B-4bit"
MODEL_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
MAX_TOKENS = 16
TEMPERATURE = 0.0
MANIFEST_PATH = Path("search/pilot_a/calibration/local-mlx-target-blind-grid-20261222/model-manifest.json")
REFERENCE_PATH = Path("search/pilot_a/calibration/local-mlx-association-probe-20261223/mlx-community-Qwen3-1.7B-4bit.json")
PRODUCER_FILES = (
    "search/pilot_a/local_mlx_output_audit.py",
    "search/pilot_a/local_mlx_association_probe.py",
    "search/pilot_a/local_mlx_logit_probe.py",
    "search/pilot_a/controlled_synthetic_evaluator.py",
    "search/engine/adapters/mlx.py",
    "search/engine/canonical.py",
)


class OutputAuditError(ValueError):
    """Raised when the replay inputs or output receipt violate the contract."""


def _file_sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return "sha256:" + value.hexdigest()


def _source_identity(root: Path) -> dict[str, Any]:
    root = root.resolve(strict=True)
    records = []
    for relative in PRODUCER_FILES:
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise OutputAuditError(f"producer file is outside repository: {relative}")
        records.append({"path": relative, "bytes": path.stat().st_size, "sha256": _file_sha256(path)})
    return {"files": records, "filesSha256": digest(records)}


def _reference_receipt(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    report = verify_reference_path(path, check_source=True)
    value = json.loads(path.read_text(encoding="utf-8"))
    rows = value.get("rows")
    if not isinstance(rows, list) or len(rows) != 24:
        raise OutputAuditError("reference association receipt must contain exactly 24 rows")
    if value.get("model", {}).get("name") != MODEL_NAME:
        raise OutputAuditError("reference receipt model differs from the fixed Qwen checkpoint")
    index = {(row.get("targetId"), row.get("arm")): row for row in rows}
    if len(index) != 24:
        raise OutputAuditError("reference receipt has duplicate or missing target/arm rows")
    return value, {**report, "path": str(path), "rows": index}


def frozen_design() -> dict[str, Any]:
    return {
        "rows": 24,
        "arms": ["association-cue", "literal-copy", "neutral"],
        "temperature": TEMPERATURE,
        "maxTokens": MAX_TOKENS,
        "generationCallsPerRow": 1,
        "retention": "visible completion retained after removing any tagged think block; original raw output retained only by digest",
        "inferenceBoundary": "one finite synthetic grid; no population estimate, model rank, mechanism, or search-advantage claim",
    }


def validate_manifest(path: Path) -> tuple[Path, str]:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise OutputAuditError(f"cannot read local model manifest: {error}") from error
    specs = validate_model_manifest(manifest)
    by_name = {item["modelName"]: Path(item["modelPath"]).resolve(strict=True) for item in specs}
    if tuple(sorted(by_name)) != EXPECTED_MODEL_NAMES or MODEL_NAME not in by_name:
        raise OutputAuditError("model manifest does not contain the frozen six-model inventory")
    body = {key: item for key, item in manifest.items() if key != "manifestSha256"}
    manifest_digest = digest(body)
    if manifest.get("manifestSha256") != manifest_digest:
        raise OutputAuditError("model manifest digest mismatch")
    model_path = by_name[MODEL_NAME]
    if model_path.name != MODEL_REVISION:
        raise OutputAuditError("Qwen snapshot directory differs from the pinned revision")
    return model_path, manifest_digest


def make_row(
    *, spec: Mapping[str, str], tokenizer: Any, model: Any, mlx_lm: Any,
    sampler: Any, reference_row: Mapping[str, Any],
) -> dict[str, Any]:
    started = time.monotonic()
    row: dict[str, Any] = {
        **dict(spec),
        "status": "failed",
        "generationCallCount": 0,
        "failure": None,
    }
    try:
        rendered, prompt_ids = render_and_tokenize(tokenizer, spec["prompt"])
        row["generationCallCount"] = 1
        parts = list(mlx_lm.stream_generate(
            model,
            tokenizer,
            prompt=rendered,
            max_tokens=MAX_TOKENS,
            sampler=sampler,
        ))
        if not parts:
            raise OutputAuditError("stream_generate returned no response parts")
        raw_text = "".join(str(part.text) for part in parts)
        visible_text, think_redacted = _visible_answer(raw_text)
        evaluation = evaluate_receipt(
            expected=spec["target"], observed=visible_text, target_id=spec["targetId"]
        )
        raw_output_digest = digest({"rawOutput": raw_text})
        row.update({
            "status": "completed",
            "promptDigest": digest({"renderedPrompt": rendered}),
            "promptTokens": len(prompt_ids),
            "generatedTokenCount": len(parts),
            "finishReason": str(parts[-1].finish_reason),
            "thinkTagRedacted": bool(think_redacted),
            "rawOutputDigest": raw_output_digest,
            "visibleOutput": visible_text,
            "visibleOutputDigest": digest({"visibleOutput": visible_text}),
            "evaluatorReceipt": evaluation,
            "priorReceiptRawOutputDigest": reference_row.get("rawOutputDigest"),
            "reproducesPriorRawOutput": raw_output_digest == reference_row.get("rawOutputDigest"),
            "elapsedSeconds": round(time.monotonic() - started, 6),
        })
    except Exception as error:
        row.update({
            "failure": {
                "type": type(error).__name__,
                "messageDigest": digest({"message": str(error)[:500]}),
            },
            "elapsedSeconds": round(time.monotonic() - started, 6),
        })
    return canonicalize(row)


def build_receipt(
    *, rows: list[dict[str, Any]], weights_sha256: str, snapshot_files: list[dict[str, Any]],
    model_manifest_digest: str, reference: Mapping[str, Any], source_commit: str,
    source_identity: Mapping[str, Any], runtime: Mapping[str, Any],
    started_at: str,
) -> dict[str, Any]:
    plan = design_rows()
    if len(rows) != len(plan) or any(
        any(row.get(key) != spec[key] for key in spec)
        for row, spec in zip(rows, plan)
    ):
        raise OutputAuditError("rows must bind the exact frozen 24-row design")
    payload = canonicalize({
        "schema": SCHEMA,
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "scope": "Qwen-only visible-output retention and exact-evaluator audit; not a scientific replicate",
        "design": frozen_design(),
        "sourceCommit": source_commit,
        "producerSource": dict(source_identity),
        "startedAt": started_at,
        "model": {
            "name": MODEL_NAME,
            "revision": MODEL_REVISION,
            "weightsSha256": weights_sha256,
            "snapshotFiles": snapshot_files,
            "snapshotFilesDigest": digest(snapshot_files),
        },
        "modelManifestDigest": model_manifest_digest,
        "runtime": dict(runtime),
        "referenceReceipt": {
            "path": reference["path"],
            "receiptDigest": reference["receiptDigest"],
            "rawFileSha256": reference["rawFileSha256"],
        },
        "designRows": plan,
        "rows": rows,
        "summary": {
            "plannedRows": len(plan),
            "completedRows": sum(row.get("status") == "completed" for row in rows),
            "failedRows": sum(row.get("status") == "failed" for row in rows),
            "generationCalls": sum(int(row.get("generationCallCount", 0)) for row in rows),
            "associationExactMatches": sum(row.get("evaluatorReceipt", {}).get("matched") is True for row in rows if row.get("arm") == "association-cue"),
            "copyExactMatches": sum(row.get("evaluatorReceipt", {}).get("matched") is True for row in rows if row.get("arm") == "literal-copy"),
            "neutralExactMatches": sum(row.get("evaluatorReceipt", {}).get("matched") is True for row in rows if row.get("arm") == "neutral"),
            "reproducesPriorRawOutputRows": sum(row.get("reproducesPriorRawOutput") is True for row in rows),
            "thinkTagRedactedRows": sum(row.get("thinkTagRedacted") is True for row in rows),
        },
    })
    return {"receiptDigest": digest(payload), **payload}


def verify_artifact(value: Mapping[str, Any], *, check_source: bool = True) -> dict[str, Any]:
    if not isinstance(value, Mapping) or value.get("schema") != SCHEMA:
        raise OutputAuditError("unexpected output-audit receipt schema")
    if value.get("scientificUse") is not False or value.get("syntheticOnly") is not True or value.get("countsTowardScientificDenominator") is not False:
        raise OutputAuditError("receipt must remain synthetic-only and outside the scientific denominator")
    if value.get("model", {}).get("name") != MODEL_NAME or value.get("model", {}).get("revision") != MODEL_REVISION:
        raise OutputAuditError("receipt model identity differs from the fixed Qwen checkpoint")
    if value.get("designRows") != design_rows():
        raise OutputAuditError("receipt design differs from the frozen 24-row grid")
    if value.get("design") != frozen_design():
        raise OutputAuditError("receipt design policy differs from the frozen output-retention contract")
    model = value.get("model")
    files = model.get("snapshotFiles") if isinstance(model, Mapping) else None
    if not isinstance(files, list) or not files or model.get("snapshotFilesDigest") != digest(files):
        raise OutputAuditError("model snapshot file binding is invalid")
    if not is_digest(model.get("weightsSha256")):
        raise OutputAuditError("model weights digest is invalid")
    file_paths = []
    for item in files:
        if not isinstance(item, Mapping) or not isinstance(item.get("path"), str) or not is_digest(item.get("sha256")):
            raise OutputAuditError("model snapshot file records are malformed")
        if isinstance(item.get("bytes"), bool) or not isinstance(item.get("bytes"), int) or item["bytes"] < 0:
            raise OutputAuditError("model snapshot byte counts are malformed")
        file_paths.append(item["path"])
    if len(file_paths) != len(set(file_paths)) or "model.safetensors" not in file_paths:
        raise OutputAuditError("model snapshot file list is duplicated or lacks the weights")
    weights_record = next(item for item in files if item["path"] == "model.safetensors")
    if weights_record["sha256"] != model["weightsSha256"]:
        raise OutputAuditError("model weight digest differs from the snapshot file list")
    if not is_digest(value.get("modelManifestDigest")):
        raise OutputAuditError("model manifest digest is invalid")
    reference = value.get("referenceReceipt")
    if not isinstance(reference, Mapping) or not is_digest(reference.get("receiptDigest")) or not is_digest(reference.get("rawFileSha256")):
        raise OutputAuditError("reference receipt identity is invalid")
    source_identity = value.get("producerSource")
    if not isinstance(source_identity, Mapping) or not is_digest(source_identity.get("filesSha256")):
        raise OutputAuditError("producer source identity is invalid")
    source_files = source_identity.get("files")
    if not isinstance(source_files, list) or source_identity["filesSha256"] != digest(source_files):
        raise OutputAuditError("producer source digest does not bind its file records")
    commit = value.get("sourceCommit")
    if not isinstance(commit, str) or len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit):
        raise OutputAuditError("source commit must be a full lowercase Git object ID")
    runtime = value.get("runtime")
    if not isinstance(runtime, Mapping) or runtime.get("mlx") != mlx.PINNED_MLX_VERSION or runtime.get("mlxLm") != mlx.PINNED_MLX_LM_VERSION:
        raise OutputAuditError("runtime does not match the pinned MLX versions")
    rows = value.get("rows")
    plan = design_rows()
    if not isinstance(rows, list) or len(rows) != len(plan):
        raise OutputAuditError("receipt must retain one terminal row per planned cell")
    for spec, row in zip(plan, rows):
        if not isinstance(row, Mapping) or any(row.get(key) != expected for key, expected in spec.items()):
            raise OutputAuditError("row identity does not match the frozen design")
        if row.get("status") not in {"completed", "failed"}:
            raise OutputAuditError("row lacks a terminal state")
        call_count = row.get("generationCallCount")
        if isinstance(call_count, bool) or not isinstance(call_count, int) or call_count not in {0, 1}:
            raise OutputAuditError("row generation-call count is invalid")
        elapsed = row.get("elapsedSeconds")
        if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed) or elapsed < 0:
            raise OutputAuditError("row elapsed time is invalid")
        if row["status"] == "failed":
            failure = row.get("failure")
            if call_count not in {0, 1} or not isinstance(failure, Mapping) or not is_digest(failure.get("messageDigest")):
                raise OutputAuditError("failed row lacks a typed digest-bound failure")
            continue
        if call_count != 1 or row.get("failure") is not None:
            raise OutputAuditError("completed row has inconsistent generation accounting")
        if not isinstance(row.get("promptTokens"), int) or row["promptTokens"] < 1:
            raise OutputAuditError("completed row prompt-token count is invalid")
        if not isinstance(row.get("generatedTokenCount"), int) or row["generatedTokenCount"] < 1:
            raise OutputAuditError("completed row generated-token count is invalid")
        if not isinstance(row.get("finishReason"), str) or not row["finishReason"]:
            raise OutputAuditError("completed row finish reason is missing")
        if not isinstance(row.get("thinkTagRedacted"), bool):
            raise OutputAuditError("completed row think-redaction flag is missing")
        output = row.get("visibleOutput")
        if not isinstance(output, str) or "<think" in output.casefold():
            raise OutputAuditError("visible output is missing or still includes a think tag")
        if row.get("visibleOutputDigest") != digest({"visibleOutput": output}):
            raise OutputAuditError("visible output digest mismatch")
        if not is_digest(row.get("rawOutputDigest")):
            raise OutputAuditError("raw output digest is missing")
        evaluator = evaluate_receipt(expected=spec["target"], observed=output, target_id=spec["targetId"])
        if row.get("evaluatorReceipt") != evaluator:
            raise OutputAuditError("exact evaluator receipt does not replay")
        prior = row.get("priorReceiptRawOutputDigest")
        if not is_digest(prior) or row.get("reproducesPriorRawOutput") is not (prior == row["rawOutputDigest"]):
            raise OutputAuditError("prior-run comparison does not bind the raw output digest")
    summary = {
        "plannedRows": len(plan),
        "completedRows": sum(row.get("status") == "completed" for row in rows),
        "failedRows": sum(row.get("status") == "failed" for row in rows),
        "generationCalls": sum(int(row.get("generationCallCount", 0)) for row in rows),
        "associationExactMatches": sum(row.get("evaluatorReceipt", {}).get("matched") is True for row in rows if row.get("arm") == "association-cue"),
        "copyExactMatches": sum(row.get("evaluatorReceipt", {}).get("matched") is True for row in rows if row.get("arm") == "literal-copy"),
        "neutralExactMatches": sum(row.get("evaluatorReceipt", {}).get("matched") is True for row in rows if row.get("arm") == "neutral"),
        "reproducesPriorRawOutputRows": sum(row.get("reproducesPriorRawOutput") is True for row in rows),
        "thinkTagRedactedRows": sum(row.get("thinkTagRedacted") is True for row in rows),
    }
    if value.get("summary") != summary:
        raise OutputAuditError("summary differs from terminal rows")
    body = {key: item for key, item in value.items() if key != "receiptDigest"}
    if value.get("receiptDigest") != digest(body):
        raise OutputAuditError("self-excluding canonical receipt digest mismatch")
    if check_source and value.get("producerSource") != _source_identity(Path(__file__).resolve().parents[2]):
        raise OutputAuditError("producer source identity differs from current code")
    return {"valid": True, "receiptDigest": value["receiptDigest"], **summary}


def verify_path(path: Path, *, check_source: bool = True) -> dict[str, Any]:
    path = Path(path)
    value = json.loads(path.read_text(encoding="utf-8"))
    report = verify_artifact(value, check_source=check_source)
    raw_sha = digest_bytes(path.read_bytes())
    sidecar = path.with_suffix(path.suffix + ".sha256").read_text(encoding="ascii").strip()
    if raw_sha != sidecar:
        raise OutputAuditError("raw-file SHA-256 sidecar mismatch")
    reference = value["referenceReceipt"]
    reference_path = Path(reference["path"])
    if not reference_path.is_absolute():
        reference_path = Path(__file__).resolve().parents[2] / reference_path
    reference_value, reference_report = _reference_receipt(reference_path)
    if reference_value["receiptDigest"] != reference["receiptDigest"] or reference_report["rawFileSha256"] != reference["rawFileSha256"]:
        raise OutputAuditError("referenced association receipt digest differs from the output audit")
    reference_by_identity = reference_report["rows"]
    for row in value["rows"]:
        expected_reference = reference_by_identity[(row["targetId"], row["arm"])].get("rawOutputDigest")
        if row.get("priorReceiptRawOutputDigest") != expected_reference:
            raise OutputAuditError("row prior-output digest differs from the referenced receipt")
    return {**report, "rawFileSha256": raw_sha}


def write_receipt(value: Mapping[str, Any], path: Path) -> tuple[str, str]:
    verify_artifact(value)
    path = Path(path)
    sidecar = path.with_suffix(path.suffix + ".sha256")
    if path.exists() or sidecar.exists():
        raise OutputAuditError("refusing to overwrite an existing output-audit receipt")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    raw_sha = digest_bytes(raw.encode("utf-8"))
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_sidecar = sidecar.with_suffix(sidecar.suffix + ".tmp")
    try:
        temporary_path.write_text(raw, encoding="utf-8")
        temporary_sidecar.write_text(raw_sha + "\n", encoding="ascii")
        temporary_path.replace(path)
        temporary_sidecar.replace(sidecar)
    finally:
        temporary_path.unlink(missing_ok=True)
        temporary_sidecar.unlink(missing_ok=True)
    return str(value["receiptDigest"]), raw_sha


def run_live(*, output: Path, manifest_path: Path, reference_path: Path) -> dict[str, Any]:
    if Path(output).exists() or Path(output).with_suffix(Path(output).suffix + ".sha256").exists():
        raise OutputAuditError("output path already exists; receipts are immutable")
    repository_root = Path.cwd().resolve(strict=True)
    reference_path = reference_path.resolve(strict=True)
    if not reference_path.is_relative_to(repository_root):
        raise OutputAuditError("reference receipt must be inside the repository for a portable artifact")
    reference_value, reference_meta = _reference_receipt(reference_path)
    reference_meta["path"] = reference_path.relative_to(repository_root).as_posix()
    model_path, manifest_digest = validate_manifest(manifest_path)
    mx_module, mlx_lm_module = mlx.require_pinned_runtime()
    from mlx_lm.sample_utils import make_sampler

    snapshot_files = mlx.snapshot_files(model_path)
    model, tokenizer = mlx_lm_module.load(str(model_path))
    sampler = make_sampler(temp=TEMPERATURE)
    by_identity = {(row["targetId"], row["arm"]): row for row in reference_value["rows"]}
    rows = [
        make_row(
            spec=spec,
            tokenizer=tokenizer,
            model=model,
            mlx_lm=mlx_lm_module,
            sampler=sampler,
            reference_row=by_identity[(spec["targetId"], spec["arm"])],
        )
        for spec in design_rows()
    ]
    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    runtime = {
        "mlx": importlib.metadata.version("mlx"),
        "mlxLm": importlib.metadata.version("mlx-lm"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "executionMode": "local greedy generation, visible-output retention, and exact replay",
    }
    if runtime["mlx"] != mlx.PINNED_MLX_VERSION or runtime["mlxLm"] != mlx.PINNED_MLX_LM_VERSION:
        raise OutputAuditError("runtime version changed after pinned-runtime import")
    receipt = build_receipt(
        rows=rows,
        weights_sha256=_file_sha256(model_path / "model.safetensors"),
        snapshot_files=snapshot_files,
        model_manifest_digest=manifest_digest,
        reference={**reference_meta, "receiptDigest": reference_value["receiptDigest"]},
        source_commit=source_commit,
        source_identity=_source_identity(Path.cwd()),
        runtime=runtime,
        started_at=dt.datetime.now(dt.timezone.utc).isoformat(),
    )
    canonical_sha, raw_sha = write_receipt(receipt, output)
    return {"path": str(output), "receiptDigest": canonical_sha, "rawFileSha256": raw_sha, "summary": receipt["summary"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run")
    run.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    run.add_argument("--reference", type=Path, default=REFERENCE_PATH)
    run.add_argument("--output", type=Path, required=True)
    verify = subparsers.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--no-check-source", action="store_true")
    args = parser.parse_args()
    if args.command == "verify":
        print(json.dumps(verify_path(args.receipt, check_source=not args.no_check_source), sort_keys=True))
    else:
        print(json.dumps(run_live(output=args.output, manifest_path=args.manifest, reference_path=args.reference), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised as a script
    raise SystemExit(main())
