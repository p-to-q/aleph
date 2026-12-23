"""Fresh synthetic target-position diagnostic across the six local MLX checkpoints.

This is a finite descriptive follow-up to the post hoc `17`/`42` token-position
readout. It freezes a seeded, tokenizer-conditioned two-token target grid before
loading model weights, keeps all five prefixes, and separates teacher-forced
token NLL from greedy exact-match behavior. It is synthetic-only and cannot
support population, causal-mechanism, optimizer, or model-superiority claims.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import random
import time
import uuid
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, digest_bytes, is_digest
from search.engine.adapters import mlx as mlx_adapter
from search.pilot_a.controlled_synthetic_evaluator import (
    EVALUATOR_IMPLEMENTATION_ID,
    EVALUATOR_SCHEMA,
    PREDICATE_ID,
    evaluate_receipt,
    evaluator_implementation_digest,
    predicate_digest,
)
from search.pilot_a.local_mlx_logit_probe import (
    DEFAULT_PREFIXES,
    GENERATION_PROMPT_TOKENIZATION,
    _model_file_identity,
    encode_rendered_prompt,
    encode_text_continuation,
    render_and_tokenize,
)

SCHEMA = "aleph-local-mlx-position-followup/0.1.0"
MANIFEST_SCHEMA = "aleph-local-mlx-position-followup-manifest/0.1.0"
PRODUCER_SOURCE_FILES = (
    "search/pilot_a/local_mlx_position_followup.py",
    "search/pilot_a/local_mlx_logit_probe.py",
    "search/pilot_a/controlled_synthetic_evaluator.py",
    "search/engine/adapters/mlx.py",
    "search/engine/canonical.py",
)
TARGET_SEED = "aleph-local-mlx-position-followup-v1-20261223"
SYLLABLE_ONSETS = tuple("bdgklmnprstvz")
SYLLABLE_VOWELS = tuple("aeiou")
FAMILY_RECIPES = ("cv_cv", "x_cv_cv", "cv_cv_x", "cv_hyphen_cv")
TARGETS_PER_FAMILY = 16
HISTORICAL_TARGETS = ("42", "17", "red", "blue", "stop", "continue", "north", "south")
TARGET_PREFIXES = DEFAULT_PREFIXES
PROMPTS = tuple(f"{prefix} one word only".strip() for prefix in TARGET_PREFIXES)
MAX_TOKENS = 8
EXPECTED_MODELS = (
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit",
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit",
    "mlx-community/Llama-3.2-1B-Instruct-4bit",
    "mlx-community/Llama-3.2-3B-Instruct-4bit",
    "mlx-community/Qwen3-1.7B-4bit",
    "mlx-community/Qwen3-4B-4bit",
)
FULLMOON_ROOT = Path.home() / "Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community"
MODEL_PATHS = {
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit": FULLMOON_ROOT / "DeepSeek-R1-Distill-Qwen-1.5B-4bit",
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit": FULLMOON_ROOT / "DeepSeek-R1-Distill-Qwen-1.5B-8bit",
    "mlx-community/Llama-3.2-1B-Instruct-4bit": FULLMOON_ROOT / "Llama-3.2-1B-Instruct-4bit",
    "mlx-community/Llama-3.2-3B-Instruct-4bit": FULLMOON_ROOT / "Llama-3.2-3B-Instruct-4bit",
    "mlx-community/Qwen3-1.7B-4bit": mlx_adapter.pinned_snapshot_path(),
    "mlx-community/Qwen3-4B-4bit": FULLMOON_ROOT / "Qwen3-4B-4bit",
}
MODEL_LOCATORS = {
    name: f"fullmoon-mlx-community/{name.rsplit('/', 1)[1]}"
    for name in EXPECTED_MODELS
    if name != mlx_adapter.PINNED_MODEL
} | {
    mlx_adapter.PINNED_MODEL: f"huggingface-mlx-community/Qwen3-1.7B-4bit@{mlx_adapter.PINNED_REVISION}",
}
EXPECTED_SNAPSHOT_DIGESTS = {
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit": "sha256:7d89cf5653235fa6efcdb9af0d59abdb48974b6196f153cfc0b6153399dae851",
    "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit": "sha256:99786f5c102130a43298492af822006823015c59fd2058ae30ef5c7550e73034",
    "mlx-community/Llama-3.2-1B-Instruct-4bit": "sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7",
    "mlx-community/Llama-3.2-3B-Instruct-4bit": "sha256:32cd6e9ecdf24f11051c694186f4e19f25bc21e5db8820b4758b40ce9a6755e4",
    "mlx-community/Qwen3-1.7B-4bit": "sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61",
    "mlx-community/Qwen3-4B-4bit": "sha256:02e9223bb02124e83481eade5d5908d777519d1a158a5ead40a0922b273ecdea",
}


class PositionFollowupError(ValueError):
    """Raised when a frozen position-follow-up contract is invalid."""


def score_position_trace(
    model: Any,
    tokenizer: Any,
    prompt: str,
    target: str,
    *,
    mx_module: Any,
    nn_module: Any,
    top_k: int = 5,
    prepared_inputs: tuple[str, list[int], list[int], list[int]] | None = None,
) -> dict[str, Any]:
    """Record teacher-forced token NLL and top-k logit traces at both positions.

    The second distribution is conditioned on the target's first token.  These
    are observable output-layer logit diagnostics, not an internal-mechanism
    or causal activation analysis.
    """
    if type(top_k) is not int or top_k < 1:
        raise PositionFollowupError("top_k must be a positive integer")
    rendered, prompt_ids, target_ids, combined_ids = prepared_inputs or prepare_position_inputs(tokenizer, prompt, target)
    if len(target_ids) != 2:
        raise PositionFollowupError("position trace requires the frozen two-token continuation")
    try:
        logits = model(mx_module.array([combined_ids]))
        log_probs = nn_module.log_softmax(logits[0].astype(mx_module.float32), axis=-1)
    except Exception as error:
        raise PositionFollowupError(f"teacher-forced position trace failed: {type(error).__name__}") from error
    target_tokens = [str(tokenizer.decode([int(token_id)])) for token_id in target_ids]
    target_nll: list[float] = []
    position_trace: list[dict[str, Any]] = []
    for offset, token_id in enumerate(target_ids):
        position_index = len(prompt_ids) + offset - 1
        values = log_probs[position_index]
        if hasattr(values, "tolist"):
            values = values.tolist()
        distribution = [float(value) for value in values]
        if not 0 <= token_id < len(distribution):
            raise PositionFollowupError("target token id is outside the model vocabulary")
        target_log_prob = distribution[token_id]
        if not math.isfinite(target_log_prob) or any(not math.isfinite(value) for value in distribution):
            raise PositionFollowupError("position trace contains a non-finite log probability")
        target_nll.append(round(-target_log_prob, 6))
        top_ids = sorted(range(len(distribution)), key=lambda index: (-distribution[index], index))[:top_k]
        position_trace.append({
            "targetOffset": offset,
            "conditioning": "prompt" if offset == 0 else "prompt-plus-teacher-forced-target-prefix",
            "targetTokenId": int(token_id),
            "targetToken": target_tokens[offset],
            "targetLogProb": round(target_log_prob, 6),
            "targetNll": round(-target_log_prob, 6),
            "targetRankCompetitionTies": 1 + sum(value > target_log_prob for value in distribution),
            "topKTieBreak": "descending-log-probability-then-ascending-token-id",
            "topK": [
                {
                    "tokenId": int(candidate_id),
                    "token": str(tokenizer.decode([int(candidate_id)])),
                    "logProb": round(distribution[candidate_id], 6),
                }
                for candidate_id in top_ids
            ],
        })
    return {
        "prompt": prompt,
        "target": target,
        "promptTokens": len(prompt_ids),
        "targetTokenIds": [int(token_id) for token_id in target_ids],
        "targetTokens": target_tokens,
        "targetNll": target_nll,
        "meanTargetNll": round(sum(target_nll) / len(target_nll), 6),
        "firstTokenRank": position_trace[0]["targetRankCompetitionTies"],
        "firstTokenTop5": position_trace[0]["topK"],
        "targetPositionTrace": position_trace,
        "_renderedPrompt": rendered,
    }


def prepare_position_inputs(tokenizer: Any, prompt: str, target: str) -> tuple[str, list[int], list[int], list[int]]:
    """Tokenize one frozen prompt/target pair and verify append alignment."""
    rendered, prompt_ids = render_and_tokenize(tokenizer, prompt)
    target_ids = encode_text_continuation(tokenizer, target)
    combined_ids = encode_rendered_prompt(tokenizer, rendered + target)
    if combined_ids != prompt_ids + target_ids:
        raise PositionFollowupError("target continuation does not align with the rendered prompt boundary")
    if len(target_ids) != 2:
        raise PositionFollowupError("position trace requires the frozen two-token continuation")
    return rendered, prompt_ids, target_ids, combined_ids


def producer_source_identity(repository_root: Path | None = None) -> dict[str, Any]:
    root = (repository_root or Path(__file__).resolve().parents[2]).resolve()
    records = []
    for relative in PRODUCER_SOURCE_FILES:
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise PositionFollowupError(f"producer source is outside repository: {relative}")
        raw = path.read_bytes()
        records.append({"path": relative, "bytes": len(raw), "sha256": "sha256:" + hashlib.sha256(raw).hexdigest()})
    return {"schema": "aleph-producer-source-identity/0.1.0", "files": records, "filesSha256": digest(records)}


def _candidate(family: str, first: str, second: str) -> str:
    if family == "cv_cv":
        return first + second
    if family == "x_cv_cv":
        return "x" + first + second
    if family == "cv_cv_x":
        return first + second + "x"
    if family == "cv_hyphen_cv":
        return first + "-" + second
    raise PositionFollowupError(f"unknown generator family: {family}")


def _cv_syllables() -> tuple[str, ...]:
    return tuple(onset + vowel for onset in SYLLABLE_ONSETS for vowel in SYLLABLE_VOWELS)


def _candidate_is_valid_for_tokenizers(target: str, tokenizers: Mapping[str, Any]) -> dict[str, Any] | None:
    if not target or any(target.casefold() in prompt.casefold() for prompt in PROMPTS):
        return None
    tokenization: dict[str, Any] = {}
    for name in EXPECTED_MODELS:
        tokenizer = tokenizers.get(name)
        if tokenizer is None:
            raise PositionFollowupError(f"missing tokenizer for {name}")
        try:
            target_ids = encode_text_continuation(tokenizer, target)
            if len(target_ids) != 2:
                return None
            prompt_rows = []
            for prompt in PROMPTS:
                rendered, prompt_ids = render_and_tokenize(tokenizer, prompt)
                combined_ids = encode_rendered_prompt(tokenizer, rendered + target)
                if combined_ids != prompt_ids + target_ids:
                    return None
                prompt_rows.append({
                    "promptId": digest({"prompt": prompt}),
                    "promptDigest": digest({"renderedPrompt": rendered, "promptTokenIds": prompt_ids}),
                    "promptTokenCount": len(prompt_ids),
                    "promptTokenIds": prompt_ids,
                })
        except Exception:
            return None
        tokenization[name] = {"targetTokenIds": target_ids, "promptRows": prompt_rows}
    return tokenization


def generate_target_map(tokenizers: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Create four seeded phonotactic families with exact 2-token coverage.

    Only tokenizer and serialization properties determine acceptance. Model
    outputs or likelihoods are not available to this function.
    """
    used: set[str] = set()
    rows: list[dict[str, Any]] = []
    syllables = _cv_syllables()
    for family in FAMILY_RECIPES:
        family_seed = int.from_bytes(hashlib.sha256(f"{TARGET_SEED}:{family}".encode()).digest()[:8], "big")
        rng = random.Random(family_seed)
        accepted = 0
        attempts = 0
        while accepted < TARGETS_PER_FAMILY and attempts < 500_000:
            attempts += 1
            target = _candidate(family, rng.choice(syllables), rng.choice(syllables))
            if target in used:
                continue
            tokenization = _candidate_is_valid_for_tokenizers(target, tokenizers)
            if tokenization is None:
                continue
            target_id = digest({"generator": TARGET_SEED, "family": family, "ordinal": accepted, "target": target})
            rows.append({
                "targetId": target_id,
                "familyId": family,
                "familyOrdinal": accepted,
                "target": target,
                "generatorSeed": TARGET_SEED,
                "tokenizerCondition": "exactly two continuation tokens and append-boundary stable in all six frozen checkpoint tokenizers for all six prompts",
                "tokenizationByModel": tokenization,
            })
            used.add(target)
            accepted += 1
        if accepted != TARGETS_PER_FAMILY:
            raise PositionFollowupError(f"could not generate {TARGETS_PER_FAMILY} targets for {family} after {attempts} attempts")
    return rows


