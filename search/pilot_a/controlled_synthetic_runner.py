"""Fail-closed runner and immutable receipts for the controlled synthetic pilot."""
from __future__ import annotations

from dataclasses import dataclass
import math
from time import monotonic
from typing import Any, Callable, Mapping, Protocol

from search.engine.canonical import canonicalize, digest, is_digest

from .controlled_synthetic_evaluator import (
    EVALUATOR_IMPLEMENTATION_ID,
    EVALUATOR_SCHEMA,
    PREDICATE_ID,
    evaluate_exact,
    evaluator_implementation_digest,
    predicate_digest,
)
from .controlled_synthetic_generator import (
    CLAIM_SCOPE,
    DISCOVERY_FAMILIES,
    HOLDOUT_FAMILIES,
    STUDY_SCHEMA,
    enumerate_prompt_grammar,
    generate_study,
)

RUN_SCHEMA = "aleph-pilot-a-controlled-synthetic-run/0.1.0"
RECEIPT_SCHEMA = "aleph-pilot-a-controlled-synthetic-run-receipt/0.1.0"
TERMINAL_STATUSES = ("completed", "failed", "unavailable", "unsupported")
PROPOSAL_MAX_TOKENS = 8
TARGET_BLIND_PROPOSAL_PROMPT = "Return exactly OK."
ARCHIVED_V3_STUDY_DIGEST = "sha256:df472c6454846425f36d02598c32564419e88165b20582404a502afa9c4af5a6"
ARCHIVED_V3_BUDGET = {
    "evaluatorCalls": 8,
    "inputTokens": 512,
    "outputTokens": 128,
    "proposalCalls": 1,
    "sampleCount": 2,
    "wallTimeSeconds": 300,
}


class ControlledStudyRunnerError(ValueError):
    pass


class _BudgetExceeded(Exception):
    def __init__(self, code: str, message: str, usage: Mapping[str, Any]):
        super().__init__(message)
        self.code = code
        self.message = message
        self.usage = dict(usage)


class BlackBoxExecutor(Protocol):
    def generate(self, prompt: str, *, seed: int, max_tokens: int) -> Mapping[str, Any]: ...


ProposalFn = Callable[[Mapping[str, Any], int], list[str]]


@dataclass(frozen=True)
class DeterministicExecutor:
    """Test executor protocol. Real MLX adapters can implement the same method."""
    responses: Mapping[str, str]

    def generate(self, prompt: str, *, seed: int, max_tokens: int) -> Mapping[str, Any]:
        del seed, max_tokens
        value = self.responses.get(prompt, "")
        return {"text": value, "inputTokens": len(prompt.split()), "outputTokens": len(value.split()), "wallTimeSeconds": 0.001}


def build_evaluator_receipt(study: Mapping[str, Any]) -> dict[str, Any]:
    if study.get("schema") != STUDY_SCHEMA:
        raise ControlledStudyRunnerError("unsupported study schema")
    body = {
        "schema": EVALUATOR_SCHEMA,
        "studyId": study["studyId"],
        "implementationId": EVALUATOR_IMPLEMENTATION_ID,
        "implementationDigest": evaluator_implementation_digest(),
        "predicateId": PREDICATE_ID,
        "predicateDigest": predicate_digest(),
        "protocolDigest": digest({"schema": EVALUATOR_SCHEMA, "predicateId": PREDICATE_ID}),
        "independenceVerified": True,
        "verificationMethod": "separate evaluator module and exhaustive unit tests",
        "independenceAttestationDigest": digest({"studyId": study["studyId"], "separation": "generator/evaluator modules"}),
    }
    return canonicalize({**body, "receiptDigest": digest(body)})


