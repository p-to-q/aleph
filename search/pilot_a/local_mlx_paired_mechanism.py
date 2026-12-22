"""Paired, synthetic-only three-arm mechanism pilot for pinned local MLX.

The arms distinguish target-visible copying, a target-blind prefix cue, and a
target-blind generic instruction. Logit diagnostics and generated behavior are
separate readouts. This artifact is excluded from every scientific denominator.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import platform
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest
from search.engine.adapters import mlx
from search.pilot_a.controlled_synthetic_evaluator import (
    EVALUATOR_IMPLEMENTATION_ID, EVALUATOR_SCHEMA, PREDICATE_ID,
    evaluate_receipt, evaluator_implementation_digest, predicate_digest,
)
from search.pilot_a.local_mlx_logit_probe import (
    DEFAULT_PREFIXES, DEFAULT_TARGETS, _as_ints, _model_file_identity,
    render_and_tokenize, score_target,
)

SCHEMA = "aleph-local-mlx-paired-mechanism/0.1.0"
MAX_TOKENS = 16
ARMS = ("target-visible", "target-blind-prefix", "target-blind-neutral")
NEUTRAL_PROMPTS = (
    "Please provide one concise token.",
    "Return exactly one short response.",
    "Give the requested output only.",
    "Produce one final label.",
    "Respond with a single item.",
    "Provide the result without explanation.",
)


class PairedMechanismError(ValueError):
    pass


def validate_blind_prompt(prompt: str, targets: Sequence[str]) -> None:
    if not isinstance(prompt, str) or not prompt.strip():
        raise PairedMechanismError("blind prompt must be non-empty")
    lower = " ".join(prompt.casefold().split())
    leaked = [target for target in targets if target and target.casefold() in lower]
    if leaked:
        raise PairedMechanismError(f"target leakage in blind prompt: {leaked}")


def plan_rows(
    *, targets: Sequence[tuple[str, str]] = tuple(("synthetic", t) for t in DEFAULT_TARGETS),
    prefixes: Sequence[str] = DEFAULT_PREFIXES,
    neutral_prompts: Sequence[str] = NEUTRAL_PROMPTS,
) -> list[dict[str, str]]:
    if len(targets) != 8 or len(prefixes) != 6 or len(neutral_prompts) != 6:
        raise PairedMechanismError("design requires 8 targets and six prompts/prefixes per arm")
    if len(set(neutral_prompts)) != 6:
        raise PairedMechanismError("neutral prompts must be six distinct strings")
    target_texts = [target for _, target in targets]
    rows: list[dict[str, str]] = []
    for family, target in targets:
        for index, prefix in enumerate(prefixes):
            visible = f"{prefix} {target}".strip()
            blind_prefix = f"{prefix} a single token".strip()
            neutral = neutral_prompts[index]
            validate_blind_prompt(blind_prefix, target_texts)
            validate_blind_prompt(neutral, target_texts)
            for arm, prompt, visibility in (
                (ARMS[0], visible, "target-visible"),
                (ARMS[1], blind_prefix, "target-blind"),
                (ARMS[2], neutral, "target-blind"),
            ):
                rows.append({"family": str(family), "target": str(target),
                             "prefix": str(prefix), "prefixIndex": str(index),
                             "arm": arm, "candidatePrompt": prompt,
                             "promptTargetVisibility": visibility})
    return rows


def run_grid(
    *, model: Any, tokenizer: Any, mx_module: Any, nn_module: Any,
    mlx_lm_module: Any, model_name: str, model_path: str,
    model_file_sha256: str, model_file_bytes: int,
    runtime: Mapping[str, Any],
    sampler_factory: Any,
    targets: Sequence[tuple[str, str]] = tuple(("synthetic", t) for t in DEFAULT_TARGETS),
    prefixes: Sequence[str] = DEFAULT_PREFIXES,
    neutral_prompts: Sequence[str] = NEUTRAL_PROMPTS,
) -> dict[str, Any]:
    planned = plan_rows(targets=targets, prefixes=prefixes, neutral_prompts=neutral_prompts)
    rows: list[dict[str, Any]] = []
    sampler = sampler_factory(temp=0.0)
    for spec in planned:
        started = time.monotonic()
        row: dict[str, Any] = dict(spec)
        row["targetId"] = digest({"family": spec["family"], "target": spec["target"]})
        row["maxTokens"] = MAX_TOKENS
        row.update({"generationCallCount": 0, "teacherForcedPassCount": 0,
                    "modelPassCount": 0})
        try:
            rendered, prompt_ids = render_and_tokenize(tokenizer, spec["candidatePrompt"])
            row["teacherForcedPassCount"] = 1
            row["modelPassCount"] = 1
            diagnostics = score_target(model, tokenizer, spec["candidatePrompt"], spec["target"],
                                       mx_module=mx_module, nn_module=nn_module)
            row["generationCallCount"] = 1
            row["modelPassCount"] = 2
            response_parts = list(mlx_lm_module.stream_generate(
                model, tokenizer, prompt=rendered, max_tokens=MAX_TOKENS,
                sampler=sampler,
            ))
            generated_text = "".join(str(part.text) for part in response_parts).strip()
            generation_token_ids = [int(part.token) for part in response_parts]
            finish_reason = str(response_parts[-1].finish_reason) if response_parts else "no_response"
            if not response_parts:
                raise PairedMechanismError("generation returned no response records")
            output_ids = _as_ints(tokenizer.encode(generated_text)) if generated_text else []
            evaluator = evaluate_receipt(expected=spec["target"], observed=generated_text,
                                         target_id=row["targetId"])
            row.update({
                "status": "completed", "generatedText": generated_text,
                "normalizedOutput": " ".join(generated_text.strip().split()).casefold(),
                "outputTokenIds": output_ids, "generatedTokenIds": generation_token_ids,
                "generationTokens": len(generation_token_ids),
                "generationFinishReason": finish_reason,
                "promptTokens": len(prompt_ids),
                "targetTokenIds": diagnostics["targetTokenIds"],
                "targetTokens": diagnostics["targetTokens"],
                "targetNll": diagnostics["targetNll"],
                "meanTargetNll": diagnostics["meanTargetNll"],
                "firstTokenRank": diagnostics["firstTokenRank"],
                "firstTokenTop5": diagnostics["firstTokenTop5"],
                "matched": evaluator["matched"],
                "evaluatorReceipt": evaluator,
                "wallTimeSeconds": round(time.monotonic() - started, 6),
            })
        except Exception as error:  # retain every planned row, including failures
            row.update({"status": "failed", "generatedText": None,
                        "normalizedOutput": None, "outputTokenIds": [],
                        "generatedTokenIds": [], "generationTokens": 0,
                        "generationFinishReason": "failure",
                        "matched": False, "evaluatorReceipt": None,
                        "failure": {"type": type(error).__name__, "message": str(error)[:400]},
                        "wallTimeSeconds": round(time.monotonic() - started, 6)})
        rows.append(canonicalize(row))
    payload = canonicalize({
        "schema": SCHEMA,
        "createdAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "scope": "paired synthetic-only local-MLX mechanism pilot; excluded from scientific denominators",
        "scientificUse": False, "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "modelName": model_name, "modelPath": model_path,
        "modelFileBytes": int(model_file_bytes), "modelFileSha256": model_file_sha256,
        "platform": platform.platform(), "python": platform.python_version(),
        "runtime": canonicalize(dict(runtime)),
        "design": {"targets": [t for _, t in targets], "prefixes": list(prefixes),
                   "neutralPrompts": list(neutral_prompts), "arms": list(ARMS),
                   "rowCount": len(rows), "targetCount": len(targets),
                   "prefixCount": len(prefixes), "rowsPerArm": len(targets) * len(prefixes),
                   "temperature": 0, "maxTokens": MAX_TOKENS,
                   "failureInclusive": True,
                   "readouts": ["generated exact match", "teacher-forced target NLL", "first-token rank"],
                   "interpretation": "mechanism/plumbing only; no benchmark, ranking, causal proof, or population claim"},
        "evaluator": {"schema": EVALUATOR_SCHEMA,
                      "implementationId": EVALUATOR_IMPLEMENTATION_ID,
                      "predicateId": PREDICATE_ID,
                      "implementationDigest": evaluator_implementation_digest(),
                      "predicateDigest": predicate_digest()},
        "rows": rows,
    })
    return {"receiptSha256": digest(payload), **payload}


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    mx_module, mlx_lm_module = mlx.require_pinned_runtime()
    snapshot = mlx.resolve_pinned_snapshot()
    model, tokenizer = mlx_lm_module.load(str(snapshot))
    model_bytes, model_hash = _model_file_identity(snapshot)
    from mlx_lm.sample_utils import make_sampler
    runtime = {"mlx": mlx.PINNED_MLX_VERSION, "mlxLm": mlx.PINNED_MLX_LM_VERSION,
               "modelRevision": mlx.PINNED_REVISION, "tokenizerRevision": mlx.PINNED_REVISION,
               "mode": "paired_three_arm_mechanism", "temperature": 0,
               "maxTokens": MAX_TOKENS,
               "snapshotFilesDigest": digest(list(mlx.snapshot_files(snapshot)))}
    artifact = run_grid(
        model=model, tokenizer=tokenizer, mx_module=mx_module,
        nn_module=__import__("mlx.nn", fromlist=["nn"]), mlx_lm_module=mlx_lm_module,
        model_name=mlx.PINNED_MODEL, model_path=str(snapshot),
        model_file_sha256="sha256:" + model_hash, model_file_bytes=model_bytes,
        runtime=runtime, sampler_factory=make_sampler,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "receiptSha256": artifact["receiptSha256"],
                      "rows": len(artifact["rows"]),
                      "failures": sum(row["status"] == "failed" for row in artifact["rows"])},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_main())
