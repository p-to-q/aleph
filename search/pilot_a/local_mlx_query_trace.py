"""Synthetic-only query-trace receipt for a pinned local MLX checkpoint.

The trace preserves a compact, predeclared subset of teacher-forced next-token
information. It records token IDs, top-k next-token log-probabilities and ranks,
plus typed failures. It never stores hidden states or chain-of-thought and is
excluded from every scientific denominator.
"""
from __future__ import annotations

import argparse
import datetime as _datetime
import hashlib
import json
import platform
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest
from search.pilot_a.local_mlx_logit_probe import (
    DEFAULT_TARGETS,
    _model_file_identity,
    score_target,
)
from search.pilot_a.local_mlx_target_blind_control import (
    CONTROL_SOURCE_FILES,
    GENERIC_CANDIDATE_PROMPTS,
    producer_source_identity,
)

QUERY_TRACE_SCHEMA = "aleph-local-mlx-query-trace/0.1.0"
QUERY_TRACE_SOURCE_FILES = CONTROL_SOURCE_FILES + ("search/pilot_a/local_mlx_query_trace.py",)


class QueryTraceError(ValueError):
    pass


def _row_failure(*, prompt: str, target: str, error: Exception) -> dict[str, Any]:
    return {
        "candidatePrompt": prompt,
        "target": target,
        "promptTargetVisibility": "target-blind",
        "status": "failed",
        "failure": {"type": type(error).__name__, "message": str(error)[:400]},
    }