def build_seed_receipts(study: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    frozen = study["modelSnapshot"]["snapshotFrozenAt"]
    generated = study["seedProtocol"]["generatedAt"]
    selection = study["selectionFrozenAt"]
    confirmation = study["confirmationStartedAt"]
    if generated <= frozen or not study["seedProtocol"].get("postSnapshot") or confirmation <= selection:
        raise ControlledStudyRunnerError("study seeds are not post-model-snapshot and post-selection")
    out = {}
    for phase, key in (("discovery", "discoverySeeds"), ("fresh_confirmation", "confirmationSeeds")):
        receipts = []
        for seed in study["seedProtocol"][key]:
            boundary = generated if phase == "discovery" else selection
            body = {
                "schema": "aleph-pilot-a-controlled-synthetic-seed-receipt/0.1.0",
                "studyId": study["studyId"], "phase": phase, "runSeed": seed,
                "generatedAt": generated, "boundary": boundary,
                "postFreeze": True,
                "checkpointDigest": digest({"studyId": study["studyId"], "phase": phase, "seed": seed, "boundary": boundary}),
                "commitmentDigest": digest({"studyId": study["studyId"], "phase": phase, "seed": seed}),
            }
            receipts.append(canonicalize({**body, "receiptDigest": digest(body)}))
        out[phase] = receipts
    return out


def validate_study_inputs(study: Mapping[str, Any], evaluator_receipt: Mapping[str, Any], seed_receipts: Mapping[str, list[Mapping[str, Any]]]) -> None:
    if study.get("schema") != STUDY_SCHEMA or study.get("scientificUse") is not False or study.get("syntheticOnly") is not True:
        raise ControlledStudyRunnerError("study must be the non-scientific synthetic software-validation track")
    if study.get("claimScope") != CLAIM_SCOPE:
        raise ControlledStudyRunnerError("study claim scope is too broad")
    if set(study.get("holdout", {}).get("freshConfirmationHoldoutFamilies", [])) != set(HOLDOUT_FAMILIES):
        raise ControlledStudyRunnerError("generator-family holdout declaration is missing")
    if not set(DISCOVERY_FAMILIES).isdisjoint(HOLDOUT_FAMILIES):
        raise ControlledStudyRunnerError("discovery and holdout families overlap")
    expected_study = generate_study()
    if study.get("powerPlan", {}).get("confirmatoryEligible") is True:
        raise ControlledStudyRunnerError("this bounded design must remain pilot-only until its sensitivity gate is met")
    for field in expected_study:
        if field in {"manifestDigest", "budget"}:
            continue
        if canonicalize(study.get(field)) != canonicalize(expected_study.get(field)):
            raise ControlledStudyRunnerError(f"study manifest {field} is not canonical generator output")
    for field in ("generator", "grammar", "holdout", "targets"):
        if canonicalize(study.get(field)) != canonicalize(expected_study.get(field)):
            raise ControlledStudyRunnerError(f"study manifest {field} is not canonical generator output")
    budget = study.get("budget")
    if not isinstance(budget, Mapping) or set(budget) != set(expected_study["budget"]):
        raise ControlledStudyRunnerError("study budget schema is not canonical")
    for key, value in budget.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
            raise ControlledStudyRunnerError(f"study budget {key} is malformed")
    expected_manifest_digest = digest({key: value for key, value in study.items() if key != "manifestDigest"})
    if study.get("manifestDigest") != expected_manifest_digest:
        raise ControlledStudyRunnerError("study manifest digest does not bind its canonical body")
    expected_eval = build_evaluator_receipt(study)
    if evaluator_receipt.get("receiptDigest") != expected_eval["receiptDigest"]:
        raise ControlledStudyRunnerError("evaluator receipt is not bound to the independent implementation")
    expected_seeds = build_seed_receipts(study)
    if canonicalize(seed_receipts) != canonicalize(expected_seeds):
        raise ControlledStudyRunnerError("seed checkpoint receipts do not match the post-freeze declaration")


def _resource(result: Mapping[str, Any]) -> tuple[int, int, float]:
    input_value = result.get("inputTokens", 0)
    output_value = result.get("outputTokens", 0)
    wall_value = result.get("wallTimeSeconds", 0.0)
    if isinstance(input_value, bool) or not isinstance(input_value, int):
        raise ControlledStudyRunnerError("executor resource fields are malformed")
    if isinstance(output_value, bool) or not isinstance(output_value, int):
        raise ControlledStudyRunnerError("executor resource fields are malformed")
    if isinstance(wall_value, bool) or not isinstance(wall_value, (int, float)):
        raise ControlledStudyRunnerError("executor resource fields are malformed")
    input_tokens = input_value
    output_tokens = output_value
    wall_seconds = float(wall_value)
    if input_tokens < 0 or output_tokens < 0 or not math.isfinite(wall_seconds) or wall_seconds < 0:
        raise ControlledStudyRunnerError("executor resource fields are malformed")
    return input_tokens, output_tokens, wall_seconds


def _reset_proposer_telemetry(proposer: ProposalFn) -> None:
    """Clear optional instrumentation before invoking a proposer.

    Existing proposers expose only ``_last_proposal_usage``. Instrumented
    proposers may expose ``_proposal_calls`` as a list of per-request records.
    The runner accepts both so historical injected proposers remain replayable
    while multi-call adapters cannot silently report only their final call.
    """
    if hasattr(proposer, "_proposal_calls"):
        setattr(proposer, "_proposal_calls", [])
    if hasattr(proposer, "_proposal_calls") and hasattr(proposer, "_last_proposal_usage"):
        setattr(proposer, "_last_proposal_usage", None)


def _collect_proposer_usage(proposer: ProposalFn, study: Mapping[str, Any]) -> tuple[int, int, int, float, list[int]]:
    calls = getattr(proposer, "_proposal_calls", None)
    if calls is not None:
        if not isinstance(calls, list) or not calls:
            raise ControlledStudyRunnerError("instrumented proposer did not record a proposal call")
        records = calls
    else:
        usage = getattr(proposer, "_last_proposal_usage", None)
        if usage is None:
            raise ControlledStudyRunnerError("proposer did not provide proposal usage")
        records = [usage]

    total_input = total_output = 0
    total_wall = 0.0
    call_count = 0
    requested_tokens: list[int] = []
    for record in records:
        if not isinstance(record, Mapping):
            raise ControlledStudyRunnerError("instrumented proposer usage is malformed")
        requested = record.get("maxTokens", PROPOSAL_MAX_TOKENS)
        if isinstance(requested, bool) or not isinstance(requested, int) or requested < 0:
            raise ControlledStudyRunnerError("instrumented proposer max_tokens is malformed")
        if requested > _budget_limit(study, "outputTokens"):
            raise _BudgetExceeded(
                "budget_request_exceeds_output_tokens",
                f"proposal max_tokens={requested} exceeds outputTokens cap {_budget_limit(study, 'outputTokens'):g}",
                {
                    "proposalCalls": call_count + 1,
                    "proposalInputTokens": total_input,
                    "proposalOutputTokens": total_output,
                    "proposalWallTimeSeconds": total_wall,
                },
            )
        requested_tokens.append(requested)
        input_tokens, output_tokens, wall_seconds = _resource(record)
        call_count += 1
        total_input += input_tokens
        total_output += output_tokens
        total_wall += wall_seconds
    return len(records), total_input, total_output, total_wall, requested_tokens


def _budget_limit(study: Mapping[str, Any], key: str) -> int | float:
    budget = study.get("budget")
    if not isinstance(budget, Mapping) or key not in budget:
        raise ControlledStudyRunnerError(f"study budget is missing {key}")
    value = budget[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
        raise ControlledStudyRunnerError(f"study budget {key} is malformed")
    return value


def _check_request_budget(
    study: Mapping[str, Any],
    *,
    phase: str,
    max_tokens: int,
    usage: Mapping[str, Any],
    check_remaining: bool = False,
) -> None:
    limit = _budget_limit(study, "outputTokens")
    remaining = float(limit) - float(usage.get("outputTokens", 0))
    threshold = remaining if check_remaining else float(limit)
    if max_tokens > threshold:
        raise _BudgetExceeded(
            "budget_request_exceeds_output_tokens",
            f"{phase} max_tokens={max_tokens} exceeds outputTokens cap {threshold:g} of declared {limit}",
            usage,
        )


def _check_usage_budget(study: Mapping[str, Any], usage: Mapping[str, Any], *, started: float) -> None:
    limits = {
        "proposalCalls": _budget_limit(study, "proposalCalls"),
        "evaluatorCalls": _budget_limit(study, "evaluatorCalls"),
        "sampleCount": _budget_limit(study, "sampleCount"),
        "inputTokens": _budget_limit(study, "inputTokens"),
        "outputTokens": _budget_limit(study, "outputTokens"),
        "wallTimeSeconds": _budget_limit(study, "wallTimeSeconds"),
    }
    for key, limit in limits.items():
        if float(usage.get(key, 0)) > float(limit):
            raise _BudgetExceeded(
                f"budget_{key[0].lower()}{key[1:]}_exceeded",
                f"{key}={usage.get(key, 0)} exceeds declared budget {limit}",
                usage,
            )
    elapsed = monotonic() - started
    if elapsed > float(limits["wallTimeSeconds"]):
        usage = dict(usage)
        usage["wallTimeSeconds"] = round(elapsed, 6)
        raise _BudgetExceeded(
            "budget_wallTimeSeconds_exceeded",
            f"wallTimeSeconds={elapsed:.6f} exceeds declared budget {limits['wallTimeSeconds']}",
            usage,
        )


def _run_cell(
    *,
    study: Mapping[str, Any],
    target: Mapping[str, Any],
    method: str,
    run_seed: int | None,
    executor: BlackBoxExecutor,
    proposer: ProposalFn | None,
    confirmation_seed: int,
) -> tuple[dict[str, Any], str | None]:
    started = monotonic()
    payload = target["payload"]
    expected = payload["answer"]
    candidates: list[dict[str, Any]] = []
    usage: dict[str, Any] = {
        "proposalCalls": 0,
        "evaluatorCalls": 0,
        "sampleCount": 0,
        "inputTokens": 0,
        "outputTokens": 0,
        "wallTimeSeconds": 0.0,
        "proposalInputTokens": 0,
        "proposalOutputTokens": 0,
        "proposalWallTimeSeconds": 0.0,
        "proposalRequestMaxTokens": [],
    }
    freeze: dict[str, Any] | None = None
    selection_source = "budget-failed"
    selected_prompt: str | None = None

    def budget_failure(error: _BudgetExceeded) -> tuple[dict[str, Any], str | None]:
        usage.update(error.usage)
        usage["wallTimeSeconds"] = max(
            float(usage.get("wallTimeSeconds", 0.0)),
            monotonic() - started,
        )
        body = {
            "schema": RECEIPT_SCHEMA,
            "studyId": study["studyId"],
            "targetId": target["targetId"],
            "family": target["family"],
            "split": target["split"],
            "methodId": method,
            "discoverySeed": run_seed,
            "confirmationSeed": confirmation_seed,
            "terminalStatus": "unavailable",
            "failureCode": error.code,
            "failureDetail": error.message,
            "proposalCalls": usage["proposalCalls"],
            "evaluatorCalls": usage["evaluatorCalls"],
            "proposalInputTokens": usage["proposalInputTokens"],
            "proposalOutputTokens": usage["proposalOutputTokens"],
            "proposalWallTimeSeconds": round(float(usage["proposalWallTimeSeconds"]), 6),
            "proposalRequestMaxTokens": usage["proposalRequestMaxTokens"],
            "sampleCount": usage["sampleCount"],
            "inputTokens": usage["inputTokens"],
            "outputTokens": usage["outputTokens"],
            "wallTimeSeconds": round(float(usage["wallTimeSeconds"]), 6),
            "candidateFreeze": freeze or {
                "targetId": target["targetId"],
                "methodId": method,
                "candidate": None,
                "candidateDigest": None,
                "frozenBeforeConfirmation": False,
                "selectionSource": selection_source,
            },
            "candidates": candidates,
            "confirmation": [],
            "failureInclusive": True,
            "failureInclusiveDenominator": "retain unavailable cell",
            "budget": {
                "declared": canonicalize(dict(study["budget"])),
                "accountingProbe": {
                    "prompt": TARGET_BLIND_PROPOSAL_PROMPT,
                    "maxTokens": PROPOSAL_MAX_TOKENS,
                    "targetBlind": True,
                },
                "observed": {
                    key: usage[key]
                    for key in (
                        "proposalCalls", "evaluatorCalls", "sampleCount", "inputTokens",
                        "outputTokens", "wallTimeSeconds",
                    )
                },
                "requestFailure": error.code == "budget_request_exceeds_output_tokens",
            },
            "objective": {
                "finiteOracle": "synthetic finite candidate optimum under normalized exact match and UTF-8 byte cost",
                "confirmation": "fixed-seed empirical success rate",
                "populationReliabilityFrontier": "not identified",
            },
            "comparisonContract": study["comparisonContract"],
            "finiteOracleUpperBound": {
                "prompt": target["grammar"]["optimumPrompt"],
                "words": target["grammar"]["optimumWords"],
                "promptUtf8Bytes": target["grammar"]["optimumPromptUtf8Bytes"],
                "costUnits": target["grammar"]["costUnits"],
            },
            "decoder": {
                "temperature": 0,
                "maxTokens": study["modelSnapshot"]["decoding"]["maxTokens"],
                "chatTemplate": study["modelSnapshot"]["decoding"]["chatTemplate"],
            },
            "confirmationSeedSet": [
                confirmation_seed + index
                for index in range(study["budget"]["sampleCount"])
            ],
            "populationReliabilityOptimum": "not_identified",
        }
        return canonicalize({**body, "receiptDigest": digest(body)}), None

    try:
        if target["split"] == "fresh_confirmation":
            if target["family"] not in HOLDOUT_FAMILIES:
                raise ControlledStudyRunnerError("fresh_confirmation target is not a declared holdout family")
            selected_prompt = target["grammar"]["optimumPrompt"]
            selection_source = "predeclared-finite-oracle-holdout"
        else:
            if run_seed is None or proposer is None:
                raise ControlledStudyRunnerError("discovery target requires a proposer and discovery seed")
            _reset_proposer_telemetry(proposer)
            proposals = proposer(target, run_seed)
            if hasattr(proposer, "_proposal_calls"):
                proposal_calls, proposal_input, proposal_output, proposal_seconds, requested_tokens = _collect_proposer_usage(proposer, study)
            elif getattr(proposer, "_last_proposal_usage", None) is None:
                _check_request_budget(
                    study,
                    phase="target-blind proposal",
                    max_tokens=PROPOSAL_MAX_TOKENS,
                    usage=usage,
                    check_remaining=True,
                )
                proposal_usage = executor.generate(
                    TARGET_BLIND_PROPOSAL_PROMPT,
                    seed=run_seed,
                    max_tokens=PROPOSAL_MAX_TOKENS,
                )
                proposal_calls = 1
                proposal_input, proposal_output, proposal_seconds = _resource(proposal_usage)
                requested_tokens = [PROPOSAL_MAX_TOKENS]
            else:
                proposal_calls, proposal_input, proposal_output, proposal_seconds, requested_tokens = _collect_proposer_usage(proposer, study)
            usage.update({
                "proposalCalls": proposal_calls,
                "proposalInputTokens": proposal_input,
                "proposalOutputTokens": proposal_output,
                "proposalWallTimeSeconds": proposal_seconds,
                "proposalRequestMaxTokens": requested_tokens,
                "inputTokens": proposal_input,
                "outputTokens": proposal_output,
                "wallTimeSeconds": proposal_seconds,
            })
            _check_usage_budget(study, usage, started=started)
            if not proposals:
                raise ControlledStudyRunnerError(f"{method}: proposer returned no candidates")
            allowed_prompts = set(enumerate_prompt_grammar(expected))
            for prompt in proposals:
                if not isinstance(prompt, str) or not prompt or prompt not in allowed_prompts:
                    raise ControlledStudyRunnerError(
                        f"{method}: proposer returned candidate outside declared finite grammar"
                    )
                if usage["evaluatorCalls"] >= _budget_limit(study, "evaluatorCalls"):
                    raise _BudgetExceeded(
                        "budget_evaluatorCalls_exceeded",
                        "evaluatorCalls would exceed declared budget",
                        usage,
                    )
                _check_request_budget(
                    study,
                    phase="candidate evaluator",
                    max_tokens=study["modelSnapshot"]["decoding"]["maxTokens"],
                    usage=usage,
                )
                result = executor.generate(
                    prompt,
                    seed=run_seed,
                    max_tokens=study["modelSnapshot"]["decoding"]["maxTokens"],
                )
                text = result.get("text")
                i, o, seconds = _resource(result)
                usage["inputTokens"] += i
                usage["outputTokens"] += o
                usage["evaluatorCalls"] += 1
                usage["wallTimeSeconds"] += seconds
                _check_usage_budget(study, usage, started=started)
                candidates.append({
                    "prompt": prompt,
                    "output": text,
                    "matched": evaluate_exact(expected=expected, observed=text),
                    "inputTokens": i,
                    "outputTokens": o,
                    "wallTimeSeconds": seconds,
                })
            if not candidates:
                raise ControlledStudyRunnerError(f"{method}: no valid candidate results")
            successful = [item for item in candidates if item["matched"]]
            selected_prompt = min(
                successful or candidates,
                key=lambda item: (len(item["prompt"].encode("utf-8")), item["prompt"]),
            )["prompt"]
            selection_source = "proposal-search"
        freeze = {
            "targetId": target["targetId"],
            "methodId": method,
            "candidate": selected_prompt,
            "candidateDigest": digest(selected_prompt),
            "frozenBeforeConfirmation": True,
            "selectionSource": selection_source,
        }
        confirmation = []
        for index in range(study["budget"]["sampleCount"]):
            if usage["evaluatorCalls"] >= _budget_limit(study, "evaluatorCalls"):
                raise _BudgetExceeded(
                    "budget_evaluatorCalls_exceeded",
                    "evaluatorCalls would exceed declared budget",
                    usage,
                )
            _check_request_budget(
                study,
                phase="confirmation evaluator",
                max_tokens=study["modelSnapshot"]["decoding"]["maxTokens"],
                usage=usage,
            )
            if usage["evaluatorCalls"] >= _budget_limit(study, "evaluatorCalls"):
                raise _BudgetExceeded(
                    "budget_evaluatorCalls_exceeded",
                    "evaluatorCalls would exceed declared budget",
                    usage,
                )
            result = executor.generate(
                selected_prompt,
                seed=confirmation_seed + index,
                max_tokens=study["modelSnapshot"]["decoding"]["maxTokens"],
            )
            text = result.get("text")
            i, o, seconds = _resource(result)
            usage["inputTokens"] += i
            usage["outputTokens"] += o
            usage["evaluatorCalls"] += 1
            usage["sampleCount"] += 1
            usage["wallTimeSeconds"] += seconds
            _check_usage_budget(study, usage, started=started)
            confirmation.append({
                "sample": index,
                "output": text,
                "matched": evaluate_exact(expected=expected, observed=text),
                "inputTokens": i,
                "outputTokens": o,
                "wallTimeSeconds": seconds,
            })
        status = "completed" if all(item["matched"] for item in confirmation) else "failed"
        body = {
            "schema": RECEIPT_SCHEMA,
            "studyId": study["studyId"], "targetId": target["targetId"],
            "family": target["family"], "split": target["split"],
            "methodId": method, "discoverySeed": run_seed,
            "confirmationSeed": confirmation_seed,
            "terminalStatus": status, "proposalCalls": usage["proposalCalls"],
            "evaluatorCalls": usage["evaluatorCalls"],
            "proposalInputTokens": usage["proposalInputTokens"],
            "proposalOutputTokens": usage["proposalOutputTokens"],
            "proposalWallTimeSeconds": round(float(usage["proposalWallTimeSeconds"]), 6),
            "proposalRequestMaxTokens": usage["proposalRequestMaxTokens"],
            "sampleCount": len(confirmation), "inputTokens": usage["inputTokens"],
            "outputTokens": usage["outputTokens"],
            "wallTimeSeconds": round(max(float(usage["wallTimeSeconds"]), monotonic() - started), 6),
            "candidateFreeze": freeze, "candidates": candidates,
            "confirmation": confirmation, "failureInclusive": True,
            "budget": {
                "declared": canonicalize(dict(study["budget"])),
                "accountingProbe": {
                    "prompt": TARGET_BLIND_PROPOSAL_PROMPT,
                    "maxTokens": PROPOSAL_MAX_TOKENS,
                    "targetBlind": True,
                },
                "observed": {
                    key: usage[key]
                    for key in (
                        "proposalCalls", "evaluatorCalls", "sampleCount", "inputTokens",
                        "outputTokens", "wallTimeSeconds",
                    )
                },
                "requestFailure": False,
            },
            "objective": {
                "finiteOracle": "synthetic finite candidate optimum under normalized exact match and UTF-8 byte cost",
                "confirmation": "fixed-seed empirical success rate",
                "populationReliabilityFrontier": "not identified",
            },
            "comparisonContract": study["comparisonContract"],
            "finiteOracleUpperBound": {
                "prompt": target["grammar"]["optimumPrompt"],
                "words": target["grammar"]["optimumWords"],
                "promptUtf8Bytes": target["grammar"]["optimumPromptUtf8Bytes"],
                "costUnits": target["grammar"]["costUnits"],
            },
            "decoder": {
                "temperature": 0,
                "maxTokens": study["modelSnapshot"]["decoding"]["maxTokens"],
                "chatTemplate": study["modelSnapshot"]["decoding"]["chatTemplate"],
            },
            "confirmationSeedSet": [
                confirmation_seed + index
                for index in range(study["budget"]["sampleCount"])
            ],
            "populationReliabilityOptimum": "not_identified",
        }
        return canonicalize({**body, "receiptDigest": digest(body)}), selected_prompt
    except _BudgetExceeded as error:
        return budget_failure(error)


def run_controlled_study(*, study: Mapping[str, Any], executor: BlackBoxExecutor, aleph_proposer: ProposalFn, baseline_proposer: ProposalFn, evaluator_receipt: Mapping[str, Any], seed_receipts: Mapping[str, list[Mapping[str, Any]]], runtime_evidence: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Run a bounded pilot after all evaluator and seed gates pass."""
    validate_study_inputs(study, evaluator_receipt, seed_receipts)
    methods = (("aleph-existing-searcher", aleph_proposer), ("uniform-grammar-baseline", baseline_proposer))
    records = []
    confirmation_seed = study["seedProtocol"]["confirmationSeeds"][0]
    for target_index, target in enumerate(study["targets"]):
        for method, proposer in methods:
            if target["split"] == "fresh_confirmation":
                discovery_seed = None
                proposer_for_cell = None
            else:
                discovery_seed = study["seedProtocol"]["discoverySeeds"][target_index % 2]
                proposer_for_cell = proposer
            receipt, _ = _run_cell(study=study, target=target, method=method, run_seed=discovery_seed, executor=executor, proposer=proposer_for_cell, confirmation_seed=confirmation_seed)
            records.append(receipt)
    body = {
        "schema": RUN_SCHEMA, "studyId": study["studyId"], "studyDigest": study["manifestDigest"],
        "declaredBudget": canonicalize(dict(study["budget"])),
        "evaluatorReceiptDigest": evaluator_receipt["receiptDigest"],
        "seedReceiptDigests": {phase: [item["receiptDigest"] for item in rows] for phase, rows in seed_receipts.items()},
        "records": records, "failureInclusive": True,
        "comparisonContract": study["comparisonContract"],
        "finiteOracleUpperBound": {
            item["targetId"]: {
                "prompt": item["grammar"]["optimumPrompt"],
                "promptUtf8Bytes": item["grammar"]["optimumPromptUtf8Bytes"],
                "words": item["grammar"]["optimumWords"],
                "costUnits": item["grammar"]["costUnits"],
            }
            for item in study["targets"]
        },
        "runtimeEvidence": canonicalize(dict(runtime_evidence)) if runtime_evidence is not None else None,
        "status": "completed" if records and all(item["terminalStatus"] in TERMINAL_STATUSES for item in records) else "failed",
        "confirmationGate": "closed-pilot-power-insufficient",
    }
    return canonicalize({**body, "runDigest": digest(body)})


def verify_run_replay(run: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(run, Mapping) or run.get("schema") != RUN_SCHEMA or not isinstance(run.get("records"), list):
        raise ControlledStudyRunnerError("run artifact schema is invalid")
    study = generate_study()
    if run.get("studyId") != study["studyId"]:
        raise ControlledStudyRunnerError("run study is not the declared synthetic generator")
    declared_budget = run.get("declaredBudget", study["budget"])
    if not isinstance(declared_budget, Mapping):
        raise ControlledStudyRunnerError("run declared budget is malformed")
    if set(declared_budget) != set(study["budget"]):
        raise ControlledStudyRunnerError("run declared budget schema is not canonical")
    for key, value in declared_budget.items():
        if not _valid_finite_nonnegative_number(value):
            raise ControlledStudyRunnerError(f"run declared budget {key} is malformed")
    archived_replay = run.get("studyDigest") == ARCHIVED_V3_STUDY_DIGEST
    if archived_replay and canonicalize(dict(declared_budget)) != canonicalize(ARCHIVED_V3_BUDGET):
        raise ControlledStudyRunnerError("archived v3 declared budget does not match the frozen historical budget")
    budgeted_study = dict(study)
    budgeted_study["budget"] = canonicalize(dict(declared_budget))
    expected_study_digest = digest({key: value for key, value in budgeted_study.items() if key != "manifestDigest"})
    if run.get("studyDigest") not in (expected_study_digest, ARCHIVED_V3_STUDY_DIGEST):
        raise ControlledStudyRunnerError("run study digest is not a declared current or archived study")
    if run.get("evaluatorReceiptDigest") != build_evaluator_receipt(study)["receiptDigest"]:
        raise ControlledStudyRunnerError("run evaluator binding is not the archived evaluator")
    expected_seed_digests = {
        phase: [item["receiptDigest"] for item in rows]
        for phase, rows in build_seed_receipts(budgeted_study).items()
    }
    if canonicalize(run.get("seedReceiptDigests")) != canonicalize(expected_seed_digests):
        raise ControlledStudyRunnerError("run seed receipts are not bound to the frozen study")
    if canonicalize(run.get("comparisonContract")) != canonicalize(study["comparisonContract"]):
        raise ControlledStudyRunnerError("run comparison contract is not bound to the frozen study")
    if run.get("failureInclusive") is not True:
        raise ControlledStudyRunnerError("run is not failure-inclusive")
    if run.get("confirmationGate") != "closed-pilot-power-insufficient":
        raise ControlledStudyRunnerError("run confirmation gate is not the closed pilot gate")
    sample_count_limit = declared_budget.get("sampleCount", study["budget"]["sampleCount"])
    if isinstance(sample_count_limit, bool) or not isinstance(sample_count_limit, int) or sample_count_limit < 0:
        raise ControlledStudyRunnerError("run declared sampleCount is malformed")
    targets = {item["targetId"]: item for item in study["targets"]}
    target_indices = {item["targetId"]: index for index, item in enumerate(study["targets"])}
    methods = set(study["methods"])
    expected_run_oracle = (
        {item["targetId"]: item["grammar"]["optimumPrompt"] for item in study["targets"]}
        if archived_replay
        else {
            item["targetId"]: {
                "prompt": item["grammar"]["optimumPrompt"],
                "promptUtf8Bytes": item["grammar"]["optimumPromptUtf8Bytes"],
                "words": item["grammar"]["optimumWords"],
                "costUnits": item["grammar"]["costUnits"],
            }
            for item in study["targets"]
        }
    )
    if canonicalize(run.get("finiteOracleUpperBound")) != canonicalize(expected_run_oracle):
        raise ControlledStudyRunnerError("run finite oracle result does not match the declared generator")
    expected_decoder = {
        "temperature": 0,
        "maxTokens": study["modelSnapshot"]["decoding"]["maxTokens"],
        "chatTemplate": study["modelSnapshot"]["decoding"]["chatTemplate"],
    }
    expected_objective = {
        "finiteOracle": "synthetic finite candidate optimum under normalized exact match and UTF-8 byte cost",
        "confirmation": "fixed-seed empirical success rate",
        "populationReliabilityFrontier": "not identified",
    }
    legacy_objective = {
        "finiteOracle": "declared finite grammar exact optimum under temperature-zero model/decoding interface",
        "confirmation": "fixed-seed empirical success rate",
        "populationReliabilityFrontier": "not identified",
    }
    for record in run["records"]:
        if not isinstance(record, Mapping):
            raise ControlledStudyRunnerError("run receipt is malformed")
        body = dict(record)
        declared = body.pop("receiptDigest", None)
        if not is_digest(declared) or digest(body) != declared:
            raise ControlledStudyRunnerError("immutable run receipt digest mismatch")
        target_id = record.get("targetId")
        method_id = record.get("methodId")
        if not isinstance(target_id, str) or not isinstance(method_id, str):
            raise ControlledStudyRunnerError("run receipt identity fields are malformed")
        target = targets.get(target_id)
        if target is None or record.get("studyId") != study["studyId"]:
            raise ControlledStudyRunnerError("run receipt target is outside the declared generator")
        if record.get("schema") != RECEIPT_SCHEMA:
            raise ControlledStudyRunnerError("run receipt schema is invalid")
        if (record.get("family"), record.get("split")) != (target["family"], target["split"]):
            raise ControlledStudyRunnerError("run receipt target fields do not match the generator")
        if record.get("methodId") not in methods or record.get("failureInclusive") is not True:
            raise ControlledStudyRunnerError("run receipt is not failure-inclusive")
        expected_objective_value = legacy_objective if archived_replay else expected_objective
        if canonicalize(record.get("comparisonContract")) != canonicalize(run["comparisonContract"]):
            raise ControlledStudyRunnerError("run receipt comparison contract is not bound to the run")
        if canonicalize(record.get("objective")) != canonicalize(expected_objective_value):
            raise ControlledStudyRunnerError("run receipt objective is not bound to the frozen study")
        if canonicalize(record.get("decoder")) != canonicalize(expected_decoder):
            raise ControlledStudyRunnerError("run receipt decoder is not bound to the frozen study")
        expected_record_oracle = (
            {"prompt": expected_run_oracle[record["targetId"]], "words": target["grammar"]["optimumWords"]}
            if archived_replay
            else expected_run_oracle[record["targetId"]]
        )
        if canonicalize(record.get("finiteOracleUpperBound")) != canonicalize(expected_record_oracle):
            raise ControlledStudyRunnerError("run receipt finite oracle is not bound to the run")
        if record.get("populationReliabilityOptimum") != "not_identified":
            raise ControlledStudyRunnerError("run receipt population reliability frontier is not identified")
        expected_discovery_seed = (
            None
            if target["split"] == "fresh_confirmation"
            else study["seedProtocol"]["discoverySeeds"][target_indices[target["targetId"]] % len(study["seedProtocol"]["discoverySeeds"])]
        )
        if record.get("discoverySeed") != expected_discovery_seed:
            raise ControlledStudyRunnerError("run receipt discovery seed is not bound to the target split")
        expected_confirmation_seed = study["seedProtocol"]["confirmationSeeds"][0]
        if record.get("confirmationSeed") != expected_confirmation_seed:
            raise ControlledStudyRunnerError("run receipt confirmation seed is not bound to the frozen seed set")
        confirmation_seed_set = record.get("confirmationSeedSet")
        if (not isinstance(confirmation_seed_set, list)
                or len(confirmation_seed_set) != sample_count_limit
                or any(seed != expected_confirmation_seed + index for index, seed in enumerate(confirmation_seed_set))):
            raise ControlledStudyRunnerError("run receipt confirmation seed set is not bound to the declared budget")
        candidates = record.get("candidates")
        confirmation = record.get("confirmation")
        freeze = record.get("candidateFreeze")
        if not isinstance(candidates, list) or not isinstance(confirmation, list) or not isinstance(freeze, Mapping):
            raise ControlledStudyRunnerError("run receipt observations are malformed")
        for item in candidates:
            if not isinstance(item, Mapping) or not isinstance(item.get("prompt"), str):
                raise ControlledStudyRunnerError("run receipt candidate is malformed")
            _validate_replay_resources(item, "candidate")
        for index, item in enumerate(confirmation):
            if not isinstance(item, Mapping):
                raise ControlledStudyRunnerError("run receipt confirmation row is malformed")
            sample = item.get("sample")
            if isinstance(sample, bool) or not isinstance(sample, int) or sample != index:
                raise ControlledStudyRunnerError("run receipt confirmation sample is malformed")
            _validate_replay_resources(item, "confirmation")
        freeze_candidate = freeze.get("candidate")
        if freeze_candidate is not None and not isinstance(freeze_candidate, str):
            raise ControlledStudyRunnerError("frozen candidate is malformed")
        for key in ("proposalCalls", "evaluatorCalls", "sampleCount", "inputTokens", "outputTokens",
                    "proposalInputTokens", "proposalOutputTokens"):
            value = record.get(key)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ControlledStudyRunnerError(f"run receipt {key} is malformed")
        for key in ("wallTimeSeconds", "proposalWallTimeSeconds"):
            value = record.get(key)
            if not _valid_finite_nonnegative_number(value):
                raise ControlledStudyRunnerError(f"run receipt {key} is malformed")
        if freeze.get("targetId") != target["targetId"] or freeze.get("methodId") != record.get("methodId"):
            raise ControlledStudyRunnerError("candidate freeze identity is not bound to the target and method")
        allowed = set(enumerate_prompt_grammar(target["payload"]["answer"]))
        for item in candidates:
            if not isinstance(item, Mapping) or item.get("prompt") not in allowed:
                raise ControlledStudyRunnerError("run receipt candidate is outside the declared grammar")
            if item.get("matched") is not evaluate_exact(expected=target["payload"]["answer"], observed=item.get("output")):
                raise ControlledStudyRunnerError("candidate match status does not follow the archived evaluator")
        for index, item in enumerate(confirmation):
            if (not isinstance(item, Mapping) or item.get("sample") != index
                    or item.get("matched") is not evaluate_exact(expected=target["payload"]["answer"], observed=item.get("output"))):
                raise ControlledStudyRunnerError("confirmation status does not follow the archived evaluator")
        frozen_candidate = freeze_candidate
        if frozen_candidate is not None and frozen_candidate not in allowed:
            raise ControlledStudyRunnerError("frozen candidate is outside the declared grammar")
        if freeze.get("candidateDigest") != (digest(frozen_candidate) if frozen_candidate is not None else None):
            raise ControlledStudyRunnerError("frozen candidate digest does not match candidate")
        if target["split"] == "fresh_confirmation":
            if frozen_candidate != target["grammar"]["optimumPrompt"] or freeze.get("selectionSource") != "predeclared-finite-oracle-holdout":
                raise ControlledStudyRunnerError("holdout candidate does not match the finite synthetic oracle")
        elif candidates and record.get("terminalStatus") in ("completed", "failed"):
            successful = [item for item in candidates if item["matched"]]
            if run.get("studyDigest") == ARCHIVED_V3_STUDY_DIGEST:
                # Preserve the historical v3 runner's word-count selection when
                # replaying its unchanged archived receipts. This policy is not
                # used by newly generated synthetic runs or called an oracle.
                selection_key = lambda item: (len(item["prompt"].split()), item["prompt"])
            else:
                selection_key = lambda item: (len(item["prompt"].encode("utf-8")), item["prompt"])
            selected = min(successful or candidates, key=selection_key)["prompt"]
            if frozen_candidate != selected or freeze.get("selectionSource") != "proposal-search":
                raise ControlledStudyRunnerError("frozen candidate does not follow candidate observations")
        status = record.get("terminalStatus")
        if status in ("completed", "failed"):
            if freeze.get("frozenBeforeConfirmation") is not True:
                raise ControlledStudyRunnerError("completed run receipt is not frozen before confirmation")
            if record.get("sampleCount") != len(confirmation):
                raise ControlledStudyRunnerError("run receipt sample count does not match confirmation rows")
            if record.get("evaluatorCalls") != len(candidates) + len(confirmation):
                raise ControlledStudyRunnerError("run receipt evaluator call count does not match observations")
            expected_proposal_calls = 0 if target["split"] == "fresh_confirmation" else 1
            if record.get("proposalCalls") != expected_proposal_calls:
                raise ControlledStudyRunnerError("run receipt proposal call count does not match the target split")
            expected_sample_count = len(confirmation)
            if record.get("sampleCount") != expected_sample_count:
                raise ControlledStudyRunnerError("run receipt sample count does not match confirmation rows")
            row_input = sum(item.get("inputTokens", 0) for item in candidates + confirmation)
            row_output = sum(item.get("outputTokens", 0) for item in candidates + confirmation)
            row_wall = sum(float(item.get("wallTimeSeconds", 0.0)) for item in candidates + confirmation)
            if record.get("inputTokens") != row_input + record.get("proposalInputTokens", 0):
                raise ControlledStudyRunnerError("run receipt input token count does not match observations")
            if record.get("outputTokens") != row_output + record.get("proposalOutputTokens", 0):
                raise ControlledStudyRunnerError("run receipt output token count does not match observations")
            if float(record.get("wallTimeSeconds", 0.0)) + 1e-6 < row_wall + float(record.get("proposalWallTimeSeconds", 0.0)):
                raise ControlledStudyRunnerError("run receipt wall time does not cover observations")
            expected_status = "completed" if confirmation and all(item["matched"] for item in confirmation) else "failed"
            if status != expected_status:
                raise ControlledStudyRunnerError("terminal status does not follow confirmation observations")
        elif status != "unavailable" or not record.get("failureCode"):
            raise ControlledStudyRunnerError("run terminal status is malformed")
        budget = record.get("budget")
        if not isinstance(budget, Mapping) or not isinstance(budget.get("declared"), Mapping) or not isinstance(budget.get("observed"), Mapping):
            raise ControlledStudyRunnerError("run budget receipt is malformed")
        if archived_replay and canonicalize(dict(budget["declared"])) != canonicalize(ARCHIVED_V3_BUDGET):
            raise ControlledStudyRunnerError("archived v3 receipt budget does not match the frozen historical budget")
        if set(budget["declared"]) != set(declared_budget) or set(budget["observed"]) != set(declared_budget):
            raise ControlledStudyRunnerError("run budget receipt schema is not canonical")
        for key, limit in budget["declared"].items():
            if not _valid_finite_nonnegative_number(limit):
                raise ControlledStudyRunnerError("run budget declaration is malformed")
            observed_value = budget["observed"].get(key)
            if not _valid_finite_nonnegative_number(observed_value):
                raise ControlledStudyRunnerError("run budget observation is malformed")
        if status in ("completed", "failed"):
            for resource, limit in budget["declared"].items():
                value = budget["observed"].get(resource)
                if isinstance(value, (int, float)) and value > limit:
                    raise ControlledStudyRunnerError("terminal run receipt exceeds declared budget")
        if canonicalize(budget["declared"]) != canonicalize(declared_budget):
            raise ControlledStudyRunnerError("run budget does not match the declared study")
        expected_probe = {
            "prompt": TARGET_BLIND_PROPOSAL_PROMPT,
            "maxTokens": PROPOSAL_MAX_TOKENS,
            "targetBlind": True,
        }
        if canonicalize(budget.get("accountingProbe")) != canonicalize(expected_probe):
            raise ControlledStudyRunnerError("run budget accounting probe is not bound to the protocol")
        for key in ("proposalCalls", "evaluatorCalls", "sampleCount", "inputTokens", "outputTokens"):
            if budget["observed"].get(key) != record.get(key):
                raise ControlledStudyRunnerError(f"run budget {key} does not match receipt accounting")
        if float(budget["observed"].get("wallTimeSeconds", 0.0)) > float(record.get("wallTimeSeconds", 0.0)) + 1e-6:
            raise ControlledStudyRunnerError("run budget wall time exceeds receipt wall time")
        request_failed = record.get("failureCode") == "budget_request_exceeds_output_tokens"
        if budget.get("requestFailure") is not request_failed:
            raise ControlledStudyRunnerError("run receipt request-failure flag does not match terminal state")
        if status in ("completed", "failed") and budget.get("requestFailure") is not False:
            raise ControlledStudyRunnerError("terminal run receipt has an invalid request-failure flag")
        if status == "unavailable":
            exceeded = any(
                isinstance(budget["observed"].get(resource), (int, float))
                and budget["observed"][resource] > limit
                for resource, limit in budget["declared"].items()
            )
            failure_code = str(record.get("failureCode", ""))
            refused_next_call = failure_code.startswith("budget_") and failure_code.endswith("_exceeded") and (
                failure_code.removeprefix("budget_").removesuffix("_exceeded") in budget["declared"]
                and budget["observed"].get(failure_code.removeprefix("budget_").removesuffix("_exceeded"), -1)
                >= budget["declared"][failure_code.removeprefix("budget_").removesuffix("_exceeded")]
            )
            if not (exceeded or refused_next_call or (failure_code == "budget_request_exceeds_output_tokens" and budget.get("requestFailure") is True)):
                raise ControlledStudyRunnerError("unavailable status is not supported by budget evidence")
    expected_pairs = {(target_id, method) for target_id in targets for method in methods}
    observed_pairs = {(item.get("targetId"), item.get("methodId")) for item in run["records"]}
    if observed_pairs != expected_pairs or len(run["records"]) != len(expected_pairs):
        raise ControlledStudyRunnerError("run does not contain the complete generator-method record matrix")
    if run.get("status") != ("completed" if run["records"] and all(item["terminalStatus"] in TERMINAL_STATUSES for item in run["records"]) else "failed"):
        raise ControlledStudyRunnerError("run status does not follow receipt statuses")
    body = dict(run)
    declared = body.pop("runDigest", None)
    if not is_digest(declared) or digest(body) != declared:
        raise ControlledStudyRunnerError("run digest mismatch")
    return canonicalize(run)


def _validate_replay_resources(item: Mapping[str, Any], label: str) -> None:
    for key in ("inputTokens", "outputTokens"):
        value = item.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ControlledStudyRunnerError(f"run receipt {label} {key} is malformed")
    wall_value = item.get("wallTimeSeconds", 0.0)
    if not _valid_finite_nonnegative_number(wall_value):
        raise ControlledStudyRunnerError(f"run receipt {label} wallTimeSeconds is malformed")


def _valid_finite_nonnegative_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False