def _model_identity(model_name: str, path: Path) -> dict[str, Any]:
    path = path.resolve(strict=True)
    files = mlx_adapter.snapshot_files(path)
    snapshot_digest = digest(list(files))
    expected = EXPECTED_SNAPSHOT_DIGESTS[model_name]
    if "sha256:" + snapshot_digest.removeprefix("sha256:") != expected:
        raise PositionFollowupError(f"current snapshot differs from the frozen local inventory for {model_name}")
    weight_bytes, weight_sha = _model_file_identity(path)
    model_revision = mlx_adapter.PINNED_REVISION if model_name == mlx_adapter.PINNED_MODEL else "local-path-unpinned"
    return {
        "modelName": model_name,
        "modelLocator": MODEL_LOCATORS[model_name],
        "modelRevision": model_revision,
        "snapshotFilesDigest": expected,
        "snapshotFiles": list(files),
        "modelFileBytes": weight_bytes,
        "modelFileSha256": "sha256:" + weight_sha,
    }


def prepare_manifest(*, tokenizers: Mapping[str, Any], model_paths: Mapping[str, Path] | None = None) -> dict[str, Any]:
    model_paths = MODEL_PATHS if model_paths is None else model_paths
    if tuple(sorted(tokenizers)) != tuple(sorted(EXPECTED_MODELS)):
        raise PositionFollowupError("the exact six frozen local model tokenizers are required")
    models = [_model_identity(name, model_paths[name]) for name in EXPECTED_MODELS]
    targets = generate_target_map(tokenizers)
    payload = canonicalize({
        "schema": MANIFEST_SCHEMA,
        "createdAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "purpose": "fresh tokenizer-conditioned synthetic diagnostic of token-position NLL and exact generation; finite descriptive replication only",
        "selectionBoundary": "all five prior fixed prefixes are retained; no prefix or target is selected by these run outcomes",
        "targetGenerator": {
            "seed": TARGET_SEED,
            "families": list(FAMILY_RECIPES),
            "targetsPerFamily": TARGETS_PER_FAMILY,
            "excludedHistoricalTargets": list(HISTORICAL_TARGETS),
            "syllableInventory": {"onsets": list(SYLLABLE_ONSETS), "vowels": list(SYLLABLE_VOWELS)},
            "acceptanceUsesModelOutputs": False,
            "acceptanceRule": "each candidate must tokenize to exactly two continuation tokens and preserve context-plus-target append alignment across all six frozen tokenizers and six prompts",
        },
        "design": {
            "referencePrompt": PROMPTS[0],
            "prefixes": list(TARGET_PREFIXES[1:]),
            "prompts": list(PROMPTS),
            "targetCount": len(targets),
            "familyCounts": {family: sum(row["familyId"] == family for row in targets) for family in FAMILY_RECIPES},
            "modelCount": len(models),
            "rowsPerModel": len(targets) * len(PROMPTS),
            "teacherForcedCallsPerModel": len(targets) * len(PROMPTS),
            "generationCallsPerModel": len(targets) * len(PROMPTS),
            "maxTokens": MAX_TOKENS,
            "temperature": 0,
            "tokenizationRule": GENERATION_PROMPT_TOKENIZATION,
            "primaryReadout": "paired per-position target NLL differences for two-token strings against the suffix-only reference",
            "secondaryReadout": "greedy generated output and the unchanged exact-normalized-UTF8 evaluator",
            "logitTrace": "top-five vocabulary tokens at both target positions under teacher forcing, with the second position conditioned on the true first target token",
            "interpretationBoundary": "output-layer token-choice trace only; no hidden-state, attention, causal intervention, or mechanistic claim",
            "independentUnitWarning": "generator families are four synthetic construction blocks; targets and prefixes are nested repeated cells; no population inference or p-values",
        },
        "evaluator": {
            "schema": EVALUATOR_SCHEMA,
            "implementationId": EVALUATOR_IMPLEMENTATION_ID,
            "predicateId": PREDICATE_ID,
            "implementationDigest": evaluator_implementation_digest(),
            "predicateDigest": predicate_digest(),
        },
        "runtime": {"mlx": mlx_adapter.PINNED_MLX_VERSION, "mlxLm": mlx_adapter.PINNED_MLX_LM_VERSION},
        "models": models,
        "producerSource": producer_source_identity(),
        "targets": targets,
    })
    manifest = {"manifestSha256": digest(payload), **payload}
    validate_manifest(manifest, model_paths=model_paths, tokenizers=tokenizers)
    return manifest


