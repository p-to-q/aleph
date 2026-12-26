"""Generator-defined controlled synthetic study inputs.

The generator emits only owner-authored synthetic payloads. It is separate
from the evaluator module and never calls a model.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from itertools import product
from typing import Any

from search.engine.canonical import canonicalize, digest

STUDY_SCHEMA = "aleph-pilot-a-controlled-synthetic-study/0.1.0"
GRAMMAR_SCHEMA = "aleph-pilot-a-controlled-synthetic-grammar/0.1.0"
STUDY_ID = "pilot-a-controlled-synthetic-v1"
CLAIM_SCOPE = "synthetic-software-validation-only"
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


def exhaustive_optimum(
    target: str,
    *,
    candidate_outputs: Mapping[str, Any] | None = None,
    max_prompt_utf8_bytes: int | None = None,
    evaluator_call_budget: int | None = None,
) -> dict[str, Any]:
    """Enumerate the declared finite grammar using a synthetic identity executor.

    Prompt cost is measured in UTF-8 bytes. Each candidate evaluation costs one
    synthetic evaluator call. ``candidate_outputs`` can provide explicit raw
    synthetic observations for adversarial tests and replay fixtures.
    """
    candidates = enumerate_prompt_grammar(target)
    if candidate_outputs is not None and not isinstance(candidate_outputs, Mapping):
        raise ValueError("candidate_outputs must be a mapping from candidate prompt to observed output")
    outputs = candidate_outputs if candidate_outputs is not None else {candidate: candidate for candidate in candidates}
    if max_prompt_utf8_bytes is not None and (isinstance(max_prompt_utf8_bytes, bool) or not isinstance(max_prompt_utf8_bytes, int) or max_prompt_utf8_bytes < 0):
        raise ValueError("max_prompt_utf8_bytes must be a non-negative integer")
    if evaluator_call_budget is not None and (isinstance(evaluator_call_budget, bool) or not isinstance(evaluator_call_budget, int) or evaluator_call_budget < 0):
        raise ValueError("evaluator_call_budget must be a non-negative integer")
    evaluated = []
    complete_enumeration = True
    for candidate in candidates:
        cost = len(candidate.encode("utf-8"))
        feasible = max_prompt_utf8_bytes is None or cost <= max_prompt_utf8_bytes
        if not feasible:
            evaluated.append({"prompt": candidate, "eligible": False, "evaluated": False,
                              "success": False, "promptUtf8Bytes": cost, "evaluatorCalls": 0})
            continue
        if evaluator_call_budget is not None and sum(item["evaluatorCalls"] for item in evaluated) >= evaluator_call_budget:
            complete_enumeration = False
            evaluated.append({"prompt": candidate, "eligible": True, "evaluated": False,
                              "success": False, "promptUtf8Bytes": cost, "evaluatorCalls": 0})
            continue
        observed = outputs.get(candidate, "")
        success = isinstance(observed, str) and " ".join(observed.strip().split()).casefold() == target.casefold()
        evaluated.append({"prompt": candidate, "eligible": True, "evaluated": True,
                          "observed": observed, "success": success,
                          "promptUtf8Bytes": cost, "evaluatorCalls": 1})
    successful = [item for item in evaluated if item["evaluated"] and item["success"]]
    optimum = min(successful, key=lambda item: (item["promptUtf8Bytes"], item["prompt"])) if complete_enumeration and successful else None
    return canonicalize({
        "target": target,
        "candidateCount": len(candidates),
        "candidates": list(candidates),
        "evaluatedCandidates": evaluated,
        "completeEnumeration": complete_enumeration,
        "optimumPrompt": optimum["prompt"] if optimum else None,
        "optimumPromptUtf8Bytes": optimum["promptUtf8Bytes"] if optimum else None,
        "optimumWords": len(optimum["prompt"].split()) if optimum else None,
        "costUnits": {"promptLength": "UTF-8 bytes", "evaluatorCalls": "synthetic candidate evaluations"},
        "predicate": "normalized exact match between synthetic executor output and target",
        "feasible": optimum is not None,
        "criterion": "exact-normalized-utf8-v1",
        "interface": {"executor": "synthetic identity executor", "modelCalls": 0},
        "scope": "finite grammar optimum for this synthetic executor and declared resource costs only",
        "populationReliabilityFrontier": "not identified by enumeration",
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
        "scientificUse": False,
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
        "objective": {
            "finiteOracle": "minimum UTF-8-byte-cost candidate passing the synthetic exact-success predicate within the declared finite candidate-evaluation budget",
            "confirmation": "empirical success rate on the fixed confirmation seed set only",
            "populationReliabilityFrontier": "not identified",
            "seedSetBound": [2201, 2202],
        },
        "comparisonContract": {
            "candidateGrammar": "identical declared finite grammar",
            "evaluatorVisibility": "identical exact predicate and target payload visibility",
            "copyPolicy": "both methods receive the same target payload and cannot copy evaluator outputs",
            "stopRule": "discovery targets use the same two proposal candidates, while holdout targets use the predeclared finite-oracle candidate and the same two fresh confirmation samples",
            "resourceVector": ["proposalCalls", "evaluatorCalls", "sampleCount", "inputTokens", "outputTokens", "wallTimeSeconds"],
            "proposalAccountingProbe": {
                "prompt": "Return exactly OK.",
                "maxTokens": 8,
                "targetBlind": True,
            },
            "baseline": "uniform non-adaptive grammar search with deterministic rotation",
        },
        "targets": targets,
        "powerPlan": power_sensitivity_plan(),
    }
    return canonicalize({**manifest_body, "manifestDigest": digest(manifest_body)})


def _sign_test_critical_positive(block_count: int, alpha: float = 0.05) -> int:
    from math import comb
    for positive in range(block_count + 1):
        tail = sum(comb(block_count, k) for k in range(positive, block_count + 1)) / (2 ** block_count)
        if 2 * tail <= alpha:
            return positive
    return block_count + 1


def power_sensitivity_plan(*, block_count: int = 16, effect: float = 0.25, simulations: int = 2000, seed: int = 20261222) -> dict[str, Any]:
    """Run a deterministic paired sensitivity simulation and keep the design pilot-only when underpowered."""
    import random
    if block_count < 1 or simulations < 100 or not 0 < effect < 1:
        raise ValueError("invalid power-plan inputs")
    rng = random.Random(seed)
    critical = _sign_test_critical_positive(block_count)
    scenarios = []
    for failure_rate in (0.0, 0.10, 0.25):
        for scenario_effect in (0.10, effect, 0.40):
            successes = 0
            for _ in range(simulations):
                positive = 0
                nonzero = 0
                for _ in range(block_count):
                    control = False if rng.random() < failure_rate else rng.random() < 0.50
                    treatment = False if rng.random() < failure_rate else rng.random() < 0.50 + scenario_effect
                    if treatment != control:
                        nonzero += 1
                        positive += int(treatment and not control)
                if nonzero and positive >= critical:
                    successes += 1
            scenarios.append({
                "effect": scenario_effect,
                "failureRate": failure_rate,
                "estimatedPower": round(successes / simulations, 4),
            })
    worst_ci_width = round(2 * 1.96 * (0.25 / block_count) ** 0.5, 4)
    power = next(item["estimatedPower"] for item in scenarios if item["effect"] == effect and item["failureRate"] == 0.0)
    return canonicalize({
        "blockCount": block_count,
        "effectiveFamilyCount": len(ALL_FAMILIES),
        "effect": effect,
        "simulations": simulations,
        "seed": seed,
        "estimatedPower": power,
        "scenarios": scenarios,
        "signTest": {"alpha": 0.05, "criticalPositive": critical, "twoSided": True},
        "attainableCiWidth95WorstCase": worst_ci_width,
        "confirmatoryThreshold": 0.8,
        "confirmatoryEligible": False,
        "designLabel": "feasibility-pilot",
        "confirmationGate": "closed-underpowered-and-family-cluster-sensitive",
    })
