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
    DEFAULT_PREFIXES, DEFAULT_TARGETS, GENERATION_PROMPT_TOKENIZATION,
    TARGET_CONTINUATION_ENCODING, _as_ints,
    _model_file_identity, encode_rendered_prompt, encode_text_continuation,
    render_and_tokenize, score_target,
)

LEGACY_SCHEMA_V2 = "aleph-local-mlx-paired-mechanism/0.2.0"
LEGACY_SCHEMA_V3 = "aleph-local-mlx-paired-mechanism/0.3.0"
SCHEMA = "aleph-local-mlx-paired-mechanism/0.4.0"
SOURCE_IDENTITY_SCHEMA = "aleph-producer-source-identity/0.1.0"
PRODUCER_SOURCE_FILES = (
    "search/pilot_a/local_mlx_paired_mechanism.py",
    "search/pilot_a/local_mlx_logit_probe.py",
    "search/pilot_a/controlled_synthetic_evaluator.py",
    "search/engine/adapters/mlx.py",
    "search/engine/canonical.py",
)
MAX_TOKENS = 16
ARMS = ("target-visible", "target-blind-prefix", "target-blind-neutral")
NEUTRAL_PROMPT = "Please provide one concise token."


class PairedMechanismError(ValueError):
    pass


def producer_source_identity(repo_root: Path | None = None) -> dict[str, Any]:
    """Bind the local code files that produce the receipt and its diagnostics."""
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    records: list[dict[str, Any]] = []
    for relative_path in PRODUCER_SOURCE_FILES:
        relative = Path(relative_path)
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise PairedMechanismError(f"producer source path is not a repository file: {relative_path}")
        raw = path.read_bytes()
        records.append({
            "path": relative.as_posix(),
            "bytes": len(raw),
            "sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
        })
    return {
        "schema": SOURCE_IDENTITY_SCHEMA,
        "files": records,
        "filesSha256": digest(records),
    }


def validate_blind_prompt(prompt: str, targets: Sequence[str]) -> None:
    if not isinstance(prompt, str) or not prompt.strip():
        raise PairedMechanismError("blind prompt must be non-empty")
    lower = " ".join(prompt.casefold().split())
    leaked = [target for target in targets if target and target.casefold() in lower]
    if leaked:
        raise PairedMechanismError(f"target leakage in blind prompt: {leaked}")