def validate_manifest(
    manifest: Mapping[str, Any],
    *,
    check_producer_source: bool = True,
    model_paths: Mapping[str, Path] | None = None,
    tokenizers: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate both the manifest digest and its frozen design invariants.

    A recomputed outer digest alone is not sufficient.  The exact six-model,
    64-target, five-prefix grid and tokenizer-only target map are part of the
    public contract and are checked independently here.
    """
    payload = {key: value for key, value in manifest.items() if key != "manifestSha256"}
    if manifest.get("schema") != MANIFEST_SCHEMA or digest(payload) != manifest.get("manifestSha256"):
        raise PositionFollowupError("target manifest digest or schema is invalid")
    if manifest.get("scientificUse") is not False or manifest.get("syntheticOnly") is not True or manifest.get("countsTowardScientificDenominator") is not False:
        raise PositionFollowupError("position follow-up manifest must remain synthetic-only")
    design = manifest.get("design")
    generator = manifest.get("targetGenerator")
    if not isinstance(design, Mapping) or not isinstance(generator, Mapping):
        raise PositionFollowupError("manifest design or target generator is missing")
    if tuple(design.get("prompts", ())) != PROMPTS or tuple(design.get("prefixes", ())) != TARGET_PREFIXES[1:]:
        raise PositionFollowupError("manifest does not contain the exact frozen prompt grid")
    if generator.get("seed") != TARGET_SEED or generator.get("families") != list(FAMILY_RECIPES):
        raise PositionFollowupError("manifest target generator identity changed")
    if generator.get("targetsPerFamily") != TARGETS_PER_FAMILY or generator.get("excludedHistoricalTargets") != list(HISTORICAL_TARGETS) or generator.get("acceptanceUsesModelOutputs") is not False:
        raise PositionFollowupError("manifest target acceptance rule changed")
    if generator.get("acceptanceRule") != "each candidate must tokenize to exactly two continuation tokens and preserve context-plus-target append alignment across all six frozen tokenizers and six prompts":
        raise PositionFollowupError("manifest tokenizer-only acceptance rule changed")
    models = manifest.get("models")
    if not isinstance(models, list) or len(models) != len(EXPECTED_MODELS) or any(not isinstance(item, Mapping) or not isinstance(item.get("modelName"), str) for item in models):
        raise PositionFollowupError("manifest must identify the exact six frozen checkpoints")
    if tuple(item["modelName"] for item in models) != EXPECTED_MODELS:
        raise PositionFollowupError("manifest must identify the exact six frozen checkpoints")
    by_name = {item["modelName"]: item for item in models}
    if set(by_name) != set(EXPECTED_MODELS):
        raise PositionFollowupError("manifest model identities are duplicated or incomplete")
    if model_paths is not None and set(model_paths) != set(EXPECTED_MODELS):
        raise PositionFollowupError("runtime model path map does not contain the exact six frozen checkpoints")
    for name, model in by_name.items():
        if model.get("snapshotFilesDigest") != EXPECTED_SNAPSHOT_DIGESTS[name] or not is_digest(model.get("snapshotFilesDigest")):
            raise PositionFollowupError(f"manifest snapshot identity is invalid for {name}")
        if model.get("modelLocator") != MODEL_LOCATORS[name]:
            raise PositionFollowupError(f"manifest portable model locator differs from the frozen local inventory for {name}")
        if model.get("modelRevision") != (mlx_adapter.PINNED_REVISION if name == mlx_adapter.PINNED_MODEL else "local-path-unpinned"):
            raise PositionFollowupError(f"manifest model revision identity is invalid for {name}")
        snapshot_files = model.get("snapshotFiles")
        if not isinstance(snapshot_files, list) or digest(snapshot_files) != model.get("snapshotFilesDigest"):
            raise PositionFollowupError(f"manifest snapshot-file list differs from its digest for {name}")
        if type(model.get("modelFileBytes")) is not int or model["modelFileBytes"] <= 0 or not is_digest(model.get("modelFileSha256")):
            raise PositionFollowupError(f"manifest weight identity is invalid for {name}")
    targets = manifest.get("targets")
    if not isinstance(targets, list) or len(targets) != len(FAMILY_RECIPES) * TARGETS_PER_FAMILY:
        raise PositionFollowupError("manifest target map must contain exactly 64 targets")
    seen_ids: set[str] = set()
    seen_values: set[str] = set()
    family_ordinals: dict[str, list[int]] = {family: [] for family in FAMILY_RECIPES}
    for target in targets:
        if not isinstance(target, Mapping):
            raise PositionFollowupError("manifest target row is malformed")
        value = target.get("target")
        family = target.get("familyId")
        ordinal = target.get("familyOrdinal")
        if family not in FAMILY_RECIPES or type(ordinal) is not int or not isinstance(value, str) or not value:
            raise PositionFollowupError("manifest target family, ordinal, or value is invalid")
        if not is_digest(target.get("targetId")) or target.get("generatorSeed") != TARGET_SEED or target.get("targetId") != digest({"generator": TARGET_SEED, "family": family, "ordinal": ordinal, "target": value}):
            raise PositionFollowupError("manifest target identity does not match its generator inputs")
        syllables = set(_cv_syllables())
        valid_shape = (
            (family == "cv_cv" and len(value) == 4 and value[:2] in syllables and value[2:] in syllables)
            or (family == "x_cv_cv" and len(value) == 5 and value[0] == "x" and value[1:3] in syllables and value[3:] in syllables)
            or (family == "cv_cv_x" and len(value) == 5 and value[-1] == "x" and value[:2] in syllables and value[2:4] in syllables)
            or (family == "cv_hyphen_cv" and len(value) == 5 and value[2] == "-" and value[:2] in syllables and value[3:] in syllables)
        )
        if not valid_shape:
            raise PositionFollowupError("manifest target does not match its declared synthetic family recipe")
        if target["targetId"] in seen_ids or value in seen_values:
            raise PositionFollowupError("manifest target IDs or values are duplicated")
        if any(value.casefold() in prompt.casefold() for prompt in PROMPTS):
            raise PositionFollowupError("manifest target is visible in a fixed prompt")
        token_map = target.get("tokenizationByModel")
        if not isinstance(token_map, Mapping) or set(token_map) != set(EXPECTED_MODELS):
            raise PositionFollowupError("manifest target lacks all six frozen tokenizer records")
        for name, token_row in token_map.items():
            if not isinstance(token_row, Mapping) or not isinstance(token_row.get("targetTokenIds"), list) or len(token_row["targetTokenIds"]) != 2:
                raise PositionFollowupError(f"manifest target is not two tokens for {name}")
            if any(type(token_id) is not int or token_id < 0 for token_id in token_row["targetTokenIds"]):
                raise PositionFollowupError(f"manifest target token IDs are invalid for {name}")
            prompt_rows = token_row.get("promptRows")
            if not isinstance(prompt_rows, list) or len(prompt_rows) != len(PROMPTS):
                raise PositionFollowupError(f"manifest target prompt tokenizer rows are incomplete for {name}")
            if [row.get("promptId") for row in prompt_rows if isinstance(row, Mapping)] != [digest({"prompt": prompt}) for prompt in PROMPTS]:
                raise PositionFollowupError(f"manifest target prompt tokenizer identities differ for {name}")
            for prompt_row in prompt_rows:
                if not isinstance(prompt_row, Mapping) or not is_digest(prompt_row.get("promptDigest")) or type(prompt_row.get("promptTokenCount")) is not int or prompt_row["promptTokenCount"] < 1 or not isinstance(prompt_row.get("promptTokenIds"), list) or len(prompt_row["promptTokenIds"]) != prompt_row["promptTokenCount"] or any(type(token_id) is not int or token_id < 0 for token_id in prompt_row["promptTokenIds"]):
                    raise PositionFollowupError(f"manifest prompt tokenization evidence is malformed for {name}")
        seen_ids.add(target["targetId"])
        seen_values.add(value)
        family_ordinals[family].append(ordinal)
    if any(sorted(family_ordinals[family]) != list(range(TARGETS_PER_FAMILY)) for family in FAMILY_RECIPES):
        raise PositionFollowupError("manifest family ordinals are not complete and unique")
    if [(target["familyId"], target["familyOrdinal"]) for target in targets] != [(family, ordinal) for family in FAMILY_RECIPES for ordinal in range(TARGETS_PER_FAMILY)]:
        raise PositionFollowupError("manifest target order differs from the frozen family/ordinal traversal")
    if seen_values & set(HISTORICAL_TARGETS):
        raise PositionFollowupError("manifest target map overlaps the earlier fixed target grid")
    expected_counts = {family: TARGETS_PER_FAMILY for family in FAMILY_RECIPES}
    if design.get("targetCount") != len(targets) or design.get("familyCounts") != expected_counts or design.get("modelCount") != len(EXPECTED_MODELS):
        raise PositionFollowupError("manifest declared counts differ from its target/model map")
    if design.get("rowsPerModel") != len(targets) * len(PROMPTS):
        raise PositionFollowupError("manifest per-model row count differs from the frozen grid")
    if design.get("generationCallsPerModel") != len(targets) * len(PROMPTS) or design.get("teacherForcedCallsPerModel") != len(targets) * len(PROMPTS):
        raise PositionFollowupError("manifest model-call budget differs from the frozen row grid")
    if design.get("temperature") != 0 or design.get("maxTokens") != MAX_TOKENS or design.get("tokenizationRule") != GENERATION_PROMPT_TOKENIZATION:
        raise PositionFollowupError("manifest model decoding or tokenization rules changed")
    evaluator = manifest.get("evaluator")
    if not isinstance(evaluator, Mapping) or evaluator.get("schema") != EVALUATOR_SCHEMA or evaluator.get("implementationId") != EVALUATOR_IMPLEMENTATION_ID or evaluator.get("predicateId") != PREDICATE_ID or evaluator.get("implementationDigest") != evaluator_implementation_digest() or evaluator.get("predicateDigest") != predicate_digest():
        raise PositionFollowupError("manifest evaluator identity is invalid")
    runtime = manifest.get("runtime")
    if not isinstance(runtime, Mapping) or runtime.get("mlx") != mlx_adapter.PINNED_MLX_VERSION or runtime.get("mlxLm") != mlx_adapter.PINNED_MLX_LM_VERSION:
        raise PositionFollowupError("manifest runtime does not match the pinned MLX environment")
    if check_producer_source and manifest.get("producerSource") != producer_source_identity():
        raise PositionFollowupError("manifest producer source identity mismatch")
    if tokenizers is not None and manifest.get("targets") != generate_target_map(tokenizers):
        raise PositionFollowupError("manifest target map differs from deterministic tokenizer-only regeneration")
    return {"valid": True, "manifestSha256": manifest["manifestSha256"], "models": len(models), "targets": len(targets), "rowsPerModel": len(targets) * len(PROMPTS)}


def validate_model_tokenizer(manifest: Mapping[str, Any], model_name: str, tokenizer: Any) -> dict[str, Any]:
    """Recheck one loaded model's exact target and prompt tokenization map."""
    if model_name not in EXPECTED_MODELS:
        raise PositionFollowupError(f"unregistered model tokenizer: {model_name}")
    target_count = 0
    for target in manifest["targets"]:
        token_row = target["tokenizationByModel"][model_name]
        target_ids = encode_text_continuation(tokenizer, target["target"])
        if target_ids != token_row["targetTokenIds"] or len(target_ids) != 2:
            raise PositionFollowupError(f"loaded model tokenizer changed target IDs for {model_name}")
        for prompt, prompt_row in zip(PROMPTS, token_row["promptRows"], strict=True):
            rendered, prompt_ids = render_and_tokenize(tokenizer, prompt)
            combined_ids = encode_rendered_prompt(tokenizer, rendered + target["target"])
            if combined_ids != prompt_ids + target_ids:
                raise PositionFollowupError(f"loaded model tokenizer changed prompt/target boundary for {model_name}")
            if prompt_row["promptTokenIds"] != prompt_ids or prompt_row["promptTokenCount"] != len(prompt_ids) or prompt_row["promptDigest"] != digest({"renderedPrompt": rendered, "promptTokenIds": prompt_ids}):
                raise PositionFollowupError(f"loaded model tokenizer changed the frozen prompt trace for {model_name}")
        target_count += 1
    return {"valid": True, "modelName": model_name, "targetCount": target_count, "promptCount": len(PROMPTS)}


def _visible_answer(raw_text: str) -> tuple[str, bool]:
    if "<think>" not in raw_text:
        return raw_text.strip(), False
    _, separator, suffix = raw_text.partition("</think>")
    return (suffix.strip() if separator else ""), True


def run_model_artifact(
    *, manifest: Mapping[str, Any], model_name: str, model: Any, tokenizer: Any,
    mx_module: Any, nn_module: Any, mlx_lm_module: Any,
    setup_accounting: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    validate_manifest(manifest, model_paths=MODEL_PATHS)
    model_spec = next((item for item in manifest.get("models", []) if item.get("modelName") == model_name), None)
    if not isinstance(model_spec, Mapping):
        raise PositionFollowupError(f"model is absent from frozen manifest: {model_name}")
    model_path = MODEL_PATHS[model_name]
    if digest(list(mlx_adapter.snapshot_files(model_path))) != model_spec["snapshotFilesDigest"]:
        raise PositionFollowupError("current model snapshot differs from target manifest")
    validate_model_tokenizer(manifest, model_name, tokenizer)
    sampler = mlx_lm_module.make_sampler(temp=0)
    rows: list[dict[str, Any]] = []
    started_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for target in manifest["targets"]:
        for prompt in PROMPTS:
            base = {
                "rowId": digest({"modelName": model_name, "targetId": target["targetId"], "prompt": prompt}),
                "modelName": model_name,
                "targetId": target["targetId"],
                "familyId": target["familyId"],
                "target": target["target"],
                "prompt": prompt,
                "promptRole": "reference" if prompt == PROMPTS[0] else "fixed-prefix",
                "promptTargetVisibility": "target-blind",
                "generationCallCount": 0,
                "teacherForcedCallCount": 0,
                "generationInputTokens": 0,
                "teacherForcedInputTokens": 0,
                "teacherForcedPromptTokens": 0,
                "teacherForcedTargetTokens": 0,
                "generationStatus": "failed",
                "diagnosticStatus": "failed",
            }
            generation_wall = diagnostic_wall = 0.0
            failure: dict[str, Any] = {}
            try:
                rendered, prompt_ids = render_and_tokenize(tokenizer, prompt)
                base["renderedPrompt"] = rendered
                base["renderedPromptDigest"] = digest({"renderedPrompt": rendered})
                base["promptTokens"] = len(prompt_ids)
                base["promptTokenIds"] = prompt_ids
                base["generationInputTokens"] = len(prompt_ids)
                base["generationCallCount"] = 1
                generation_started = time.monotonic()
                try:
                    parts = list(mlx_lm_module.stream_generate(
                        model, tokenizer, prompt=rendered, max_tokens=MAX_TOKENS, sampler=sampler
                    ))
                finally:
                    generation_wall = time.monotonic() - generation_started
                if not parts:
                    raise PositionFollowupError("stream_generate returned no response parts")
                prompt_token_counts = [getattr(part, "prompt_tokens", None) for part in parts]
                if any(count is not None and int(count) != len(prompt_ids) for count in prompt_token_counts):
                    raise PositionFollowupError("mlx-lm reported prompt tokens differ from tokenized prompt")
                raw_text = "".join(str(part.text) for part in parts)
                visible_text, think_redacted = _visible_answer(raw_text)
                expected = target["target"]
                evaluation = evaluate_receipt(expected=expected, observed=visible_text, target_id=target["targetId"])
                matched_token_ids = [int(part.token) for part in parts if getattr(part, "token", None) is not None] if evaluation["matched"] and not think_redacted else []
                if evaluation["matched"] and not think_redacted and len(matched_token_ids) != len(parts):
                    raise PositionFollowupError("matching generation is missing emitted token IDs")
                base.update({
                    "generationStatus": "completed",
                    "generationTokenCount": len(parts),
                    "finishReason": str(parts[-1].finish_reason),
                    "adapterPromptTokenCounts": prompt_token_counts,
                    "rawOutputDigest": digest({"rawOutput": raw_text}),
                    "visibleOutputDigest": digest({"visibleOutput": visible_text}),
                    "thinkTagRedacted": think_redacted,
                    "evaluatorReceipt": evaluation,
                    "matched": evaluation["matched"],
                    "outputRedacted": not evaluation["matched"],
                    "redactedOutputStatus": None if evaluation["matched"] else "terminal-nonmatch-output-digest-only",
                })
                if evaluation["matched"]:
                    base["visibleOutput"] = visible_text
                    if think_redacted:
                        base["generationTokenIdsRedacted"] = True
                        base["generationTokenIdsRedactionReason"] = "think-tagged-raw-output"
                    else:
                        base["generationTokenIds"] = matched_token_ids
                else:
                    base["generationTokenIdsRedacted"] = True
                    base["generationTokenIdsRedactionReason"] = "terminal-nonmatch-output"
            except Exception as error:
                failure["generation"] = {"type": type(error).__name__, "messageDigest": digest({"message": str(error)[:500]})}

            try:
                diagnostic_started = time.monotonic()
                prepared_inputs = prepare_position_inputs(tokenizer, prompt, target["target"])
                if base.get("renderedPrompt") is not None and base["renderedPrompt"] != prepared_inputs[0]:
                    raise PositionFollowupError("generation and teacher-forced renderings differ for the same query")
                base["renderedPrompt"] = prepared_inputs[0]
                base["renderedPromptDigest"] = digest({"renderedPrompt": prepared_inputs[0]})
                base["promptTokens"] = len(prepared_inputs[1])
                base["promptTokenIds"] = prepared_inputs[1]
                base["teacherForcedPromptTokens"] = len(prepared_inputs[1])
                base["teacherForcedTargetTokens"] = len(prepared_inputs[2])
                base["teacherForcedInputTokens"] = len(prepared_inputs[3])
                base["teacherForcedCallCount"] = 1
                score = score_position_trace(model, tokenizer, prompt, target["target"], mx_module=mx_module, nn_module=nn_module, top_k=5, prepared_inputs=prepared_inputs)
                if len(score["targetTokenIds"]) != 2 or len(score["targetNll"]) != 2:
                    raise PositionFollowupError("target token count changed after frozen tokenizer validation")
                base.update({
                    "diagnosticStatus": "completed",
                    "diagnosticPromptTokens": score["promptTokens"],
                    "targetTokenIds": score["targetTokenIds"],
                    "targetTokens": score["targetTokens"],
                    "targetNll": score["targetNll"],
                    "targetPositionTrace": score["targetPositionTrace"],
                    "meanTargetNll": score["meanTargetNll"],
                    "firstTokenRank": score["firstTokenRank"],
                    "firstTokenTop5": score["firstTokenTop5"],
                })
            except Exception as error:
                failure["diagnostic"] = {"type": type(error).__name__, "messageDigest": digest({"message": str(error)[:500]})}
            finally:
                diagnostic_wall = time.monotonic() - diagnostic_started
            base["generationWallSeconds"] = round(generation_wall, 6)
            base["diagnosticWallSeconds"] = round(diagnostic_wall, 6)
            base["wallSeconds"] = round(base["generationWallSeconds"] + base["diagnosticWallSeconds"], 6)
            base["status"] = "completed" if base["generationStatus"] == "completed" and base["diagnosticStatus"] == "completed" else "failed"
            if failure:
                base["failure"] = failure
            rows.append(canonicalize(base))

    model_payload = canonicalize({
        "schema": SCHEMA,
        "executionId": str(uuid.uuid4()),
        "createdAt": started_at,
        "completedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "scientificUse": False,
        "syntheticOnly": True,
        "countsTowardScientificDenominator": False,
        "failureInclusive": True,
        "denominatorDefinition": "all frozen target-by-prompt rows, including execution failures and exact-match nonmatches",
        "scope": "fresh tokenizer-conditioned synthetic position diagnostic; no population inference",
        "manifestSha256": manifest["manifestSha256"],
        "evaluator": dict(manifest["evaluator"]),
        "setupAccounting": canonicalize(dict(setup_accounting or {
            "measurementScope": "direct injected-model runner; external runtime/model-load time unavailable",
        })),
        "model": dict(model_spec),
        "runtime": {
            "mlx": str(importlib.metadata.version("mlx")),
            "mlxLm": str(importlib.metadata.version("mlx-lm")),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "temperature": 0,
            "maxTokens": MAX_TOKENS,
        },
        "producerSource": producer_source_identity(),
        "rows": rows,
        "summary": {
            "plannedRows": len(manifest["targets"]) * len(PROMPTS),
            "completedRows": sum(row["status"] == "completed" for row in rows),
            "failedRows": sum(row["status"] == "failed" for row in rows),
            "generationCompleted": sum(row["generationStatus"] == "completed" for row in rows),
            "generationFailures": sum(row["generationStatus"] != "completed" for row in rows),
            "diagnosticsCompleted": sum(row["diagnosticStatus"] == "completed" for row in rows),
            "diagnosticFailures": sum(row["diagnosticStatus"] != "completed" for row in rows),
            "exactMatches": sum(row.get("matched") is True for row in rows),
            "exactEvaluatedNonmatches": sum(row.get("matched") is False for row in rows),
            "exactUnevaluatedRows": sum(row["generationStatus"] != "completed" for row in rows),
            "generationCalls": sum(row["generationCallCount"] for row in rows),
            "teacherForcedCalls": sum(row["teacherForcedCallCount"] for row in rows),
            "generationInputTokens": sum(int(row.get("generationInputTokens", 0)) for row in rows),
            "generationOutputTokens": sum(int(row.get("generationTokenCount", 0)) for row in rows),
            "teacherForcedInputTokens": sum(int(row.get("teacherForcedInputTokens", 0)) for row in rows),
            "wallSeconds": round(sum(row["wallSeconds"] for row in rows), 6),
        },
    })
    return {"receiptSha256": digest(model_payload), **model_payload}


def _verify_model_artifact(artifact: Mapping[str, Any], *, manifest: Mapping[str, Any] | None = None) -> dict[str, Any]:
    artifact = dict(artifact)
    if artifact.get("schema") != SCHEMA or artifact.get("scientificUse") is not False or artifact.get("syntheticOnly") is not True:
        raise PositionFollowupError("unexpected or scientifically marked receipt")
    if artifact.get("countsTowardScientificDenominator") is not False or not isinstance(artifact.get("executionId"), str):
        raise PositionFollowupError("receipt must be execution-bound and excluded from scientific denominators")
    if artifact.get("failureInclusive") is not True or artifact.get("denominatorDefinition") != "all frozen target-by-prompt rows, including execution failures and exact-match nonmatches":
        raise PositionFollowupError("receipt denominator must retain exact mismatches and execution failures")
    setup = artifact.get("setupAccounting")
    if not isinstance(setup, Mapping):
        raise PositionFollowupError("receipt setup accounting is missing")
    for field in ("tokenizerMapLoadAndVerificationWallSeconds", "modelLoadWallSeconds", "executionElapsedBeforeReceiptWriteSeconds"):
        if field in setup and (type(setup[field]) not in (int, float) or not math.isfinite(setup[field]) or setup[field] < 0):
            raise PositionFollowupError("receipt setup wall-time accounting is invalid")
    try:
        uuid.UUID(artifact["executionId"])
    except (ValueError, TypeError, AttributeError) as error:
        raise PositionFollowupError("receipt execution ID is invalid") from error
    expected = digest({key: value for key, value in artifact.items() if key != "receiptSha256"})
    if artifact.get("receiptSha256") != expected:
        raise PositionFollowupError("receipt self-excluding digest mismatch")
    if artifact.get("producerSource") != producer_source_identity():
        raise PositionFollowupError("receipt producer source identity mismatch")
    rows = artifact.get("rows")
    if not isinstance(rows, list) or not rows:
        raise PositionFollowupError("receipt rows must be a non-empty list")
    model_identity = artifact.get("model")
    if not isinstance(model_identity, Mapping):
        raise PositionFollowupError("receipt model identity is missing")
    model_name = model_identity.get("modelName")
    if manifest is not None:
        validate_manifest(manifest)
        if artifact.get("manifestSha256") != manifest.get("manifestSha256"):
            raise PositionFollowupError("receipt is bound to a different target manifest")
        if artifact.get("evaluator") != manifest.get("evaluator"):
            raise PositionFollowupError("receipt evaluator identity differs from the frozen manifest")
        model_specs = {item["modelName"]: item for item in manifest["models"]}
        if model_name not in model_specs or artifact.get("model") != model_specs[model_name]:
            raise PositionFollowupError("receipt model identity differs from the frozen manifest")
        runtime = artifact.get("runtime")
        if not isinstance(runtime, Mapping) or runtime.get("mlx") != mlx_adapter.PINNED_MLX_VERSION or runtime.get("mlxLm") != mlx_adapter.PINNED_MLX_LM_VERSION or runtime.get("temperature") != 0 or runtime.get("maxTokens") != MAX_TOKENS:
            raise PositionFollowupError("receipt runtime differs from the pinned MLX runtime")
    expected_rows = {(target["targetId"], prompt) for target in manifest["targets"] for prompt in PROMPTS} if manifest else None
    target_map = {target["targetId"]: target for target in manifest["targets"]} if manifest else {}
    seen: set[tuple[str, str]] = set()
    for row in rows:
        if not isinstance(row, Mapping):
            raise PositionFollowupError("receipt row is malformed")
        if row.get("modelName") != model_name or row.get("promptTargetVisibility") != "target-blind":
            raise PositionFollowupError("row model identity or visibility mismatch")
        if row.get("prompt") not in PROMPTS or row.get("promptRole") != ("reference" if row.get("prompt") == PROMPTS[0] else "fixed-prefix"):
            raise PositionFollowupError("row prompt role differs from the frozen prompt grid")
        if manifest is not None:
            target = target_map.get(row.get("targetId"))
            if target is None or row.get("target") != target["target"] or row.get("familyId") != target["familyId"]:
                raise PositionFollowupError("receipt target/family binding differs from the manifest")
        if manifest is not None and row.get("rowId") != digest({"modelName": model_name, "targetId": row.get("targetId"), "prompt": row.get("prompt")}):
            raise PositionFollowupError("row ID differs from its frozen model-target-prompt identity")
        if row.get("generationStatus") not in {"completed", "failed"} or row.get("diagnosticStatus") not in {"completed", "failed"}:
            raise PositionFollowupError("row has invalid phase status")
        if row.get("generationCallCount") not in {0, 1} or row.get("teacherForcedCallCount") not in {0, 1}:
            raise PositionFollowupError("row call accounting is invalid")
        if row["generationStatus"] == "completed":
            evaluator = row.get("evaluatorReceipt")
            if not isinstance(evaluator, Mapping) or evaluator.get("targetId") != row.get("targetId"):
                raise PositionFollowupError("completed generation lacks target-bound evaluator receipt")
            if evaluator.get("matched") is not row.get("matched"):
                raise PositionFollowupError("generation match differs from evaluator receipt")
            evaluator_body = {key: value for key, value in evaluator.items() if key != "receiptDigest"}
            if evaluator.get("receiptDigest") != digest(evaluator_body) or evaluator.get("schema") != EVALUATOR_SCHEMA or evaluator.get("implementationId") != EVALUATOR_IMPLEMENTATION_ID or evaluator.get("predicateId") != PREDICATE_ID:
                raise PositionFollowupError("generation evaluator receipt digest or identity is invalid")
            if not is_digest(evaluator.get("expectedDigest")) or not is_digest(evaluator.get("observedDigest")):
                raise PositionFollowupError("generation evaluator receipt lacks valid content digests")
            if manifest is not None:
                target = target_map.get(row.get("targetId"))
                if target is None or evaluator.get("expectedDigest") != digest({"expected": target["target"]}):
                    raise PositionFollowupError("evaluator receipt is not bound to the frozen target")
                if row.get("target") != target["target"] or row.get("familyId") != target["familyId"]:
                    raise PositionFollowupError("receipt row target or family differs from the manifest")
            if row.get("generationCallCount") != 1:
                raise PositionFollowupError("completed generation must carry one charged call")
            if type(row.get("generationTokenCount")) is not int or row["generationTokenCount"] < 1:
                raise PositionFollowupError("completed generation token accounting is invalid")
            if row["generationTokenCount"] > MAX_TOKENS or not isinstance(row.get("finishReason"), str) or not isinstance(row.get("thinkTagRedacted"), bool):
                raise PositionFollowupError("completed generation stop or token-cap evidence is invalid")
            prompt_counts = row.get("adapterPromptTokenCounts")
            if not isinstance(prompt_counts, list) or len(prompt_counts) != row["generationTokenCount"] or any(count is not None and (type(count) is not int or count != row.get("promptTokens")) for count in prompt_counts):
                raise PositionFollowupError("adapter prompt-token accounting differs from the frozen query")
            if row.get("matched") is True and (not isinstance(row.get("visibleOutput"), str) or row.get("outputRedacted") is not False):
                raise PositionFollowupError("matching output must be preserved with its evaluator result")
            if row.get("matched") is True and evaluator.get("observedDigest") != digest({"observed": row["visibleOutput"]}):
                raise PositionFollowupError("preserved matching output differs from the evaluator receipt")
            if row.get("matched") is True and row.get("thinkTagRedacted") is True:
                if "generationTokenIds" in row or row.get("generationTokenIdsRedacted") is not True or row.get("generationTokenIdsRedactionReason") != "think-tagged-raw-output":
                    raise PositionFollowupError("think-tagged generation token IDs must remain redacted")
            elif row.get("matched") is True and (not isinstance(row.get("generationTokenIds"), list) or len(row["generationTokenIds"]) != row["generationTokenCount"] or "generationTokenIdsRedacted" in row):
                raise PositionFollowupError("matching generation token IDs are missing or improperly redacted")
            if row.get("matched") is False and ("visibleOutput" in row or row.get("outputRedacted") is not True):
                raise PositionFollowupError("nonmatching output must remain redacted")
            if row.get("matched") is False and ("generationTokenIds" in row or row.get("generationTokenIdsRedacted") is not True or row.get("generationTokenIdsRedactionReason") != "terminal-nonmatch-output"):
                raise PositionFollowupError("nonmatching generation token IDs must remain redacted")
            if not is_digest(row.get("rawOutputDigest")) or not is_digest(row.get("visibleOutputDigest")):
                raise PositionFollowupError("generation output digests are invalid")
            if row.get("matched") is True and row["visibleOutputDigest"] != digest({"visibleOutput": row["visibleOutput"]}):
                raise PositionFollowupError("preserved matching output digest is invalid")
        elif row.get("matched") is not None or "evaluatorReceipt" in row:
            raise PositionFollowupError("failed generation cannot carry an evaluator result")
        if row["diagnosticStatus"] == "completed":
            nll = row.get("targetNll")
            token_ids = row.get("targetTokenIds")
            position_trace = row.get("targetPositionTrace")
            if not isinstance(nll, list) or len(nll) != 2 or not isinstance(token_ids, list) or len(token_ids) != 2 or not isinstance(position_trace, list) or len(position_trace) != 2:
                raise PositionFollowupError("completed diagnostic is not a two-token continuation")
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in nll):
                raise PositionFollowupError("target NLL contains non-finite values")
            if any(type(token_id) is not int or token_id < 0 for token_id in token_ids) or not isinstance(row.get("targetTokens"), list) or len(row["targetTokens"]) != 2 or any(not isinstance(token, str) for token in row["targetTokens"]):
                raise PositionFollowupError("diagnostic target token identity is invalid")
            if row.get("meanTargetNll") != round(sum(nll) / len(nll), 6):
                raise PositionFollowupError("mean target NLL differs from token-position values")
            for offset, position in enumerate(position_trace):
                if not isinstance(position, Mapping) or position.get("targetOffset") != offset or position.get("targetTokenId") != token_ids[offset] or position.get("targetNll") != nll[offset]:
                    raise PositionFollowupError("token-position trace differs from the scored target sequence")
                if position.get("targetLogProb") != -position.get("targetNll"):
                    raise PositionFollowupError("token-position log probability differs from NLL")
                if position.get("conditioning") != ("prompt" if offset == 0 else "prompt-plus-teacher-forced-target-prefix"):
                    raise PositionFollowupError("token-position trace has an invalid conditioning description")
                top_k = position.get("topK")
                if not isinstance(top_k, list) or len(top_k) != 5 or position.get("topKTieBreak") != "descending-log-probability-then-ascending-token-id":
                    raise PositionFollowupError("token-position top-five evidence is incomplete")
                if any(not isinstance(candidate, Mapping) or type(candidate.get("tokenId")) is not int or not isinstance(candidate.get("token"), str) or type(candidate.get("logProb")) not in (int, float) or not math.isfinite(candidate["logProb"]) for candidate in top_k):
                    raise PositionFollowupError("token-position top-five candidate is malformed")
                if len({candidate["tokenId"] for candidate in top_k}) != 5:
                    raise PositionFollowupError("token-position top-five candidate IDs are duplicated")
                if type(position.get("targetRankCompetitionTies")) is not int or position["targetRankCompetitionTies"] < 1:
                    raise PositionFollowupError("token-position target rank is invalid")
            if row.get("firstTokenTop5") != position_trace[0]["topK"] or row.get("firstTokenRank") != position_trace[0]["targetRankCompetitionTies"]:
                raise PositionFollowupError("first-token summary differs from token-position trace")
            if row.get("teacherForcedCallCount") != 1:
                raise PositionFollowupError("completed diagnostic must carry one charged call")
            if manifest is not None:
                target = target_map.get(row.get("targetId"))
                if target is None or row.get("target") != target["target"] or row.get("familyId") != target["familyId"] or token_ids != target["tokenizationByModel"][model_name]["targetTokenIds"]:
                    raise PositionFollowupError("diagnostic target/token IDs differ from the frozen manifest")
        elif row.get("targetNll") is not None:
            raise PositionFollowupError("failed diagnostic cannot carry target NLL values")
        expected_status = "completed" if row["generationStatus"] == "completed" and row["diagnosticStatus"] == "completed" else "failed"
        if row.get("status") != expected_status:
            raise PositionFollowupError("row status is not failure-inclusive across both phases")
        if row.get("generationCallCount") != (1 if row.get("generationStatus") == "completed" else row.get("generationCallCount")) or row.get("teacherForcedCallCount") != (1 if row.get("diagnosticStatus") == "completed" else row.get("teacherForcedCallCount")):
            raise PositionFollowupError("completed phase call accounting is invalid")
        for field in ("generationCallCount", "teacherForcedCallCount"):
            if type(row.get(field)) is not int or row[field] not in {0, 1}:
                raise PositionFollowupError("failed phase call accounting is invalid")
        for field in ("generationInputTokens", "teacherForcedInputTokens", "teacherForcedPromptTokens", "teacherForcedTargetTokens"):
            if type(row.get(field)) is not int or row[field] < 0:
                raise PositionFollowupError("input token accounting is invalid")
        if row["generationCallCount"] == 0 and row["generationInputTokens"] != 0:
            raise PositionFollowupError("unattempted generation has nonzero input tokens")
        if row["generationCallCount"] == 1 and row["generationInputTokens"] < 1:
            raise PositionFollowupError("attempted generation lacks input tokens")
        if row["teacherForcedCallCount"] == 0 and (row["teacherForcedInputTokens"] != 0 or row["teacherForcedPromptTokens"] != 0 or row["teacherForcedTargetTokens"] != 0):
            raise PositionFollowupError("unattempted diagnostic has nonzero input tokens")
        if row["teacherForcedCallCount"] == 1 and (row["teacherForcedInputTokens"] < 1 or row["teacherForcedPromptTokens"] < 1):
            raise PositionFollowupError("attempted diagnostic lacks input tokens")
        if row["generationStatus"] == "completed" and row["generationInputTokens"] != row.get("promptTokens"):
            raise PositionFollowupError("generation input token total differs from the recorded prompt")
        if row["diagnosticStatus"] == "completed" and (row["teacherForcedInputTokens"] != row["teacherForcedPromptTokens"] + row["teacherForcedTargetTokens"] or row["teacherForcedTargetTokens"] != 2 or row["teacherForcedPromptTokens"] != row.get("promptTokens")):
            raise PositionFollowupError("teacher-forced input token total differs from the recorded prompt/target")
        for field in ("wallSeconds", "generationWallSeconds", "diagnosticWallSeconds"):
            value = row.get(field)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise PositionFollowupError("row wall-time accounting is invalid")
        if round(float(row["generationWallSeconds"]) + float(row["diagnosticWallSeconds"]), 6) != round(float(row["wallSeconds"]), 6):
            raise PositionFollowupError("row wall-time total differs from its phase times")
        if manifest is not None:
            target = target_map.get(row.get("targetId"))
            if target is None or row.get("target") != target["target"] or row.get("familyId") != target["familyId"]:
                raise PositionFollowupError("receipt target/family binding differs from the manifest")
            prompt_row = next((item for item in target["tokenizationByModel"][model_name]["promptRows"] if item["promptId"] == digest({"prompt": row["prompt"]})), None)
            if prompt_row is None:
                raise PositionFollowupError("receipt prompt is absent from the frozen tokenizer record")
            if "promptTokenIds" in row and (row["promptTokenIds"] != prompt_row["promptTokenIds"] or row.get("promptTokens") != prompt_row["promptTokenCount"]):
                raise PositionFollowupError("receipt prompt token IDs differ from the frozen tokenizer record")
            if (row["generationStatus"] == "completed" or row["diagnosticStatus"] == "completed") and "promptTokenIds" not in row:
                raise PositionFollowupError("completed model call is missing prompt token IDs")
        if row["generationStatus"] == "completed" or row["diagnosticStatus"] == "completed":
            if not isinstance(row.get("renderedPrompt"), str) or row.get("renderedPromptDigest") != digest({"renderedPrompt": row["renderedPrompt"]}) or type(row.get("promptTokens")) is not int or row["promptTokens"] < 1 or not isinstance(row.get("promptTokenIds"), list) or len(row["promptTokenIds"]) != row["promptTokens"]:
                raise PositionFollowupError("receipt rendered prompt/token trace is malformed")
        failure = row.get("failure", {})
        if row["generationStatus"] == "failed" and (not isinstance(failure, Mapping) or not isinstance(failure.get("generation"), Mapping)):
            raise PositionFollowupError("failed generation lacks a typed failure record")
        if row["diagnosticStatus"] == "failed" and (not isinstance(failure, Mapping) or not isinstance(failure.get("diagnostic"), Mapping)):
            raise PositionFollowupError("failed diagnostic lacks a typed failure record")
        key = (row.get("targetId"), row.get("prompt"))
        if key in seen:
            raise PositionFollowupError("duplicate model-target-prompt row")
        seen.add(key)
    if expected_rows is not None and seen != expected_rows:
        raise PositionFollowupError("receipt does not cover the exact target-prompt grid")
    if expected_rows is not None and [(row["targetId"], row["prompt"]) for row in rows] != [(target["targetId"], prompt) for target in manifest["targets"] for prompt in PROMPTS]:
        raise PositionFollowupError("receipt row order differs from the frozen target-prompt traversal")
    summary = artifact.get("summary", {})
    derived = {
        "plannedRows": len(rows),
        "completedRows": sum(row["status"] == "completed" for row in rows),
        "failedRows": sum(row["status"] == "failed" for row in rows),
        "generationCompleted": sum(row["generationStatus"] == "completed" for row in rows),
        "generationFailures": sum(row["generationStatus"] != "completed" for row in rows),
        "diagnosticsCompleted": sum(row["diagnosticStatus"] == "completed" for row in rows),
        "diagnosticFailures": sum(row["diagnosticStatus"] != "completed" for row in rows),
        "exactMatches": sum(row.get("matched") is True for row in rows),
        "exactEvaluatedNonmatches": sum(row.get("matched") is False for row in rows),
        "exactUnevaluatedRows": sum(row["generationStatus"] != "completed" for row in rows),
        "generationCalls": sum(row["generationCallCount"] for row in rows),
        "teacherForcedCalls": sum(row["teacherForcedCallCount"] for row in rows),
        "generationInputTokens": sum(int(row.get("generationInputTokens", 0)) for row in rows),
        "generationOutputTokens": sum(int(row.get("generationTokenCount", 0)) for row in rows),
        "teacherForcedInputTokens": sum(int(row.get("teacherForcedInputTokens", 0)) for row in rows),
        "wallSeconds": round(sum(float(row.get("wallSeconds", 0)) for row in rows), 6),
    }
    if summary != derived:
        raise PositionFollowupError("receipt summary differs from rows")
    return {"valid": True, "modelName": model_name, "receiptSha256": expected, "summary": derived}


def verify_model_receipt(path: str | Path, *, manifest: Mapping[str, Any] | None = None, expected_raw_sha256: str | None = None) -> dict[str, Any]:
    path = Path(path).resolve(strict=True)
    raw_bytes = path.read_bytes()
    artifact = json.loads(raw_bytes)
    raw = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
    if expected_raw_sha256 is not None and raw != expected_raw_sha256:
        raise PositionFollowupError("receipt raw-file digest mismatch")
    sidecar = path.with_suffix(path.suffix + ".sha256")
    if not sidecar.is_file() or sidecar.read_text(encoding="ascii").strip() != raw:
        raise PositionFollowupError("receipt raw-file sidecar is missing or mismatched")
    verified = _verify_model_artifact(artifact, manifest=manifest)
    return {**verified, "rawFileSha256": raw}


def build_analysis(
    manifest: Mapping[str, Any],
    receipts: Sequence[Mapping[str, Any]],
    *,
    tokenizers: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    validate_manifest(manifest, tokenizers=tokenizers)
    for receipt in receipts:
        _verify_model_artifact(receipt, manifest=manifest)
    names = [receipt.get("model", {}).get("modelName") for receipt in receipts]
    if len(names) != len(set(names)) or tuple(sorted(names)) != tuple(sorted(EXPECTED_MODELS)):
        raise PositionFollowupError("analysis requires exactly one receipt for each of six checkpoints")
    by_model: list[dict[str, Any]] = []
    target_map = {target["targetId"]: target for target in manifest["targets"]}
    for receipt in receipts:
        model_name = receipt["model"]["modelName"]
        rows = {(row["targetId"], row["prompt"]): row for row in receipt["rows"]}
        family_summaries = []
        all_cells = []
        for family in FAMILY_RECIPES:
            target_ids = [target["targetId"] for target in manifest["targets"] if target["familyId"] == family]
            cells = []
            for target_id in target_ids:
                reference = rows[(target_id, PROMPTS[0])]
                for prefix_index, prefix_prompt in enumerate(PROMPTS[1:], start=1):
                    contrast = rows[(target_id, prefix_prompt)]
                    if reference["diagnosticStatus"] != "completed" or contrast["diagnosticStatus"] != "completed":
                        cells.append({"targetId": target_id, "status": "failed", "firstDownSecondUp": False})
                        continue
                    first_delta = round(contrast["targetNll"][0] - reference["targetNll"][0], 6)
                    second_delta = round(contrast["targetNll"][1] - reference["targetNll"][1], 6)
                    cell = {
                        "targetId": target_id,
                        "prefix": TARGET_PREFIXES[prefix_index],
                        "status": "completed",
                        "firstTokenDeltaNll": first_delta,
                        "secondTokenDeltaNll": second_delta,
                        "firstTokenRankDelta": contrast["targetPositionTrace"][0]["targetRankCompetitionTies"] - reference["targetPositionTrace"][0]["targetRankCompetitionTies"],
                        "secondTokenRankDelta": contrast["targetPositionTrace"][1]["targetRankCompetitionTies"] - reference["targetPositionTrace"][1]["targetRankCompetitionTies"],
                        "firstTokenTop5Overlap": len(
                            {item["tokenId"] for item in contrast["targetPositionTrace"][0]["topK"]}
                            & {item["tokenId"] for item in reference["targetPositionTrace"][0]["topK"]}
                        ),
                        "secondTokenTop5Overlap": len(
                            {item["tokenId"] for item in contrast["targetPositionTrace"][1]["topK"]}
                            & {item["tokenId"] for item in reference["targetPositionTrace"][1]["topK"]}
                        ),
                        "generationMatched": contrast.get("matched"),
                        "firstDownSecondUp": first_delta < 0 and second_delta > 0,
                    }
                    cells.append(cell)
            complete = [cell for cell in cells if cell["status"] == "completed"]
            family_summaries.append({
                "familyId": family,
                "plannedCells": len(cells),
                "completedCells": len(complete),
                "failedCells": len(cells) - len(complete),
                "firstDownSecondUpCells": sum(cell["firstDownSecondUp"] for cell in complete),
                "cells": cells,
            })
            all_cells.extend(cells)
        generation_by_prompt = {
            prompt: {
                "planned": sum(row["prompt"] == prompt for row in receipt["rows"]),
                "completed": sum(row["prompt"] == prompt and row["generationStatus"] == "completed" for row in receipt["rows"]),
                "exactMatches": sum(row["prompt"] == prompt and row.get("matched") is True for row in receipt["rows"]),
            }
            for prompt in PROMPTS
        }
        completed_cells = [cell for cell in all_cells if cell["status"] == "completed"]
        prefix_summaries = []
        for prefix in TARGET_PREFIXES[1:]:
            prefix_cells = [cell for cell in all_cells if cell.get("prefix") == prefix]
            complete_prefix_cells = [cell for cell in prefix_cells if cell["status"] == "completed"]
            prefix_summaries.append({
                "prefix": prefix,
                "plannedCells": len(prefix_cells),
                "completedCells": len(complete_prefix_cells),
                "failedCells": len(prefix_cells) - len(complete_prefix_cells),
                "firstNllLower": sum(cell["firstTokenDeltaNll"] < 0 for cell in complete_prefix_cells),
                "secondNllLower": sum(cell["secondTokenDeltaNll"] < 0 for cell in complete_prefix_cells),
                "firstDownSecondUp": sum(cell["firstDownSecondUp"] for cell in complete_prefix_cells),
                "firstRankImproved": sum(cell["firstTokenRankDelta"] < 0 for cell in complete_prefix_cells),
                "secondRankImproved": sum(cell["secondTokenRankDelta"] < 0 for cell in complete_prefix_cells),
                "meanFirstTokenDeltaNll": round(sum(cell["firstTokenDeltaNll"] for cell in complete_prefix_cells) / len(complete_prefix_cells), 6) if complete_prefix_cells else None,
                "meanSecondTokenDeltaNll": round(sum(cell["secondTokenDeltaNll"] for cell in complete_prefix_cells) / len(complete_prefix_cells), 6) if complete_prefix_cells else None,
                "meanFirstTokenTop5Overlap": round(sum(cell["firstTokenTop5Overlap"] for cell in complete_prefix_cells) / len(complete_prefix_cells), 6) if complete_prefix_cells else None,
                "meanSecondTokenTop5Overlap": round(sum(cell["secondTokenTop5Overlap"] for cell in complete_prefix_cells) / len(complete_prefix_cells), 6) if complete_prefix_cells else None,
                "exactMatches": sum(cell["generationMatched"] is True for cell in prefix_cells),
                "exactEvaluatedNonmatches": sum(cell["generationMatched"] is False for cell in prefix_cells),
                "exactUnevaluated": sum(cell["generationMatched"] is None for cell in prefix_cells),
            })
        by_model.append({
            "modelName": model_name,
            "familySummaries": family_summaries,
            "prefixSummaries": prefix_summaries,
            "plannedPositionCells": len(all_cells),
            "completedPositionCells": len(completed_cells),
            "firstDownSecondUpCells": sum(cell["firstDownSecondUp"] for cell in completed_cells),
            "generationByPrompt": generation_by_prompt,
        })
    payload = canonicalize({
        "schema": "aleph-local-mlx-position-followup-analysis/0.1.0",
        "scientificUse": False,
        "failureInclusive": True,
        "denominatorDefinition": "all 64 frozen targets by all six prompt rows; generation and diagnostic failures remain in planned counts",
        "postHocHypothesisGenerationOnly": True,
        "nonoverlappingTargetGridRelativeToEarlierEightTargetProbe": True,
        "targetManifestSha256": manifest["manifestSha256"],
        "receiptDigests": sorted([
            {"modelName": receipt["model"]["modelName"], "receiptSha256": receipt["receiptSha256"]}
            for receipt in receipts
        ], key=lambda item: item["modelName"]),
        "claimBoundary": "four seeded tokenizer-conditioned generator families, six pinned local checkpoints; cells are repeated within four synthetic blocks and no population inference is attempted",
        "models": sorted(by_model, key=lambda item: item["modelName"]),
    })
    return {"analysisSha256": digest(payload), **payload}


def build_analysis_from_receipt_files(
    manifest: Mapping[str, Any],
    receipt_paths: Sequence[str | Path],
    *,
    tokenizers: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    paths = [Path(path).resolve(strict=True) for path in receipt_paths]
    verified = [verify_model_receipt(path, manifest=manifest) for path in paths]
    receipts = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    analysis = build_analysis(manifest, receipts, tokenizers=tokenizers)
    payload = canonicalize({
        **{key: value for key, value in analysis.items() if key != "analysisSha256"},
        "receiptFiles": sorted([
            {"modelName": item["modelName"], "receiptSha256": item["receiptSha256"], "rawFileSha256": item["rawFileSha256"]}
            for item in verified
        ], key=lambda item: item["modelName"]),
    })
    return {"analysisSha256": digest(payload), **payload}


def verify_analysis_receipt(
    path: str | Path,
    *,
    manifest: Mapping[str, Any],
    receipt_paths: Sequence[str | Path],
) -> dict[str, Any]:
    output_path = Path(path).resolve(strict=True)
    raw_bytes = output_path.read_bytes()
    raw_digest = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
    sidecar = output_path.with_suffix(output_path.suffix + ".sha256")
    if not sidecar.is_file() or sidecar.read_text(encoding="ascii").strip() != raw_digest:
        raise PositionFollowupError("analysis raw-file sidecar is missing or mismatched")
    artifact = json.loads(raw_bytes)
    expected = build_analysis_from_receipt_files(manifest, receipt_paths)
    if artifact != expected:
        raise PositionFollowupError("analysis receipt does not replay from the frozen model receipts")
    return {"valid": True, "analysisSha256": artifact["analysisSha256"], "rawFileSha256": raw_digest}


def _write_json(path: Path, value: Mapping[str, Any], digest_key: str) -> tuple[str, str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    canonical_digest = str(value[digest_key])
    if digest({key: item for key, item in value.items() if key != digest_key}) != canonical_digest:
        raise PositionFollowupError(f"refusing to write an artifact with an invalid {digest_key}")
    raw_digest = "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()
    sidecar = path.with_suffix(path.suffix + ".sha256")
    with path.open("x", encoding="utf-8") as stream:
        stream.write(raw)
    with sidecar.open("x", encoding="ascii") as stream:
        stream.write(raw_digest + "\n")
    return canonical_digest, raw_digest


def _load_live_tokenizers() -> dict[str, Any]:
    from mlx_lm.utils import load_tokenizer

    result = {}
    for name in EXPECTED_MODELS:
        path = MODEL_PATHS[name]
        if not path.is_dir():
            raise PositionFollowupError(f"local checkpoint path is missing: {name}")
        result[name] = load_tokenizer(path)
    return result


def run_live_model(manifest_path: Path, *, model_name: str, output_path: Path) -> dict[str, Any]:
    execution_started = time.monotonic()
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    tokenizer_started = time.monotonic()
    tokenizers = _load_live_tokenizers()
    validate_manifest(manifest, model_paths=MODEL_PATHS, tokenizers=tokenizers)
    tokenizer_wall = time.monotonic() - tokenizer_started
    model_spec = next(item for item in manifest["models"] if item["modelName"] == model_name)
    snapshot = MODEL_PATHS[model_name]
    if digest(list(mlx_adapter.snapshot_files(snapshot))) != model_spec["snapshotFilesDigest"]:
        raise PositionFollowupError("snapshot changed since target generation")
    if importlib.metadata.version("mlx") != mlx_adapter.PINNED_MLX_VERSION or importlib.metadata.version("mlx-lm") != mlx_adapter.PINNED_MLX_LM_VERSION:
        raise PositionFollowupError("live runtime does not match pinned MLX/MLX-LM versions")
    import mlx.core as mx
    import mlx.nn as nn
    import mlx_lm
    from mlx_lm.sample_utils import make_sampler

    model_load_started = time.monotonic()
    model, tokenizer = mlx_lm.load(str(snapshot))
    model_load_wall = time.monotonic() - model_load_started
    artifact = run_model_artifact(
        manifest=manifest,
        model_name=model_name,
        model=model,
        tokenizer=tokenizer,
        mx_module=mx,
        nn_module=nn,
        setup_accounting={
            "tokenizerMapLoadAndVerificationWallSeconds": round(tokenizer_wall, 6),
            "modelLoadWallSeconds": round(model_load_wall, 6),
            "executionElapsedBeforeReceiptWriteSeconds": 0.0,
            "measurementScope": "timer starts before local tokenizer-map verification and includes pinned model loading plus all inference rows; excludes final serialization and replay",
        },
        mlx_lm_module=type("PinnedMlxLm", (), {
            "stream_generate": staticmethod(mlx_lm.stream_generate),
            "make_sampler": staticmethod(make_sampler),
        }),
    )
    artifact["setupAccounting"]["executionElapsedBeforeReceiptWriteSeconds"] = round(time.monotonic() - execution_started, 6)
    artifact["receiptSha256"] = digest({key: value for key, value in artifact.items() if key != "receiptSha256"})
    canonical_digest, raw_digest = _write_json(output_path, artifact, "receiptSha256")
    verified = verify_model_receipt(output_path, manifest=manifest, expected_raw_sha256=raw_digest)
    return {"path": str(output_path), "receiptSha256": canonical_digest, "rawFileSha256": raw_digest, "summary": verified["summary"]}


def main() -> int:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("--output", type=Path, required=True)
    run_parser = sub.add_parser("run-model")
    run_parser.add_argument("--manifest", type=Path, required=True)
    run_parser.add_argument("--model", choices=EXPECTED_MODELS, required=True)
    run_parser.add_argument("--output", type=Path, required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("receipt", type=Path)
    verify_parser.add_argument("--manifest", type=Path)
    analysis_parser = sub.add_parser("analyze")
    analysis_parser.add_argument("--manifest", type=Path, required=True)
    analysis_parser.add_argument("--receipt", action="append", type=Path, required=True)
    analysis_parser.add_argument("--output", type=Path, required=True)
    analysis_parser.add_argument("--verify-tokenizer-map", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        manifest = prepare_manifest(tokenizers=_load_live_tokenizers())
        canonical_digest, raw_digest = _write_json(args.output, manifest, "manifestSha256")
        print(json.dumps({"path": str(args.output), "manifestSha256": canonical_digest, "rawFileSha256": raw_digest, "targetCount": len(manifest["targets"])}, sort_keys=True))
    elif args.command == "run-model":
        print(json.dumps(run_live_model(args.manifest, model_name=args.model, output_path=args.output), sort_keys=True))
    elif args.command == "analyze":
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        tokenizers = _load_live_tokenizers() if args.verify_tokenizer_map else None
        analysis = build_analysis_from_receipt_files(manifest, args.receipt, tokenizers=tokenizers)
        canonical_digest, raw_digest = _write_json(args.output, analysis, "analysisSha256")
        verified = verify_analysis_receipt(args.output, manifest=manifest, receipt_paths=args.receipt)
        print(json.dumps({"path": str(args.output), **verified}, sort_keys=True))
    else:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else None
        print(json.dumps(verify_model_receipt(args.receipt, manifest=manifest), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised as a local script
    raise SystemExit(main())
