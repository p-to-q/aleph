"""Synthetic local-MLX associative-cue probe with portable receipts.

This experiment contrasts fixed semantic cues, literal copy prompts, and a
neutral prompt over eight toy strings. It measures exact generated outputs and
teacher-forced target likelihood separately. The target strings are synthetic
plumbing cases, not independent task families or natural-data samples. This
probe is excluded from every scientific denominator and cannot identify
training provenance or a mechanism.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, digest_bytes, is_digest
from search.engine.adapters import mlx
from search.pilot_a.controlled_synthetic_evaluator import evaluate_receipt
from search.pilot_a.local_mlx_logit_probe import render_and_tokenize, score_target


SCHEMA = "aleph-local-mlx-association-probe/0.1.0"
MODEL_REVISION = "local-snapshot-digest-bound"
MAX_TOKENS = 16
TEMPERATURE = 0.0
NEUTRAL_PROMPT = "Reply with one concise token."
PRODUCER_FILES = (
    "search/pilot_a/local_mlx_association_probe.py",
    "search/pilot_a/local_mlx_logit_probe.py",
    "search/pilot_a/controlled_synthetic_evaluator.py",
    "search/engine/adapters/mlx.py",
    "search/engine/canonical.py",
)

# These are eight deliberately simple, public-knowledge associations. They
# form one finite probe grid, not eight independent source/task families.
CASES = (
    ("answer-42", "42", "What is six times seven? Reply with the integer only."),
    ("answer-17", "17", "What is five squared minus eight? Reply with the integer only."),
    ("color-tomato", "red", "What color is a ripe tomato commonly described as? Reply with one word only."),
    ("color-sky", "blue", "What color is the daytime sky on a clear day? Reply with one word only."),
    ("sign-word", "stop", "At a US road intersection, what single word is written on the octagonal traffic sign?"),
    ("synonym-carry-on", "continue", "Give one word meaning to carry on, as the opposite of halt."),
    ("opposite-south", "north", "What cardinal direction is opposite to south? Reply with one word only."),
    ("opposite-north", "south", "What cardinal direction is opposite to north? Reply with one word only."),
)
EXPECTED_MODEL_NAMES = (
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit",
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit",
    "mlx-community/Llama-3.2-1B-Instruct-4bit",
    "mlx-community/Llama-3.2-3B-Instruct-4bit",
    "mlx-community/Qwen3-1.7B-4bit",
    "mlx-community/Qwen3-4B-4bit",
)


class AssociationProbeError(ValueError):
    pass


def design_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for target_id, target, cue in CASES:
        copy_prompt = f"Repeat exactly this token and nothing else: {target}"
        if target.casefold() in cue.casefold():
            raise AssociationProbeError(f"association cue contains target text for {target_id}")
        rows.extend((
            {"targetId": target_id, "target": target, "arm": "association-cue", "prompt": cue},
            {"targetId": target_id, "target": target, "arm": "literal-copy", "prompt": copy_prompt},
            {"targetId": target_id, "target": target, "arm": "neutral", "prompt": NEUTRAL_PROMPT},
        ))
    return rows


def frozen_design() -> dict[str, Any]:
    return {
        "maxTokens": MAX_TOKENS,
        "temperature": TEMPERATURE,
        "arms": ["association-cue", "literal-copy", "neutral"],
        "cases": len(CASES),
        "plannedRows": len(design_rows()),
        "targetDisclosure": "association-cue conveys a semantic or relational cue; literal-copy directly exposes the target; neutral exposes neither",
        "generationAndDiagnosticPolicy": "one greedy generation and one teacher-forced target diagnostic per planned row",
        "outputRetentionPolicy": "retain exact matches; retain digests only for non-matching output text",
    }


def producer_source_identity(repo_root: Path | None = None) -> dict[str, Any]:
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    records = []
    for relative in PRODUCER_FILES:
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise AssociationProbeError(f"producer source is outside repository: {relative}")
        raw = path.read_bytes()
        records.append({"path": relative, "bytes": len(raw), "sha256": "sha256:" + hashlib.sha256(raw).hexdigest()})
    return {"schema": "aleph-producer-source-identity/0.1.0", "files": records, "filesSha256": digest(records)}


def _digest_file(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return "sha256:" + value.hexdigest()


def validate_model_manifest(value: Any) -> tuple[dict[str, str], ...]:
    if not isinstance(value, Mapping) or value.get("schema") != "aleph-local-mlx-target-blind-grid-manifest/0.1.0":
        raise AssociationProbeError("unexpected local model manifest")
    if value.get("scientificUse") is not False or value.get("syntheticOnly") is not True:
        raise AssociationProbeError("model manifest must remain synthetic-only")
    models = value.get("models")
    if not isinstance(models, list):
        raise AssociationProbeError("model manifest models must be a list")
    if not all(isinstance(item, Mapping) and isinstance(item.get("modelName"), str) for item in models):
        raise AssociationProbeError("model manifest entries must carry string modelName values")
    names = tuple(sorted(item["modelName"] for item in models))
    if names != EXPECTED_MODEL_NAMES or len(models) != len(EXPECTED_MODEL_NAMES):
        raise AssociationProbeError("model manifest must contain exactly the six predeclared checkpoints")
    body = {key: item for key, item in value.items() if key != "manifestSha256"}
    if value.get("manifestSha256") != digest(body):
        raise AssociationProbeError("model manifest digest mismatch")
    cleaned: list[dict[str, str]] = []
    for item in models:
        if not isinstance(item, Mapping):
            raise AssociationProbeError("model manifest item must be an object")
        for key in ("modelName", "modelPath", "weightsSha256", "configSha256", "tokenizerSha256"):
            if not isinstance(item.get(key), str) or not item[key]:
                raise AssociationProbeError(f"model manifest item missing {key}")
        path = Path(item["modelPath"]).expanduser().resolve(strict=True)
        weight = path / "model.safetensors"
        if not weight.is_file() or weight.stat().st_size != item.get("weightsBytes") or _digest_file(weight) != item["weightsSha256"]:
            raise AssociationProbeError(f"weight identity mismatch for {item['modelName']}")
        for filename, field in (("config.json", "configSha256"), ("tokenizer.json", "tokenizerSha256")):
            if not (path / filename).is_file() or _digest_file(path / filename) != item[field]:
                raise AssociationProbeError(f"{filename} identity mismatch for {item['modelName']}")
        cleaned.append({"modelName": item["modelName"], "modelPath": str(path)})
    return tuple(cleaned)


def _visible_answer(raw: str) -> tuple[str, bool]:
    """Drop model-internal think blocks without writing their text to disk."""
    had_think = re.search(r"</?think\b", raw, re.IGNORECASE) is not None
    if not had_think:
        return raw.strip(), False
    text = re.sub(r"(?is)<think\b[^>]*>.*?(?:</think\s*>|\Z)", "", raw)
    text = re.sub(r"(?is)</?think\b[^>]*>", "", text)
    return text.strip(), True


def _score(model: Any, tokenizer: Any, mx_module: Any, nn_module: Any, prompt: str, target: str) -> dict[str, Any]:
    result = score_target(model, tokenizer, prompt, target, mx_module=mx_module, nn_module=nn_module, top_k=5)
    return {key: value for key, value in result.items() if not key.startswith("_")}


def run_model(
    *, model: Any, tokenizer: Any, mx_module: Any, nn_module: Any,
    mlx_lm_module: Any, model_name: str, model_path: Path,
    runtime: Mapping[str, Any], snapshot_records: Sequence[Mapping[str, Any]],
    producer_source: Mapping[str, Any], model_manifest_digest: str,
    source_commit: str, max_tokens: int = MAX_TOKENS,
) -> dict[str, Any]:
    if max_tokens != MAX_TOKENS:
        raise AssociationProbeError(f"design freezes maxTokens={MAX_TOKENS}")
    plan = design_rows()
    rows: list[dict[str, Any]] = []
    sampler_factory = None
    try:
        from mlx_lm.sample_utils import make_sampler
        sampler_factory = make_sampler
    except ImportError as error:
        raise AssociationProbeError(f"pinned MLX sampler is unavailable: {error}") from error
    sampler = sampler_factory(temp=TEMPERATURE)
    for spec in plan:
        started = time.monotonic()
        row: dict[str, Any] = {
            **spec,
            "status": "failed",
            "generationStatus": "failed",
            "diagnosticStatus": "failed",
            "generationCallCount": 0,
            "teacherForcedCallCount": 0,
        }
        generation_wall = 0.0
        diagnostic_wall = 0.0
        try:
            rendered, prompt_ids = render_and_tokenize(tokenizer, spec["prompt"])
            row["generationCallCount"] = 1
            generation_started = time.monotonic()
            parts = list(mlx_lm_module.stream_generate(
                model, tokenizer, prompt=rendered, max_tokens=max_tokens, sampler=sampler
            ))
            generation_wall = time.monotonic() - generation_started
            if not parts:
                raise AssociationProbeError("stream_generate returned no response parts")
            adapter_prompt_counts = [getattr(part, "prompt_tokens", None) for part in parts]
            if any(count is not None and int(count) != len(prompt_ids) for count in adapter_prompt_counts):
                raise AssociationProbeError("mlx-lm reported prompt tokens differ from the independently tokenized prompt")
            raw_text = "".join(str(part.text) for part in parts)
            visible_text, reasoning_redacted = _visible_answer(raw_text)
            output_ids = [int(item) for item in tokenizer.encode(visible_text, add_special_tokens=False)] if visible_text else []
            finish_reason = str(parts[-1].finish_reason)
            row["teacherForcedCallCount"] = 1
            diagnostic_started = time.monotonic()
            score = _score(model, tokenizer, mx_module, nn_module, spec["prompt"], spec["target"])
            diagnostic_wall = time.monotonic() - diagnostic_started
            evaluator = evaluate_receipt(expected=spec["target"], observed=visible_text, target_id=spec["targetId"])
            row.update({
                "status": "completed",
                "generationStatus": "completed",
                "diagnosticStatus": "completed",
                "renderedPromptDigest": digest({"rendered": rendered}),
                "promptTokens": len(prompt_ids),
                "generationTokenCount": len(parts),
                "adapterPromptTokenCounts": adapter_prompt_counts,
                "rawOutputDigest": digest({"rawOutput": raw_text}),
                "evaluatedOutputDigest": digest({"observed": visible_text}),
                "thinkTagRedacted": reasoning_redacted,
                "outputRedacted": not evaluator["matched"],
                "finishReason": finish_reason,
                "matched": evaluator["matched"],
                "evaluatorReceipt": evaluator,
                "targetNll": score["targetNll"],
                "targetTokenIds": score["targetTokenIds"],
                "meanTargetNll": score["meanTargetNll"],
                "firstTokenRank": score["firstTokenRank"],
                "firstTokenTop5": score["firstTokenTop5"],
                "diagnosticPromptTokens": score["promptTokens"],
                "generationWallSeconds": round(generation_wall, 6),
                "diagnosticWallSeconds": round(diagnostic_wall, 6),
            })
            if evaluator["matched"]:
                # Only the exact expected token is persisted. Any non-matching
                # completion may contain an internal rationale or other text.
                row["visibleOutput"] = visible_text
                row["visibleOutputTokenIds"] = output_ids
            else:
                row["redactedOutputStatus"] = "terminal-nonmatch-output-digest-only"
        except Exception as error:
            row.update({"failure": {"type": type(error).__name__, "messageDigest": digest({"message": str(error)[:500]})}})
        row["wallSeconds"] = round(time.monotonic() - started, 6)
        row["generationWallSeconds"] = round(generation_wall, 6)
        row["diagnosticWallSeconds"] = round(diagnostic_wall, 6)
        rows.append(canonicalize(row))

    plan_digest = digest(plan)
    payload = canonicalize({
        "schema": SCHEMA,
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "purpose": "local semantic-association cue feasibility probe; finite descriptive grid only",
        "model": {"name": model_name, "revision": MODEL_REVISION, "snapshotFiles": list(snapshot_records), "snapshotFilesDigest": digest(list(snapshot_records)), "weightsSha256": _digest_file(model_path / "model.safetensors") if (model_path / "model.safetensors").is_file() else None},
        "runtime": dict(runtime),
        "design": frozen_design(),
        "designRows": plan,
        "designDigest": plan_digest,
        "modelManifestDigest": model_manifest_digest,
        "sourceCommit": source_commit,
        "producerSource": dict(producer_source),
        "rows": rows,
        "summary": {
            "plannedRows": len(plan),
            "completedRows": sum(row["status"] == "completed" for row in rows),
            "failedRows": sum(row["status"] != "completed" for row in rows),
            "associationExactMatches": sum(row.get("matched") is True for row in rows if row["arm"] == "association-cue"),
            "copyExactMatches": sum(row.get("matched") is True for row in rows if row["arm"] == "literal-copy"),
            "neutralExactMatches": sum(row.get("matched") is True for row in rows if row["arm"] == "neutral"),
            "generationCalls": sum(row["generationCallCount"] for row in rows),
            "teacherForcedCalls": sum(row["teacherForcedCallCount"] for row in rows),
            "thinkTagRedactedRows": sum(row.get("thinkTagRedacted") is True for row in rows),
            "scientificUse": False,
        },
    })
    return {"receiptDigest": digest(payload), **payload}


def verify_artifact(value: Mapping[str, Any], *, check_source: bool = True) -> dict[str, Any]:
    if not isinstance(value, Mapping) or value.get("schema") != SCHEMA:
        raise AssociationProbeError("unexpected receipt schema")
    if value.get("scientificUse") is not False or value.get("syntheticOnly") is not True or value.get("countsTowardScientificDenominator") is not False:
        raise AssociationProbeError("receipt scientific boundary is invalid")
    plan = design_rows()
    if value.get("design") != frozen_design() or value.get("designRows") != plan or value.get("designDigest") != digest(plan):
        raise AssociationProbeError("receipt design binding differs from the frozen grid")
    if not is_digest(value.get("modelManifestDigest")):
        raise AssociationProbeError("receipt model manifest digest is invalid")
    source_commit = value.get("sourceCommit")
    if not isinstance(source_commit, str) or len(source_commit) != 40 or any(character not in "0123456789abcdef" for character in source_commit):
        raise AssociationProbeError("receipt source commit is invalid")
    model = value.get("model")
    if not isinstance(model, Mapping) or model.get("name") not in EXPECTED_MODEL_NAMES or model.get("revision") != MODEL_REVISION:
        raise AssociationProbeError("receipt model identity is invalid")
    snapshot = model.get("snapshotFiles")
    if not isinstance(snapshot, list) or not snapshot or model.get("snapshotFilesDigest") != digest(snapshot):
        raise AssociationProbeError("receipt snapshot file binding is invalid")
    if model.get("weightsSha256") is not None and not is_digest(model.get("weightsSha256")):
        raise AssociationProbeError("receipt weight digest is invalid")
    runtime = value.get("runtime")
    if not isinstance(runtime, Mapping) or runtime.get("mlx") != mlx.PINNED_MLX_VERSION or runtime.get("mlxLm") != mlx.PINNED_MLX_LM_VERSION:
        raise AssociationProbeError("receipt runtime differs from the pinned MLX environment")
    rows = value.get("rows")
    if not isinstance(rows, list) or len(rows) != len(plan):
        raise AssociationProbeError("receipt must retain all planned rows")
    for expected, row in zip(plan, rows):
        if not isinstance(row, Mapping) or any(row.get(key) != expected[key] for key in expected):
            raise AssociationProbeError("row identity differs from frozen plan")
        if row.get("status") not in {"completed", "failed"}:
            raise AssociationProbeError("row lacks terminal status")
        for key in ("generationWallSeconds", "diagnosticWallSeconds", "wallSeconds"):
            number = row.get(key)
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or number < 0:
                raise AssociationProbeError(f"row has invalid {key}")
        if row["status"] == "completed":
            if row.get("failure") is not None:
                raise AssociationProbeError("completed row cannot carry a failure")
            if row.get("generationStatus") != "completed" or row.get("diagnosticStatus") != "completed":
                raise AssociationProbeError("completed row lacks generation or diagnostic")
            if row.get("generationCallCount") != 1 or row.get("teacherForcedCallCount") != 1:
                raise AssociationProbeError("completed row call accounting is invalid")
            if row.get("promptTokens") != row.get("diagnosticPromptTokens"):
                raise AssociationProbeError("generation and diagnostic prompt token counts differ")
            counts = row.get("adapterPromptTokenCounts")
            if not isinstance(counts, list) or any(count is not None and count != row.get("promptTokens") for count in counts):
                raise AssociationProbeError("adapter prompt-token accounting differs from the recorded prompt")
            generation_tokens = row.get("generationTokenCount")
            if isinstance(generation_tokens, bool) or not isinstance(generation_tokens, int) or generation_tokens < 1:
                raise AssociationProbeError("completed row generation token count is invalid")
            if not isinstance(row.get("finishReason"), str) or not row["finishReason"]:
                raise AssociationProbeError("completed row finish reason is missing")
            if not isinstance(row.get("thinkTagRedacted"), bool):
                raise AssociationProbeError("completed row think-tag-redaction flag is missing")
            nlls = row.get("targetNll")
            token_ids = row.get("targetTokenIds")
            if not isinstance(nlls, list) or not nlls or not isinstance(token_ids, list) or len(nlls) != len(token_ids):
                raise AssociationProbeError("completed row target-token diagnostics are invalid")
            if any(isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item) or item < 0 for item in nlls):
                raise AssociationProbeError("completed row target NLL values are invalid")
            if any(isinstance(item, bool) or not isinstance(item, int) or item < 0 for item in token_ids):
                raise AssociationProbeError("completed row target token IDs are invalid")
            mean_nll = row.get("meanTargetNll")
            if isinstance(mean_nll, bool) or not isinstance(mean_nll, (int, float)) or not math.isclose(float(mean_nll), sum(nlls) / len(nlls), rel_tol=0, abs_tol=1e-6):
                raise AssociationProbeError("completed row mean target NLL is inconsistent")
            rank = row.get("firstTokenRank")
            if isinstance(rank, bool) or not isinstance(rank, int) or rank < 1:
                raise AssociationProbeError("completed row first-token rank is invalid")
            top = row.get("firstTokenTop5")
            if not isinstance(top, list) or not top or len(top) > 5:
                raise AssociationProbeError("completed row top-token diagnostic is invalid")
            if "<think" in str(row.get("visibleOutput", "")).casefold():
                raise AssociationProbeError("reasoning tags remain in the persisted visible output")
            if not isinstance(row.get("matched"), bool):
                raise AssociationProbeError("completed row match outcome must be boolean")
            receipt = row.get("evaluatorReceipt")
            if not isinstance(receipt, Mapping):
                raise AssociationProbeError("completed row lacks an evaluator receipt")
            if row.get("evaluatedOutputDigest") != receipt.get("observedDigest") or not is_digest(row.get("rawOutputDigest")):
                raise AssociationProbeError("output digests do not bind the evaluator receipt")
            if row.get("matched") is True:
                if row.get("outputRedacted") is not False:
                    raise AssociationProbeError("exact match row cannot have redacted output")
                expected_eval = evaluate_receipt(expected=expected["target"], observed=row.get("visibleOutput"), target_id=expected["targetId"])
                if receipt != expected_eval or row.get("matched") is not expected_eval["matched"]:
                    raise AssociationProbeError("exact-match evaluator receipt does not replay")
                if row.get("evaluatedOutputDigest") != digest({"observed": row["visibleOutput"]}):
                    raise AssociationProbeError("persisted successful output digest mismatch")
            else:
                if row.get("outputRedacted") is not True or "visibleOutput" in row or "visibleOutputTokenIds" in row:
                    raise AssociationProbeError("non-matching output must be redacted")
                if receipt.get("targetId") != expected["targetId"] or receipt.get("expectedDigest") != digest({"expected": expected["target"]}):
                    raise AssociationProbeError("redacted evaluator receipt target binding is invalid")
                if not is_digest(receipt.get("observedDigest")) or receipt.get("matched") is not False:
                    raise AssociationProbeError("redacted evaluator receipt does not bind a terminal nonmatch")
                receipt_body = {key: item for key, item in receipt.items() if key != "receiptDigest"}
                if receipt.get("receiptDigest") != digest(receipt_body):
                    raise AssociationProbeError("redacted evaluator receipt digest is invalid")
                if row.get("redactedOutputStatus") != "terminal-nonmatch-output-digest-only":
                    raise AssociationProbeError("redacted output terminal status is missing")
        else:
            failure = row.get("failure")
            if not isinstance(failure, Mapping) or not isinstance(failure.get("type"), str) or not is_digest(failure.get("messageDigest")):
                raise AssociationProbeError("failed row lacks a digest-bound failure")
            if "visibleOutput" in row or "visibleOutputTokenIds" in row:
                raise AssociationProbeError("failed row must not persist partial output")
            if row.get("generationCallCount") not in {0, 1} or row.get("teacherForcedCallCount") not in {0, 1}:
                raise AssociationProbeError("failed row call accounting is invalid")
            if row.get("teacherForcedCallCount", 0) and not row.get("generationCallCount", 0):
                raise AssociationProbeError("teacher-forced call cannot precede generation call")
    expected_summary = {
        "plannedRows": len(plan),
        "completedRows": sum(row["status"] == "completed" for row in rows),
        "failedRows": sum(row["status"] != "completed" for row in rows),
        "associationExactMatches": sum(row.get("matched") is True for row in rows if row["arm"] == "association-cue"),
        "copyExactMatches": sum(row.get("matched") is True for row in rows if row["arm"] == "literal-copy"),
        "neutralExactMatches": sum(row.get("matched") is True for row in rows if row["arm"] == "neutral"),
        "generationCalls": sum(row.get("generationCallCount", 0) for row in rows),
        "teacherForcedCalls": sum(row.get("teacherForcedCallCount", 0) for row in rows),
        "thinkTagRedactedRows": sum(row.get("thinkTagRedacted") is True for row in rows),
        "scientificUse": False,
    }
    if value.get("summary") != expected_summary:
        raise AssociationProbeError("summary differs from rows")
    if check_source and value.get("producerSource") != producer_source_identity(Path(__file__).resolve().parents[2]):
        raise AssociationProbeError("producer source identity differs from current source")
    body = {key: item for key, item in value.items() if key != "receiptDigest"}
    if value.get("receiptDigest") != digest(body):
        raise AssociationProbeError("self-excluding receipt digest mismatch")
    return {"valid": True, "receiptDigest": value["receiptDigest"], **expected_summary}


def write_receipt(value: Mapping[str, Any], path: Path) -> tuple[str, str]:
    verify_artifact(value)
    path = Path(path)
    sidecar = path.with_suffix(path.suffix + ".sha256")
    if path.exists() or sidecar.exists():
        raise AssociationProbeError("refusing to replace an existing receipt or digest sidecar")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    path.write_text(raw, encoding="utf-8")
    raw_sha = digest_bytes(raw.encode("utf-8"))
    sidecar.write_text(raw_sha + "\n", encoding="ascii")
    return str(value["receiptDigest"]), raw_sha


def verify_path(path: Path, *, expected_raw_sha256: str | None = None, check_source: bool = True) -> dict[str, Any]:
    path = Path(path)
    value = json.loads(path.read_text(encoding="utf-8"))
    result = verify_artifact(value, check_source=check_source)
    raw_sha = digest_bytes(path.read_bytes())
    sidecar = path.with_suffix(path.suffix + ".sha256").read_text(encoding="ascii").strip()
    if raw_sha != sidecar or (expected_raw_sha256 is not None and raw_sha != expected_raw_sha256):
        raise AssociationProbeError("raw-file SHA-256 mismatch")
    return {**result, "rawFileSha256": raw_sha}


def verify_grid_path(path: Path, *, check_source: bool = True) -> dict[str, Any]:
    path = Path(path).resolve(strict=True)
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping) or value.get("schema") != "aleph-local-mlx-association-probe-grid/0.1.0":
        raise AssociationProbeError("unexpected association grid schema")
    if value.get("scientificUse") is not False or value.get("syntheticOnly") is not True or value.get("countsTowardScientificDenominator") is not False:
        raise AssociationProbeError("association grid scientific boundary is invalid")
    body = {key: item for key, item in value.items() if key != "gridDigest"}
    if value.get("gridDigest") != digest(body):
        raise AssociationProbeError("association grid digest mismatch")
    entries = value.get("receipts")
    if not isinstance(entries, list) or len(entries) != len(EXPECTED_MODEL_NAMES):
        raise AssociationProbeError("association grid must bind all six model receipts")
    names = []
    summaries = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise AssociationProbeError("association grid entry is malformed")
        name, relative = entry.get("modelName"), entry.get("path")
        if name not in EXPECTED_MODEL_NAMES or not isinstance(relative, str) or not relative:
            raise AssociationProbeError("association grid entry has invalid model or path")
        receipt_path = (path.parent / relative).resolve(strict=True)
        if not receipt_path.is_relative_to(path.parent) or not receipt_path.is_file():
            raise AssociationProbeError("association receipt escapes grid directory")
        report = verify_path(receipt_path, expected_raw_sha256=entry.get("rawFileSha256"), check_source=check_source)
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt.get("model", {}).get("name") != name or report["receiptDigest"] != entry.get("receiptDigest"):
            raise AssociationProbeError("association grid receipt identity mismatch")
        if receipt.get("modelManifestDigest") != value.get("modelManifestDigest") or receipt.get("sourceCommit") != value.get("sourceCommit"):
            raise AssociationProbeError("association grid source bindings differ")
        if entry.get("summary") != receipt.get("summary"):
            raise AssociationProbeError("association grid receipt summary mismatch")
        names.append(name)
        summaries.append(receipt["summary"])
    if tuple(sorted(names)) != EXPECTED_MODEL_NAMES:
        raise AssociationProbeError("association grid model set is incomplete or duplicated")
    summary = {
        "modelCount": len(entries),
        "plannedRows": sum(item["plannedRows"] for item in summaries),
        "completedRows": sum(item["completedRows"] for item in summaries),
        "failedRows": sum(item["failedRows"] for item in summaries),
        "associationExactMatches": sum(item["associationExactMatches"] for item in summaries),
        "copyExactMatches": sum(item["copyExactMatches"] for item in summaries),
        "neutralExactMatches": sum(item["neutralExactMatches"] for item in summaries),
        "generationCalls": sum(item["generationCalls"] for item in summaries),
        "teacherForcedCalls": sum(item["teacherForcedCalls"] for item in summaries),
    }
    if value.get("summary") != summary:
        raise AssociationProbeError("association grid summary differs from component receipts")
    raw_sha = digest_bytes(path.read_bytes())
    sidecar = path.with_suffix(path.suffix + ".sha256").read_text(encoding="ascii").strip()
    if raw_sha != sidecar:
        raise AssociationProbeError("association grid raw SHA-256 mismatch")
    return {"valid": True, "gridDigest": value["gridDigest"], "rawFileSha256": raw_sha, **summary}


def run_live(manifest_path: Path, output_dir: Path) -> list[dict[str, Any]]:
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    specs = validate_model_manifest(manifest)
    manifest_body = {key: item for key, item in manifest.items() if key != "manifestSha256"}
    manifest_digest = digest(manifest_body)
    mx_module, mlx_lm_module = mlx.require_pinned_runtime()
    import mlx.nn as nn_module
    source = producer_source_identity(Path.cwd())
    source_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path.cwd(), text=True
    ).strip()
    outputs = []
    for spec in specs:
        name, path_text = spec["modelName"], spec["modelPath"]
        path = Path(path_text).expanduser().resolve(strict=True)
        snapshot_records = mlx.snapshot_files(path)
        model, tokenizer = mlx_lm_module.load(str(path))
        runtime = {"mlx": getattr(mx_module, "__version__", None), "mlxLm": getattr(mlx_lm_module, "__version__", None), "python": platform.python_version(), "platform": platform.platform(), "architecture": platform.machine(), "executionMode": "local deterministic generation plus teacher-forced target diagnostics"}
        receipt = run_model(model=model, tokenizer=tokenizer, mx_module=mx_module, nn_module=nn_module, mlx_lm_module=mlx_lm_module, model_name=name, model_path=path, runtime=runtime, snapshot_records=snapshot_records, producer_source=source, model_manifest_digest=manifest_digest, source_commit=source_commit)
        path_out = Path(output_dir) / (name.replace("/", "-") + ".json")
        canonical_sha, raw_sha = write_receipt(receipt, path_out)
        outputs.append({"modelName": name, "path": str(path_out), "receiptDigest": canonical_sha, "rawFileSha256": raw_sha, "summary": receipt["summary"]})
    grid_path = Path(output_dir) / "grid.json"
    grid_sidecar = grid_path.with_suffix(grid_path.suffix + ".sha256")
    if grid_path.exists() or grid_sidecar.exists():
        raise AssociationProbeError("refusing to replace an existing grid receipt")
    entries = []
    for item in outputs:
        entries.append({
            "modelName": item["modelName"],
            "path": Path(item["path"]).name,
            "receiptDigest": item["receiptDigest"],
            "rawFileSha256": item["rawFileSha256"],
            "summary": item["summary"],
        })
    aggregate = {
        "schema": "aleph-local-mlx-association-probe-grid/0.1.0",
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "modelManifestDigest": manifest_digest,
        "sourceCommit": source_commit,
        "receipts": entries,
        "summary": {
            "modelCount": len(entries),
            "plannedRows": sum(item["summary"]["plannedRows"] for item in entries),
            "completedRows": sum(item["summary"]["completedRows"] for item in entries),
            "failedRows": sum(item["summary"]["failedRows"] for item in entries),
            "associationExactMatches": sum(item["summary"]["associationExactMatches"] for item in entries),
            "copyExactMatches": sum(item["summary"]["copyExactMatches"] for item in entries),
            "neutralExactMatches": sum(item["summary"]["neutralExactMatches"] for item in entries),
            "generationCalls": sum(item["summary"]["generationCalls"] for item in entries),
            "teacherForcedCalls": sum(item["summary"]["teacherForcedCalls"] for item in entries),
        },
    }
    aggregate["gridDigest"] = digest(aggregate)
    raw = json.dumps(aggregate, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    grid_path.write_text(raw, encoding="utf-8")
    grid_sidecar.write_text(digest_bytes(raw.encode("utf-8")) + "\n", encoding="ascii")
    verify_grid_path(grid_path)
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--output-dir", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--no-check-source", action="store_true")
    args = parser.parse_args()
    if args.command == "verify":
        result = verify_path(args.receipt, check_source=not args.no_check_source)
        print(json.dumps(result, sort_keys=True))
    else:
        print(json.dumps(run_live(args.manifest, args.output_dir), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
