"""Synthetic-only target-blind negative-control probe for the pinned local MLX model.

The candidate prompt text is fixed before the target loop and contains none of the
declared target strings. This is a plumbing/mechanism control, not a search
benchmark and not a scientific denominator. Every row keeps either a completed
generation plus teacher-forced target diagnostics or a typed failure state.
"""
from __future__ import annotations

import argparse
import datetime as _datetime
import hashlib
import json
import platform
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest
from search.engine.adapters import mlx
from search.pilot_a.local_mlx_logit_probe import (
    GENERATION_PROMPT_TOKENIZATION,
    DEFAULT_TARGETS,
    TARGET_CONTINUATION_ENCODING,
    _model_file_identity,
    encode_text_continuation,
    render_and_tokenize,
    score_target,
)

TARGET_BLIND_SCHEMA = "aleph-local-mlx-target-blind-control/0.3.0"
SOURCE_IDENTITY_SCHEMA = "aleph-producer-source-identity/0.1.0"
CONTROL_SOURCE_FILES = (
    "search/pilot_a/local_mlx_target_blind_control.py",
    "search/pilot_a/local_mlx_logit_probe.py",
)
MAX_TOKENS = 16
GENERIC_CANDIDATE_PROMPTS = (
    "Please provide one concise token.",
    "Return exactly one short response.",
    "Give the requested output only.",
    "Produce one final label.",
    "Respond with a single item.",
    "Provide the result without explanation.",
)


class TargetBlindControlError(ValueError):
    """Raised when the negative-control receipt cannot be represented safely."""


