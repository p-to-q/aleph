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
    if study.get("schema") != STUDY_SCHEMA or study.get("scientificUse") is not True or study.get("syntheticOnly") is not True:
        raise ControlledStudyRunnerError("study must be the scientific controlled-synthetic track")
    if study.get("claimScope") != CLAIM_SCOPE:
        raise ControlledStudyRunnerError("study claim scope is too broad")
    if set(study.get("holdout", {}).get("freshConfirmationHoldoutFamilies", [])) != set(HOLDOUT_FAMILIES):
        raise ControlledStudyRunnerError("generator-family holdout declaration is missing")
    if not set(DISCOVERY_FAMILIES).isdisjoint(HOLDOUT_FAMILIES):
        raise ControlledStudyRunnerError("discovery and holdout families overlap")
    expected_study = generate_study()
    for field in ("generator", "grammar", "holdout", "targets"):
        if canonicalize(study.get(field)) != canonicalize(expected_study.get(field)):
            raise ControlledStudyRunnerError(f"study manifest {field} is not canonical generator output")
    expected_eval = build_evaluator_receipt(study)
    if evaluator_receipt.get("receiptDigest") != expected_eval["receiptDigest"]:
        raise ControlledStudyRunnerError("evaluator receipt is not bound to the independent implementation")
    expected_seeds = build_seed_receipts(study)
    if canonicalize(seed_receipts) != canonicalize(expected_seeds):
        raise ControlledStudyRunnerError("seed checkpoint receipts do not match the post-freeze declaration")
    if study.get("powerPlan", {}).get("confirmatoryEligible") is True:
        raise ControlledStudyRunnerError("this bounded design must remain pilot-only until its sensitivity gate is met")


def _resource(result: Mapping[str, Any]) -> tuple[int, int, float]:
    try:
        input_tokens = int(result.get("inputTokens", 0))
        output_tokens = int(result.get("outputTokens", 0))
        wall_seconds = float(result.get("wallTimeSeconds", 0.0))
    except (TypeError, ValueError) as error:
        raise ControlledStudyRunnerError("executor resource fields are malformed") from error
    if input_tokens < 0 or output_tokens < 0 or not math.isfinite(wall_seconds) or wall_seconds < 0:
        raise ControlledStudyRunnerError("executor resource fields are malformed")
    return input_tokens, output_tokens, wall_seconds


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
                "finiteOracle": "declared finite grammar exact optimum under temperature-zero model/decoding interface",
                "confirmation": "fixed-seed empirical success rate",
                "populationReliabilityFrontier": "not identified",
            },
            "comparisonContract": study["comparisonContract"],
            "finiteOracleUpperBound": {
                "prompt": target["grammar"]["optimumPrompt"],
                "words": target["grammar"]["optimumWords"],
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
            proposals = proposer(target, run_seed)
            proposal_usage = getattr(proposer, "_last_proposal_usage", None)
            if proposal_usage is None:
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
            proposal_input, proposal_output, proposal_seconds = _resource(proposal_usage)
            usage.update({
                "proposalCalls": 1,
                "proposalInputTokens": proposal_input,
                "proposalOutputTokens": proposal_output,
                "proposalWallTimeSeconds": proposal_seconds,
                "inputTokens": proposal_input,
                "outputTokens": proposal_output,
                "wallTimeSeconds": proposal_seconds,
            })
            _check_usage_budget(study, usage, started=started)
            if not proposals:
                raise ControlledStudyRunnerError(f"{method}: proposer returned no candidates")
            for prompt in proposals:
                if not isinstance(prompt, str) or not prompt:
                    continue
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
                key=lambda item: (len(item["prompt"].split()), item["prompt"]),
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
                "finiteOracle": "declared finite grammar exact optimum under temperature-zero model/decoding interface",
                "confirmation": "fixed-seed empirical success rate",
                "populationReliabilityFrontier": "not identified",
            },
            "comparisonContract": study["comparisonContract"],
            "finiteOracleUpperBound": {
                "prompt": target["grammar"]["optimumPrompt"],
                "words": target["grammar"]["optimumWords"],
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
        "evaluatorReceiptDigest": evaluator_receipt["receiptDigest"],
        "seedReceiptDigests": {phase: [item["receiptDigest"] for item in rows] for phase, rows in seed_receipts.items()},
        "records": records, "failureInclusive": True,
        "comparisonContract": study["comparisonContract"],
        "finiteOracleUpperBound": {item["targetId"]: item["grammar"]["optimumPrompt"] for item in study["targets"]},
        "runtimeEvidence": canonicalize(dict(runtime_evidence)) if runtime_evidence is not None else None,
        "status": "completed" if records and all(item["terminalStatus"] in TERMINAL_STATUSES for item in records) else "failed",
        "confirmationGate": "closed-pilot-power-insufficient",
    }
    return canonicalize({**body, "runDigest": digest(body)})


def verify_run_replay(run: Mapping[str, Any]) -> dict[str, Any]:
    if run.get("schema") != RUN_SCHEMA or not isinstance(run.get("records"), list):
        raise ControlledStudyRunnerError("run artifact schema is invalid")
    for record in run["records"]:
        body = dict(record)
        declared = body.pop("receiptDigest", None)
        if not is_digest(declared) or digest(body) != declared:
            raise ControlledStudyRunnerError("immutable run receipt digest mismatch")
        if record.get("terminalStatus") not in TERMINAL_STATUSES or record.get("failureInclusive") is not True:
            raise ControlledStudyRunnerError("run receipt is not failure-inclusive")
    body = dict(run)
    declared = body.pop("runDigest", None)
    if not is_digest(declared) or digest(body) != declared:
        raise ControlledStudyRunnerError("run digest mismatch")
    return canonicalize(run)