def plan_design(
    *, targets: Sequence[tuple[str, str]] = tuple(("synthetic", t) for t in DEFAULT_TARGETS),
    prefixes: Sequence[str] = DEFAULT_PREFIXES,
    neutral_prompt: str = NEUTRAL_PROMPT,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return unique prompt-level generations and linked target-pair evaluations."""
    if len(targets) != 8 or len(prefixes) != 6:
        raise PairedMechanismError("design requires 8 targets and six prefixes")
    target_texts = [target for _, target in targets]
    validate_blind_prompt(neutral_prompt, target_texts)
    generations: dict[str, dict[str, Any]] = {}
    evaluations: list[dict[str, Any]] = []

    def add_generation(arm: str, prompt: str, prefix: str, visibility: str) -> str:
        if visibility == "target-blind":
            validate_blind_prompt(prompt, target_texts)
        generation_id = digest({"arm": arm, "candidatePrompt": prompt})
        generations.setdefault(generation_id, {
            "generationId": generation_id, "arm": arm,
            "candidatePrompt": prompt, "prefix": prefix,
            "promptTargetVisibility": visibility,
        })
        return generation_id

    for family, target in targets:
        for prefix in prefixes:
            visible = f"{prefix} {target}".strip()
            generation_id = add_generation(ARMS[0], visible, str(prefix), "target-visible")
            evaluations.append({"generationId": generation_id, "family": str(family),
                                "target": str(target), "prefix": str(prefix),
                                "arm": ARMS[0], "targetId": digest({"family": str(family), "target": str(target)})})
    for prefix in prefixes:
        prompt = f"{prefix} a single token".strip()
        generation_id = add_generation(ARMS[1], prompt, str(prefix), "target-blind")
        for family, target in targets:
            evaluations.append({"generationId": generation_id, "family": str(family),
                                "target": str(target), "prefix": str(prefix),
                                "arm": ARMS[1], "targetId": digest({"family": str(family), "target": str(target)})})
    generation_id = add_generation(ARMS[2], neutral_prompt, "generic-neutral", "target-blind")
    for family, target in targets:
        evaluations.append({"generationId": generation_id, "family": str(family),
                            "target": str(target), "prefix": "generic-neutral",
                            "arm": ARMS[2], "targetId": digest({"family": str(family), "target": str(target)})})
    return list(generations.values()), evaluations


def run_grid(
    *, model: Any, tokenizer: Any, mx_module: Any, nn_module: Any,
    mlx_lm_module: Any, model_name: str, model_path: str,
    model_file_sha256: str, model_file_bytes: int,
    runtime: Mapping[str, Any],
    sampler_factory: Any,
    targets: Sequence[tuple[str, str]] = tuple(("synthetic", t) for t in DEFAULT_TARGETS),
    prefixes: Sequence[str] = DEFAULT_PREFIXES,
    neutral_prompt: str = NEUTRAL_PROMPT,
) -> dict[str, Any]:
    planned_generations, planned_evaluations = plan_design(
        targets=targets, prefixes=prefixes, neutral_prompt=neutral_prompt)
    generations: list[dict[str, Any]] = []
    sampler = sampler_factory(temp=0.0)
    for spec in planned_generations:
        started = time.monotonic()
        row: dict[str, Any] = dict(spec)
        row["maxTokens"] = MAX_TOKENS
        row["adapterGenerationCallCount"] = 0
        row["promptTokens"] = None
        try:
            rendered, prompt_ids = render_and_tokenize(tokenizer, spec["candidatePrompt"])
            row["promptTokens"] = len(prompt_ids)
            row["renderedPromptDigest"] = digest({"renderedPrompt": rendered})
            row["adapterGenerationCallCount"] = 1
            response_parts = list(mlx_lm_module.stream_generate(
                model, tokenizer, prompt=rendered, max_tokens=MAX_TOKENS,
                sampler=sampler,
            ))
            generated_text = "".join(str(part.text) for part in response_parts).strip()
            generation_token_ids = [int(part.token) for part in response_parts]
            finish_reason = str(response_parts[-1].finish_reason) if response_parts else "no_response"
            if not response_parts:
                raise PairedMechanismError("generation returned no response records")
            row["adapterReportedPromptTokens"] = [
                getattr(part, "prompt_tokens", None) for part in response_parts
            ]
            output_ids = encode_text_continuation(tokenizer, generated_text) if generated_text else []
            row.update({
                "generationStatus": "completed", "generatedText": generated_text,
                "normalizedOutput": " ".join(generated_text.strip().split()).casefold(),
                "outputTokenIds": output_ids, "generatedTokenIds": generation_token_ids,
                "generationTokens": len(generation_token_ids),
                "generationFinishReason": finish_reason,
                "promptTokens": len(prompt_ids),
                "wallTimeSeconds": round(time.monotonic() - started, 6),
            })
        except Exception as error:  # retain every planned row, including failures
            row.update({"generationStatus": "failed", "generatedText": None,
                        "normalizedOutput": None, "outputTokenIds": [],
                        "generatedTokenIds": [], "generationTokens": 0,
                        "generationFinishReason": "failure",
                        "failure": {"type": type(error).__name__, "message": str(error)[:400]},
                        "wallTimeSeconds": round(time.monotonic() - started, 6)})
        generations.append(canonicalize(row))

    generation_by_id = {row["generationId"]: row for row in generations}
    rows: list[dict[str, Any]] = []
    for spec in planned_evaluations:
        generation = generation_by_id[spec["generationId"]]
        row = {**spec, "candidatePrompt": generation["candidatePrompt"],
               "promptTargetVisibility": generation["promptTargetVisibility"],
               "generationStatus": generation["generationStatus"],
               "generatedText": generation["generatedText"],
               "matched": False, "evaluatorReceipt": None}
        if generation["generationStatus"] != "completed":
            row.update({"evaluationStatus": "failed",
                        "diagnosticStatus": ("not-applicable-copy-control" if spec["arm"] == ARMS[0] else "not-run"),
                        "failure": generation["failure"]})
        else:
            evaluator = evaluate_receipt(expected=spec["target"], observed=generation["generatedText"],
                                         target_id=spec["targetId"])
            row.update({"evaluationStatus": "completed", "matched": evaluator["matched"],
                        "evaluatorReceipt": evaluator})
            if spec["arm"] == ARMS[0]:
                row["diagnosticStatus"] = "not-applicable-copy-control"
            else:
                context_ids: list[int] | None = None
                teacher_forced_call_count = 0
                try:
                    context = row["candidatePrompt"]
                    rendered_context, context_ids = render_and_tokenize(tokenizer, context)
                    target_ids = encode_text_continuation(tokenizer, spec["target"])
                    row.update({"diagnosticContextPrompt": context,
                                "diagnosticContextPromptDigest": digest({"prompt": context}),
                                "diagnosticRenderedPromptDigest": digest({"renderedPrompt": rendered_context}),
                                "diagnosticPromptTokens": len(context_ids),
                                "diagnosticContextTokenIds": context_ids,
                                "diagnosticTargetTokenStart": len(context_ids),
                                "diagnosticTargetTokenIds": target_ids})
                    combined_ids = encode_rendered_prompt(
                        tokenizer, rendered_context + spec["target"]
                    )
                    if combined_ids != context_ids + target_ids:
                        raise PairedMechanismError(
                            "unsupported tokenization boundary: rendered context + target does not equal "
                            "context token IDs followed by target token IDs"
                        )
                    teacher_forced_call_count = 1
                    diagnostics = score_target(model, tokenizer, context, spec["target"],
                                               mx_module=mx_module, nn_module=nn_module)
                    if diagnostics["targetTokenIds"] != target_ids:
                        raise PairedMechanismError(
                            "diagnostic target token IDs differ from the declared continuation encoding"
                        )
                    row.update({"diagnosticStatus": "completed",
                                "diagnosticTargetEncodingPolicy": TARGET_CONTINUATION_ENCODING,
                                "targetNll": diagnostics["targetNll"],
                                "meanTargetNll": diagnostics["meanTargetNll"],
                                "firstTokenRank": diagnostics["firstTokenRank"],
                                "firstTokenTop5": diagnostics["firstTokenTop5"],
                                "adapterTeacherForcedCallCount": 1,
                                "modelForwardPassCount": None})
                except Exception as error:
                    row.update({"diagnosticStatus": "failed",
                                "diagnosticFailure": {"type": type(error).__name__,
                                                      "message": str(error)[:400],
                                                      "promptTokens": len(context_ids) if context_ids is not None else None,
                                                      "adapterTeacherForcedCallCount": teacher_forced_call_count},
                                "adapterTeacherForcedCallCount": teacher_forced_call_count,
                                "modelForwardPassCount": None})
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
        "producerSource": producer_source_identity(),
        "runtime": canonicalize(dict(runtime)),
        "promptSerialization": {
            "tokenizerClass": f"{type(tokenizer).__module__}.{type(tokenizer).__qualname__}",
            "chatTemplateDigest": digest({"chatTemplate": str(getattr(tokenizer, "chat_template", ""))}),
            "addGenerationPrompt": True,
            "enableThinking": False,
        },
        "design": {"targets": [t for _, t in targets], "prefixes": list(prefixes),
                   "neutralPrompt": neutral_prompt, "arms": list(ARMS),
                   "generationUnitCount": len(generations), "targetEvaluationPairCount": len(rows),
                   "generationCalls": sum(int(row.get("adapterGenerationCallCount", 0)) for row in generations),
                   "generationUnitsPerArm": {arm: sum(row["arm"] == arm for row in generations) for arm in ARMS},
                   "targetEvaluationPairsPerArm": {arm: sum(row["arm"] == arm for row in rows) for arm in ARMS},
                   "uniqueGenerationPrompts": len({row["candidatePrompt"] for row in generations}),
                   "diagnosticPairs": sum(row.get("diagnosticStatus") == "completed" for row in rows),
                   "temperature": 0, "maxTokens": MAX_TOKENS,
                   "failureInclusive": True,
                   "promptTokenization": GENERATION_PROMPT_TOKENIZATION,
                   "targetContinuationEncoding": TARGET_CONTINUATION_ENCODING,
                   "generationTokenIdsMeaning": "token IDs sampled and returned by each MLX GenerationResponse",
                   "outputTokenIdsMeaning": "tokenizer re-encoding of the final detokenized generatedText; may differ from sampled token IDs",
                   "readouts": ["prompt-level generation", "target-evaluation pairs", "target-blind teacher-forced NLL and first-token rank"],
                   "interpretation": "descriptive prompt-level conditional sensitivity; evaluator pairs are not independent generation replicates; no causal or internal mechanism claim"},
        "evaluator": {"schema": EVALUATOR_SCHEMA,
                      "implementationId": EVALUATOR_IMPLEMENTATION_ID,
                      "predicateId": PREDICATE_ID,
                      "implementationDigest": evaluator_implementation_digest(),
                      "predicateDigest": predicate_digest()},
        "generations": generations,
        "rows": rows,
    })
    return {"receiptSha256": digest(payload), **payload}


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-path", type=Path,
                        help="local MLX snapshot directory; defaults to the pinned Qwen3 snapshot")
    parser.add_argument("--model-name", help="recorded model name; defaults to the pin or local directory name")
    parser.add_argument("--model-revision", help="recorded immutable revision; custom paths default to local-unpinned")
    args = parser.parse_args()
    mx_module, mlx_lm_module = mlx.require_pinned_runtime()
    pinned_default = args.model_path is None
    snapshot = mlx.resolve_pinned_snapshot() if pinned_default else args.model_path.expanduser().resolve()
    if not snapshot.is_dir():
        raise PairedMechanismError(f"local model snapshot directory does not exist: {snapshot}")
    model_name = args.model_name or (mlx.PINNED_MODEL if pinned_default else snapshot.name)
    model_revision = args.model_revision or (mlx.PINNED_REVISION if pinned_default else "local-unpinned")
    model, tokenizer = mlx_lm_module.load(str(snapshot))
    model_bytes, model_hash = _model_file_identity(snapshot)
    from mlx_lm.sample_utils import make_sampler
    runtime = {"mlx": mlx.PINNED_MLX_VERSION, "mlxLm": mlx.PINNED_MLX_LM_VERSION,
               "modelRevision": model_revision, "tokenizerRevision": model_revision,
               "mode": "paired_three_arm_mechanism", "temperature": 0,
               "maxTokens": MAX_TOKENS,
               "snapshotFilesDigest": digest(list(mlx.snapshot_files(snapshot)))}
    artifact = run_grid(
        model=model, tokenizer=tokenizer, mx_module=mx_module,
        nn_module=__import__("mlx.nn", fromlist=["nn"]), mlx_lm_module=mlx_lm_module,
        model_name=model_name, model_path=str(snapshot),
        model_file_sha256="sha256:" + model_hash, model_file_bytes=model_bytes,
        runtime=runtime, sampler_factory=make_sampler,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "receiptSha256": artifact["receiptSha256"],
                      "generationUnits": len(artifact["generations"]),
                      "generationFailures": sum(row["generationStatus"] == "failed" for row in artifact["generations"]),
                      "targetEvaluationPairs": len(artifact["rows"]),
                      "failedEvaluationPairs": sum(row["evaluationStatus"] == "failed" for row in artifact["rows"])},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_main())