def build_receipt(
    *,
    model_name: str,
    model_path: str,
    model_file_sha256: str,
    model_file_bytes: int,
    snapshot_digest: str | None,
    runtime: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    prompts: Sequence[str],
    targets: Sequence[str],
    producer_source: Mapping[str, Any],
    created_at: str | None = None,
    platform_name: str | None = None,
    python_version: str | None = None,
) -> dict[str, Any]:
    clean_rows = [canonicalize(dict(row)) for row in rows]
    payload = canonicalize({
        "schema": QUERY_TRACE_SCHEMA,
        "createdAt": created_at or _datetime.datetime.now(_datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "scope": "predeclared target-blind query trace; mechanism-hypothesis plumbing only",
        "model": {
            "name": str(model_name),
            "path": str(model_path),
            "fileBytes": int(model_file_bytes),
            "fileSha256": str(model_file_sha256),
            "snapshotDigest": snapshot_digest,
        },
        "runtime": canonicalize(dict(runtime)),
        "platform": platform_name or platform.platform(),
        "python": python_version or platform.python_version(),
        "producerSource": canonicalize(dict(producer_source)),
        "design": {
            "promptCount": len(prompts),
            "targetCount": len(targets),
            "rowCount": len(clean_rows),
            "topK": 5,
            "promptTargetVisibility": "target-blind",
            "targetVisible": False,
            "retention": "token IDs, first-token top-k log-probs/ranks, target NLL, failures; no hidden states",
        },
        "rows": clean_rows,
        "summary": {
            "rows": len(clean_rows),
            "completed": sum(row.get("status") == "completed" for row in clean_rows),
            "failed": sum(row.get("status") == "failed" for row in clean_rows),
            "firstTokenTop1": sum(row.get("firstTokenRank") == 1 for row in clean_rows if row.get("status") == "completed"),
        },
    })
    return {"receiptSha256": digest(payload), **payload}


def run_query_trace(
    *, model: Any, tokenizer: Any, mx_module: Any, nn_module: Any,
    model_name: str, model_path: str, model_file_sha256: str, model_file_bytes: int,
    snapshot_digest: str | None, runtime: Mapping[str, Any],
    prompts: Sequence[str] = GENERIC_CANDIDATE_PROMPTS,
    targets: Sequence[str] = DEFAULT_TARGETS,
    producer_source: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    prompts = tuple(prompts)
    targets = tuple(targets)
    if len(prompts) != 6 or len(set(prompts)) != 6:
        raise QueryTraceError("exactly six distinct prompts are required")
    if not targets or len(set(targets)) != len(targets):
        raise QueryTraceError("targets must be non-empty and unique")
    lower_targets = tuple(target.lower() for target in targets)
    if any(any(target in prompt.lower() for target in lower_targets) for prompt in prompts):
        raise QueryTraceError("query-trace prompts must be target-blind")
    rows: list[dict[str, Any]] = []
    for prompt in prompts:
        for target in targets:
            try:
                scored = score_target(model, tokenizer, prompt, target, mx_module=mx_module, nn_module=nn_module, top_k=5)
                rows.append({
                    "candidatePrompt": prompt,
                    "target": target,
                    "promptTargetVisibility": "target-blind",
                    "status": "completed",
                    "promptTokens": scored["promptTokens"],
                    "targetTokenIds": scored["targetTokenIds"],
                    "targetTokens": scored["targetTokens"],
                    "targetNll": scored["targetNll"],
                    "meanTargetNll": scored["meanTargetNll"],
                    "firstTokenRank": scored["firstTokenRank"],
                    "firstTokenTop5": scored["firstTokenTop5"],
                })
            except Exception as error:
                rows.append(_row_failure(prompt=prompt, target=target, error=error))
    source = producer_source or producer_source_identity(QUERY_TRACE_SOURCE_FILES)
    return build_receipt(
        model_name=model_name,
        model_path=model_path,
        model_file_sha256=model_file_sha256,
        model_file_bytes=model_file_bytes,
        snapshot_digest=snapshot_digest,
        runtime=runtime,
        rows=rows,
        prompts=prompts,
        targets=targets,
        producer_source=source,
    )


def verify_receipt(path: str | Path) -> dict[str, Any]:
    artifact = json.loads(Path(path).read_text(encoding="utf-8"))
    if artifact.get("schema") != QUERY_TRACE_SCHEMA:
        raise QueryTraceError("unexpected query-trace schema")
    stored = artifact.get("receiptSha256")
    expected = digest({key: value for key, value in artifact.items() if key != "receiptSha256"})
    if stored != expected:
        raise QueryTraceError("receipt digest mismatch")
    if artifact.get("scientificUse") is not False or artifact.get("syntheticOnly") is not True:
        raise QueryTraceError("query trace must be synthetic-only")
    rows = artifact.get("rows")
    if not isinstance(rows, list) or not rows:
        raise QueryTraceError("rows must be non-empty")
    for row in rows:
        if row.get("promptTargetVisibility") != "target-blind":
            raise QueryTraceError("row is not target-blind")
        if row.get("status") == "completed":
            if not isinstance(row.get("targetTokenIds"), list) or not isinstance(row.get("firstTokenTop5"), list):
                raise QueryTraceError("completed row lacks token trace")
            if not isinstance(row.get("firstTokenRank"), int) or row["firstTokenRank"] < 1:
                raise QueryTraceError("invalid first-token rank")
        elif row.get("status") != "failed":
            raise QueryTraceError("unknown row status")
    return {"valid": True, "receiptSha256": stored, "rows": len(rows), "completed": sum(r.get("status") == "completed" for r in rows), "failed": sum(r.get("status") == "failed" for r in rows)}


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--model-path", type=Path)
    parser.add_argument("--model-name", default="Qwen3-1.7B-4bit")
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify_receipt(args.receipt), sort_keys=True))
        return 0
    if args.model_path is None:
        parser.error("--model-path is required when writing a receipt")
    import mlx.core as mx
    import mlx_lm
    import mlx.nn as nn
    model, tokenizer = mlx_lm.load(str(args.model_path))
    size, sha = _model_file_identity(args.model_path)
    artifact = run_query_trace(
        model=model, tokenizer=tokenizer, mx_module=mx, nn_module=nn,
        model_name=args.model_name, model_path=str(args.model_path),
        model_file_sha256="sha256:" + sha, model_file_bytes=size,
        snapshot_digest=None,
        runtime={"mlx": getattr(mx, "__version__", None), "mlxLm": getattr(mlx_lm, "__version__", None), "mode": "teacher_forced_query_trace"},
    )
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(verify_receipt(args.receipt), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
