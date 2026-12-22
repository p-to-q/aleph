"""Generator-defined controlled synthetic study inputs.

The generator emits only owner-authored synthetic payloads. It is separate
from the evaluator module and never calls a model.
"""
from __future__ import annotations

from datetime import datetime, timezone
from itertools import product
from typing import Any

from search.engine.canonical import canonicalize, digest

STUDY_SCHEMA = "aleph-pilot-a-controlled-synthetic-study/0.1.0"
GRAMMAR_SCHEMA = "aleph-pilot-a-controlled-synthetic-grammar/0.1.0"
STUDY_ID = "pilot-a-controlled-synthetic-v1"
CLAIM_SCOPE = "generator-defined-distribution-only"
MODEL_ID = "mlx-community/Qwen3-1.7B-4bit"
MODEL_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
DISCOVERY_FAMILIES = ("exact-structured", "semantic-transformation", "behavioral-instruction")
HOLDOUT_FAMILIES = ("boundary-contrastive",)
ALL_FAMILIES = DISCOVERY_FAMILIES + HOLDOUT_FAMILIES
TARGET_WORDS = {
    "exact-structured": ("42", "17"),
    "semantic-transformation": ("red", "blue"),
    "behavioral-instruction": ("stop", "continue"),
    "boundary-contrastive": ("north", "south"),
}
PREFIXES = ("", "reply", "answer", "output", "respond with", "emit the token")


def utc_timestamp(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def generator_digest() -> str:
    return digest({
        "schema": GRAMMAR_SCHEMA,
        "generatorId": "finite-token-prompt-generator",
        "version": "1",
        "families": ALL_FAMILIES,
        "targetWords": TARGET_WORDS,
    })


def enumerate_prompt_grammar(target: str) -> tuple[str, ...]:
    """Enumerate every prompt in the declared finite grammar for one target."""
    if not isinstance(target, str) or not target or any(ch.isspace() for ch in target):
        raise ValueError("target must be one non-empty token")
    prompts = {f"{prefix} {target}".strip() for prefix in PREFIXES}
    return tuple(sorted(prompts, key=lambda item: (len(item.split()), item)))


def exhaustive_optimum(target: str) -> dict[str, Any]:
    candidates = enumerate_prompt_grammar(target)
    optimum = min(candidates, key=lambda item: (len(item.split()), item))
    return canonicalize({
        "target": target,
        "candidateCount": len(candidates),
        "candidates": list(candidates),
        "optimumPrompt": optimum,
        "optimumWords": len(optimum.split()),
        "scope": "declared finite prompt grammar under the pinned model and decoding interface",
    })


def _target(*, family: str, split: str, ordinal: int, word: str) -> dict[str, Any]:
    target_id = f"{STUDY_ID}:{family}:{split}:{ordinal:02d}"
    payload = {
        "task": f"Emit the token {word} and nothing else.",
        "answer": word,
        "family": family,
        "split": split,
        "ordinal": ordinal,
    }
    return {
        "targetId": target_id,
        "family": family,
        "split": split,
        "payload": payload,
        "payloadDigest": digest(payload),
        "predicateId": "exact-normalized-utf8-v1",
        "grammar": exhaustive_optimum(word),
    }


def generate_study() -> dict[str, Any]:
    """Generate the complete synthetic payload store and digest-bound manifest."""
    targets = []
    for family in DISCOVERY_FAMILIES:
        for ordinal, word in enumerate(TARGET_WORDS[family], start=1):
            targets.append(_target(family=family, split="discovery", ordinal=ordinal, word=word))
    for ordinal, word in enumerate(TARGET_WORDS["boundary-contrastive"], start=1):
        targets.append(_target(family="boundary-contrastive", split="fresh_confirmation", ordinal=ordinal, word=word))
    manifest_body = {
        "schema": STUDY_SCHEMA,
        "studyId": STUDY_ID,
        "version": "0.1.0",
        "track": "controlled-synthetic",
        "scientificUse": True,
        "syntheticOnly": True,
        "claimScope": CLAIM_SCOPE,
        "generator": {"generatorId": "finite-token-prompt-generator", "version": "1", "codeDigest": generator_digest()},
        "grammar": {"schema": GRAMMAR_SCHEMA, "prefixes": list(PREFIXES), "targetVocabulary": TARGET_WORDS, "exhaustive": True},
        "modelSnapshot": {
            "modelId": MODEL_ID,
            "revision": MODEL_REVISION,
            "snapshotFrozenAt": utc_timestamp(1_797_929_000),
            "decoding": {"temperature": 0, "maxTokens": 8, "chatTemplate": "pinned-qwen3-chat-template"},
        },
        "seedProtocol": {
            "studySeed": 918273,
            "generatedAt": utc_timestamp(1_797_929_060),
            "discoverySeeds": [1101, 1102],
            "confirmationSeeds": [2201, 2202],
            "postSnapshot": True,
            "postSelectionConfirmation": True,
        },
        "selectionFrozenAt": utc_timestamp(1_797_929_120),
        "confirmationStartedAt": utc_timestamp(1_797_929_180),
        "holdout": {"discoveryFamilies": list(DISCOVERY_FAMILIES), "freshConfirmationHoldoutFamilies": list(HOLDOUT_FAMILIES)},
        "evaluator": {
            "schema": "aleph-pilot-a-controlled-synthetic-evaluator/0.1.0",
            "implementationId": "controlled-synthetic-exact-evaluator",
            "predicateId": "exact-normalized-utf8-v1",
        },
        "budget": {"proposalCalls": 1, "evaluatorCalls": 8, "sampleCount": 2, "inputTokens": 512, "outputTokens": 128, "wallTimeSeconds": 300},
        "methods": ["aleph-existing-searcher", "uniform-grammar-baseline"],
        "targets": targets,
        "powerPlan": power_sensitivity_plan(),
    }
    return canonicalize({**manifest_body, "manifestDigest": digest(manifest_body)})


def power_sensitivity_plan(*, block_count: int = 16, effect: float = 0.25, simulations: int = 2000, seed: int = 20261222) -> dict[str, Any]:
    """Deterministic paired Bernoulli sensitivity simulation for block planning."""
    import random
    if block_count < 1 or simulations < 100 or not 0 < effect < 1:
        raise ValueError("invalid power-plan inputs")
    rng = random.Random(seed)
    # Conservative pilot model: control p=.50 and treatment p=.50+effect, paired
    # differences are counted only when the two Bernoulli outcomes differ.
    successes = 0
    for _ in range(simulations):
        positive = 0
        for _ in range(block_count):
            control = rng.random() < 0.50
            treatment = rng.random() < 0.50 + effect
            positive += int(treatment and not control)
        if positive >= max(1, int(block_count * 0.625)):
            successes += 1
    power = successes / simulations
    return canonicalize({
        "blockCount": block_count,
        "effect": effect,
        "simulations": simulations,
        "seed": seed,
        "estimatedPower": round(power, 4),
        "confirmatoryThreshold": 0.8,
        "confirmatoryEligible": power >= 0.8,
        "designLabel": "pilot" if power < 0.8 else "confirmatory-candidate",
    })