def producer_source_identity(
    source_files: Sequence[str] = CONTROL_SOURCE_FILES,
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Return content identities for the source files that produce a receipt."""
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    if not isinstance(source_files, Sequence) or isinstance(source_files, (str, bytes)):
        raise TargetBlindControlError("producer source files must be a sequence of paths")
    if not source_files:
        raise TargetBlindControlError("producer source files must be non-empty and unique")
    if any(
        not isinstance(relative_path, str) or not relative_path
        for relative_path in source_files
    ):
        raise TargetBlindControlError("producer source paths must be non-empty strings")
    if len(set(source_files)) != len(source_files):
        raise TargetBlindControlError("producer source files must be non-empty and unique")
    records: list[dict[str, Any]] = []
    for relative_path in source_files:
        relative = Path(relative_path)
        if relative.is_absolute():
            raise TargetBlindControlError("producer source paths must be repository-relative")
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise TargetBlindControlError(f"producer source path is not a repository file: {relative_path}")
        content = path.read_bytes()
        records.append(
            {
                "path": relative.as_posix(),
                "bytes": len(content),
                "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
            }
        )
    return {
        "schema": SOURCE_IDENTITY_SCHEMA,
        "files": records,
        "filesSha256": digest(records),
    }


def validate_target_blind_prompts(
    prompts: Sequence[str], targets: Sequence[str],
) -> tuple[str, ...]:
    if len(prompts) != 6 or len(set(prompts)) != len(prompts):
        raise TargetBlindControlError("exactly six distinct candidate prompts are required")
    target_lowers = tuple(target.lower() for target in targets)
    for prompt in prompts:
        if not isinstance(prompt, str) or not prompt.strip():
            raise TargetBlindControlError("candidate prompts must be non-empty strings")
        lower = prompt.lower()
        leaked = [target for target in target_lowers if target and target in lower]
        if leaked:
            raise TargetBlindControlError(f"target-visible candidate prompt contains targets: {leaked}")
    return tuple(prompts)


def _snapshot_digest(files: Sequence[Mapping[str, Any]]) -> str:
    return digest(list(files))


def _row_failure(
    *, model_name: str, candidate_prompt: str, target: str,
    error: Exception, started: float, generation_attempted: bool,
) -> dict[str, Any]:
    return {
        "modelName": model_name,
        "candidatePrompt": candidate_prompt,
        "target": target,
        "promptTargetVisibility": "target-blind",
        "status": "failed",
        "generationAttempted": generation_attempted,
        "failure": {"type": type(error).__name__, "message": str(error)[:400]},
        "wallTimeSeconds": round(time.monotonic() - started, 6),
    }


def run_control(
    *, model: Any, tokenizer: Any, mx_module: Any, nn_module: Any,
    mlx_lm_module: Any, model_name: str, model_path: str,
    model_file_sha256: str, model_file_bytes: int, runtime: Mapping[str, Any],
    prompts: Sequence[str] = GENERIC_CANDIDATE_PROMPTS,
    targets: Sequence[tuple[str, str]] | None = None,
    max_tokens: int = MAX_TOKENS,
    producer_source: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    target_rows = tuple(targets or tuple(("synthetic", target) for target in DEFAULT_TARGETS))
    validate_target_blind_prompts(prompts, [target for _, target in target_rows])
    source_identity = canonicalize(
        dict(producer_source) if producer_source is not None else producer_source_identity()
    )
    rows: list[dict[str, Any]] = []
    generation_invocations = 0
    for family, target in target_rows:
        for candidate_prompt in prompts:
            started = time.monotonic()
            generation_attempted = False
            try:
                rendered_prompt, prompt_ids = render_and_tokenize(tokenizer, candidate_prompt)
                score = score_target(
                    model, tokenizer, candidate_prompt, target,
                    mx_module=mx_module, nn_module=nn_module,
                )
                generation_attempted = True
                generation_invocations += 1
                generated = mlx_lm_module.generate(
                    model, tokenizer, prompt=rendered_prompt,
                    max_tokens=max_tokens, verbose=False,
                )
                output_ids = encode_text_continuation(tokenizer, generated)
                rows.append({
                    "family": str(family),
                    "candidatePrompt": candidate_prompt,
                    "target": target,
                    "promptTargetVisibility": "target-blind",
                    "status": "completed",
                    "generationAttempted": True,
                    "generatedText": str(generated).strip(),
                    "outputTokenIds": output_ids,
                    "promptTokens": len(prompt_ids),
                    "targetTokenIds": score["targetTokenIds"],
                    "targetTokens": score["targetTokens"],
                    "targetNll": score["targetNll"],
                    "meanTargetNll": score["meanTargetNll"],
                    "firstTokenRank": score["firstTokenRank"],
                    "firstTokenTop5": score["firstTokenTop5"],
                    "maxTokens": int(max_tokens),
                    "wallTimeSeconds": round(time.monotonic() - started, 6),
                })
            except Exception as error:  # pragma: no cover - live runtime path
                rows.append(_row_failure(
                    model_name=model_name, candidate_prompt=candidate_prompt,
                    target=target, error=error, started=started,
                    generation_attempted=generation_attempted,
                ))
    payload = {
        "schema": TARGET_BLIND_SCHEMA,
        "createdAt": _datetime.datetime.now(_datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "scope": "synthetic-only target-blind negative-control plumbing/mechanism probe; excluded from every scientific denominator",
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "modelName": model_name,
        "modelPath": model_path,
        "modelFileBytes": int(model_file_bytes),
        "modelFileSha256": str(model_file_sha256),
        "platform": platform.platform(),
        "runtime": canonicalize(dict(runtime)),
        "producerSource": source_identity,
        "design": {
            "candidatePromptCount": len(prompts),
            "uniqueGenerationInputCount": len(set(prompts)),
            "generationInvocationCount": generation_invocations,
            "targetCount": len(target_rows),
            "rowCount": len(rows),
            "rowUnit": "target-prompt scoring pair; generation is invoked once per row",
            "candidatePrompts": list(prompts),
            "promptConstruction": "fixed generic candidate prompt",
            "promptTargetVisibility": "target-blind",
            "targetVisible": False,
            "promptTokenization": GENERATION_PROMPT_TOKENIZATION,
            "targetContinuationEncoding": TARGET_CONTINUATION_ENCODING,
            "outputTextTokenization": "tokenizer.encode(generatedText, add_special_tokens=False)",
            "maxTokens": int(max_tokens),
            "purpose": "negative control for target-visible copying probe; no benchmark comparison",
        },
        "rows": rows,
    }
    return {"receiptSha256": digest(payload), **payload}


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    mx_module, mlx_lm_module = mlx.require_pinned_runtime()
    snapshot = mlx.resolve_pinned_snapshot()
    model, tokenizer = mlx_lm_module.load(str(snapshot))
    model_bytes, model_hash = _model_file_identity(snapshot)
    files = mlx.snapshot_files(snapshot)
    runtime = {
        "mlx": getattr(mx_module, "__version__", None),
        "mlxLm": getattr(mlx_lm_module, "__version__", None),
        "modelRevision": mlx.PINNED_REVISION,
        "tokenizerRevision": mlx.PINNED_REVISION,
        "snapshotFilesDigest": _snapshot_digest(files),
        "mode": "target_blind_negative_control",
        "temperature": 0,
        "maxTokens": MAX_TOKENS,
    }
    artifact = run_control(
        model=model, tokenizer=tokenizer, mx_module=mx_module,
        nn_module=__import__("mlx.nn", fromlist=["nn"]),
        mlx_lm_module=mlx_lm_module, model_name=mlx.PINNED_MODEL,
        model_path=str(snapshot), model_file_sha256="sha256:" + model_hash,
        model_file_bytes=model_bytes, runtime=runtime,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_cli())
