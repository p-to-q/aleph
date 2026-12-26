"""Failure-inclusive synthetic Qwen3 activation-interchange matrix contract.

This module has no MLX dependency and never loads or downloads a model. A
caller injects a tokenizer and a backend implementing ``forward`` plus
``forward_count``. The checked-in tests use a fake backend. The resulting
artifact is an engineering screen within one arithmetic task family, not a
benchmark, statistical analysis, or mechanism claim.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, digest_bytes, is_digest


SCHEMA = "aleph-synthetic-qwen3-interchange-matrix/0.1.0"
MODEL_ID = "mlx-community/Qwen3-1.7B-4bit"
MODEL_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
TASK_VALUES = tuple(range(2, 8))
LAYER_INDICES = (3, 13)
PRIMARY_LAYER_INDEX = 3
CONTROL_LAYER_INDEX = 13
DONOR_CONDITIONS = ("same_answer", "wrong_answer")
TOLERANCE = 1e-5
TASK_ORACLE_ID = "integer-addition-v1"
TASK_ORACLE_PREDICATE = "answer equals the sum of the two displayed integer operands"
PHASES = ("tokenizerValidation", "ordinaryForward", "captureOnly", "noOpReplacement", "interchange")


class InterchangeMatrixError(ValueError):
    """Raised when a matrix design or receipt is invalid."""


def task_spec(a: int) -> dict[str, Any]:
    if isinstance(a, bool) or not isinstance(a, int) or a not in TASK_VALUES:
        raise InterchangeMatrixError(f"a must be an integer in {TASK_VALUES!r}")
    return {
        "taskId": f"addition-a{a}-v1",
        "a": a,
        "recipient": {
            "prompt": f"Compute {a} plus 1. Reply with the integer only.",
            "answer": str(a + 1),
        },
        "sameAnswerDonor": {
            "prompt": f"Compute 1 plus {a}. Reply with the integer only.",
            "answer": str(a + 1),
        },
        "wrongAnswerDonor": {
            "prompt": f"Compute {a} plus 2. Reply with the integer only.",
            "answer": str(a + 2),
        },
        "foil": str(a + 2),
        "oracle": {
            "id": TASK_ORACLE_ID,
            "predicate": TASK_ORACLE_PREDICATE,
            "recipientAnswer": a + 1,
            "sameAnswerDonorAnswer": a + 1,
            "wrongAnswerDonorAnswer": a + 2,
        },
    }


def matrix_plan() -> list[dict[str, Any]]:
    """Return the frozen 6 × 2 × 2 cell grid in canonical order."""
    plan: list[dict[str, Any]] = []
    for a in TASK_VALUES:
        task = task_spec(a)
        for layer_index in LAYER_INDICES:
            for donor_condition in DONOR_CONDITIONS:
                donor = task["sameAnswerDonor" if donor_condition == "same_answer" else "wrongAnswerDonor"]
                row_id = f"a{a}-layer{layer_index}-{donor_condition}"
                plan.append({
                    "rowId": row_id,
                    "taskId": task["taskId"],
                    "a": a,
                    "layerIndex": layer_index,
                    "layerRole": "primary" if layer_index == PRIMARY_LAYER_INDEX else "control",
                    "donorCondition": donor_condition,
                    "recipientPrompt": task["recipient"]["prompt"],
                    "recipientAnswer": task["recipient"]["answer"],
                    "sameAnswerDonorPrompt": task["sameAnswerDonor"]["prompt"],
                    "wrongAnswerDonorPrompt": task["wrongAnswerDonor"]["prompt"],
                    "selectedDonorPrompt": donor["prompt"],
                    "selectedDonorAnswer": donor["answer"],
                    "recipientFoil": task["foil"],
                })
    return plan


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise InterchangeMatrixError(f"{where}: expected a non-empty string")
    return value


def _integer(value: Any, where: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise InterchangeMatrixError(f"{where}: expected an integer >= {minimum}")
    return value


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InterchangeMatrixError(f"{where}: expected an object")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise InterchangeMatrixError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise InterchangeMatrixError(f"{where}: missing field(s): {', '.join(missing)}")


def _sequence(value: Any, where: str, *, allow_empty: bool = False) -> list[Any]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, (list, tuple)):
        raise InterchangeMatrixError(f"{where}: expected a sequence")
    result = list(value)
    if not result and not allow_empty:
        raise InterchangeMatrixError(f"{where}: expected a non-empty sequence")
    return result


def _token_ids(tokenizer: Any, prompt: str) -> tuple[str, list[int]]:
    try:
        rendered = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
    except TypeError:
        rendered = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
        )
    if not isinstance(rendered, str) or not rendered:
        raise InterchangeMatrixError("rendered chat prompt must be a non-empty string")
    ids = [int(item) for item in _sequence(tokenizer.encode(rendered), "rendered prompt token IDs")]
    return rendered, ids


def _single_token_append(tokenizer: Any, rendered: str, prompt_ids: Sequence[int], label: str) -> int:
    label_ids = [int(item) for item in _sequence(tokenizer.encode(label), "label token IDs")]
    if len(label_ids) != 1:
        raise InterchangeMatrixError(f"answer and foil labels must each be exactly one token, got {label!r}")
    completion = [int(item) for item in _sequence(tokenizer.encode(rendered + label), "completion token IDs")]
    if completion[:-1] != list(prompt_ids) or completion[-1] != label_ids[0]:
        raise InterchangeMatrixError("label must append as one unchanged token to rendered prompt")
    return label_ids[0]


def validate_task_tokenization(tokenizer: Any, a: int) -> dict[str, Any]:
    """Bind all three prompts and one-token target/foil IDs for one task."""
    task = task_spec(a)
    prompts = {
        "recipient": task["recipient"]["prompt"],
        "same_answer": task["sameAnswerDonor"]["prompt"],
        "wrong_answer": task["wrongAnswerDonor"]["prompt"],
    }
    rendered: dict[str, str] = {}
    ids: dict[str, list[int]] = {}
    for role, prompt in prompts.items():
        rendered[role], ids[role] = _token_ids(tokenizer, prompt)
    lengths = {len(value) for value in ids.values()}
    if len(lengths) != 1:
        raise InterchangeMatrixError("recipient and donor prompts must have equal token lengths")
    labels = {task["recipient"]["answer"], task["foil"]}
    if any(label in text for label in labels for text in rendered.values()):
        raise InterchangeMatrixError("recipient answer or foil appears in a rendered prompt")
    token_labels = {
        label: _single_token_append(tokenizer, rendered["recipient"], ids["recipient"], label)
        for label in sorted(labels)
    }
    donor_answer_ids = {
        "same_answer": _single_token_append(
            tokenizer, rendered["same_answer"], ids["same_answer"], task["sameAnswerDonor"]["answer"]
        ),
        "wrong_answer": _single_token_append(
            tokenizer, rendered["wrong_answer"], ids["wrong_answer"], task["wrongAnswerDonor"]["answer"]
        ),
    }
    if donor_answer_ids["same_answer"] != token_labels[task["recipient"]["answer"]]:
        raise InterchangeMatrixError("same-answer donor token ID differs from recipient target token ID")
    if donor_answer_ids["wrong_answer"] != token_labels[task["foil"]]:
        raise InterchangeMatrixError("wrong-answer donor token ID differs from recipient foil token ID")
    return {
        "task": task,
        "prompts": {
            role: {
                "text": prompts[role],
                "rendered": rendered[role],
                "tokenIds": ids[role],
                "promptDigest": digest({"rendered": rendered[role], "tokenIds": ids[role]}),
            }
            for role in prompts
        },
        "answerTokenIds": {
            "recipient": token_labels[task["recipient"]["answer"]],
            "foil": token_labels[task["foil"]],
            "sameAnswerDonor": donor_answer_ids["same_answer"],
            "wrongAnswerDonor": donor_answer_ids["wrong_answer"],
        },
        "position": len(ids["recipient"]) - 1,
        "alignment": "equal-length rendered token sequences; patch at final prompt token",
        "taskOracleDigest": digest(task["oracle"]),
    }


def _finite_vector(value: Any, where: str) -> list[float]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (list, tuple)) and len(value) == 1 and isinstance(value[0], (list, tuple)):
        value = value[0]
    result = [float(item) for item in _sequence(value, where)]
    if any(not math.isfinite(item) for item in result):
        raise InterchangeMatrixError(f"{where}: logits must all be finite")
    return result


def _logits_digest(logits: Sequence[float]) -> str:
    return digest({"logits": [float(item) for item in logits]})


def _margin(logits: Sequence[float], answer_id: int, foil_id: int) -> float:
    if min(answer_id, foil_id) < 0 or max(answer_id, foil_id) >= len(logits):
        raise InterchangeMatrixError("answer or foil token ID is outside the logit vocabulary")
    return float(logits[answer_id] - logits[foil_id])


def _max_abs_difference(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise InterchangeMatrixError("logit vector length changed between control passes")
    return max((abs(a - b) for a, b in zip(left, right)), default=math.inf)


def _activation_record(activation: Any) -> dict[str, Any]:
    shape = [int(item) for item in activation.shape] if hasattr(activation, "shape") else None
    dtype = str(activation.dtype) if hasattr(activation, "dtype") else "python-numeric"
    if hasattr(activation, "tolist"):
        activation = activation.tolist()
    values = activation
    if shape is None:
        current = values
        shape = []
        while isinstance(current, (list, tuple)):
            shape.append(len(current))
            current = current[0] if current else None
    return {"shape": shape, "dtype": dtype, "sha256": digest({"activation": values})}


def _forward(backend: Any, token_ids: Sequence[int], *, layer_index: int | None = None, position: int | None = None, donor: Any = None) -> tuple[list[float], Any]:
    result = backend.forward(token_ids, layer_index=layer_index, position=position, donor=donor)
    result = _mapping(result, "backend forward result")
    if set(result) != {"logits", "activation"}:
        raise InterchangeMatrixError("backend must return exactly logits and activation")
    return _finite_vector(result["logits"], "backend logits"), result["activation"]


def _failed_row(planned: Mapping[str, Any], *, phase: str, error: Exception, calls: int, phase_counts: Mapping[str, int]) -> dict[str, Any]:
    return {
        "rowId": planned["rowId"],
        "taskId": planned["taskId"],
        "a": planned["a"],
        "layerIndex": planned["layerIndex"],
        "layerRole": planned["layerRole"],
        "donorCondition": planned["donorCondition"],
        "status": "failed",
        "failure": {
            "code": "synthetic_interchange_cell_failed",
            "phase": phase,
            "errorType": type(error).__name__,
            "detailDigest": digest({"message": str(error)}),
        },
        "forwardCalls": calls,
        "forwardCallsByPhase": {phase: int(phase_counts.get(phase, 0)) for phase in PHASES[1:]},
    }


def _run_cell(backend: Any, tokenizer: Any, planned: Mapping[str, Any]) -> dict[str, Any]:
    start = _integer(getattr(backend, "forward_count", None), "backend.forward_count")
    phase_counts: dict[str, int] = {}
    current_phase = "tokenizerValidation"

    def phase_call(phase: str, callback: Any) -> Any:
        before = _integer(getattr(backend, "forward_count", None), "backend.forward_count")
        try:
            return callback()
        finally:
            after = _integer(getattr(backend, "forward_count", None), "backend.forward_count")
            if after < before:
                raise InterchangeMatrixError("backend.forward_count must be monotone")
            phase_counts[phase] = phase_counts.get(phase, 0) + after - before

    try:
        task = validate_task_tokenization(tokenizer, int(planned["a"]))
        prompt = task["prompts"]["recipient"]["tokenIds"]
        donor_role = planned["donorCondition"]
        donor_prompt_role = "same_answer" if donor_role == "same_answer" else "wrong_answer"
        donor_prompt = task["prompts"][donor_prompt_role]["tokenIds"]
        position = int(task["position"])
        layer = int(planned["layerIndex"])
        current_phase = "ordinaryForward"
        ordinary_recipient, ordinary_recipient_activation = phase_call(
            "ordinaryForward", lambda: _forward(backend, prompt)
        )
        ordinary_donor, ordinary_donor_activation = phase_call(
            "ordinaryForward", lambda: _forward(backend, donor_prompt)
        )
        current_phase = "captureOnly"
        capture_recipient, recipient_activation = phase_call(
            "captureOnly", lambda: _forward(backend, prompt, layer_index=layer, position=position)
        )
        capture_donor, donor_activation = phase_call(
            "captureOnly", lambda: _forward(backend, donor_prompt, layer_index=layer, position=position)
        )
        if recipient_activation is None or donor_activation is None:
            raise InterchangeMatrixError("capture-only pass returned a missing activation")
        capture_error = max(
            _max_abs_difference(ordinary_recipient, capture_recipient),
            _max_abs_difference(ordinary_donor, capture_donor),
        )
        if capture_error > TOLERANCE:
            raise InterchangeMatrixError("capture-only logits exceeded frozen tolerance")
        current_phase = "noOpReplacement"
        noop_recipient, _ = phase_call(
            "noOpReplacement",
            lambda: _forward(backend, prompt, layer_index=layer, position=position, donor=recipient_activation),
        )
        noop_donor, _ = phase_call(
            "noOpReplacement",
            lambda: _forward(backend, donor_prompt, layer_index=layer, position=position, donor=donor_activation),
        )
        noop_error = max(
            _max_abs_difference(ordinary_recipient, noop_recipient),
            _max_abs_difference(ordinary_donor, noop_donor),
        )
        if noop_error > TOLERANCE:
            raise InterchangeMatrixError("same-prompt no-op replacement exceeded frozen tolerance")
        current_phase = "interchange"
        patched_recipient, _ = phase_call(
            "interchange",
            lambda: _forward(backend, prompt, layer_index=layer, position=position, donor=donor_activation),
        )
        ids = task["answerTokenIds"]
        recipient_answer_id, recipient_foil_id = ids["recipient"], ids["foil"]
        donor_answer_id = ids["sameAnswerDonor" if donor_role == "same_answer" else "wrongAnswerDonor"]
        donor_comparison_id = recipient_foil_id if donor_role == "same_answer" else recipient_answer_id
        baseline_margin = _margin(ordinary_recipient, recipient_answer_id, recipient_foil_id)
        patched_margin = _margin(patched_recipient, recipient_answer_id, recipient_foil_id)
        donor_margin = _margin(ordinary_donor, donor_answer_id, donor_comparison_id)
        end = _integer(getattr(backend, "forward_count", None), "backend.forward_count")
        return {
            "rowId": planned["rowId"],
            "taskId": planned["taskId"],
            "a": planned["a"],
            "layerIndex": layer,
            "layerRole": planned["layerRole"],
            "donorCondition": donor_role,
            "status": "completed",
            "failure": None,
            "position": position,
            "promptTokenCounts": {"recipient": len(prompt), "donor": len(donor_prompt)},
            "promptBindings": {
                role: {
                    "promptText": value["text"],
                    "renderedText": value["rendered"],
                    "tokenIds": list(value["tokenIds"]),
                    "promptDigest": value["promptDigest"],
                }
                for role, value in task["prompts"].items()
            },
            "tokenBindings": {
                "recipientAnswerText": task["task"]["recipient"]["answer"],
                "recipientFoilText": task["task"]["foil"],
                "sameAnswerDonorAnswerText": task["task"]["sameAnswerDonor"]["answer"],
                "wrongAnswerDonorAnswerText": task["task"]["wrongAnswerDonor"]["answer"],
                "recipientAnswerTokenId": recipient_answer_id,
                "recipientFoilTokenId": recipient_foil_id,
                "sameAnswerDonorAnswerTokenId": ids["sameAnswerDonor"],
                "wrongAnswerDonorAnswerTokenId": ids["wrongAnswerDonor"],
                "donorAnswerTokenId": donor_answer_id,
                "donorComparisonTokenId": donor_comparison_id,
                "taskOracleDigest": task["taskOracleDigest"],
            },
            "controls": {
                "captureOnlyMaxAbsError": capture_error,
                "noOpMaxAbsError": noop_error,
                "captureOnlyPassed": capture_error <= TOLERANCE,
                "noOpPassed": noop_error <= TOLERANCE,
            },
            "logitMargins": {
                "recipientTargetMinusFoil": {
                    "answerTokenId": recipient_answer_id,
                    "foilTokenId": recipient_foil_id,
                    "baseline": baseline_margin,
                    "patched": patched_margin,
                    "delta": patched_margin - baseline_margin,
                },
                "donorAnswerMinusComparison": {
                    "answerTokenId": donor_answer_id,
                    "comparisonTokenId": donor_comparison_id,
                    "baseline": donor_margin,
                },
            },
            "logitDigests": {
                "recipientOrdinary": _logits_digest(ordinary_recipient),
                "donorOrdinary": _logits_digest(ordinary_donor),
                "recipientCaptureOnly": _logits_digest(capture_recipient),
                "donorCaptureOnly": _logits_digest(capture_donor),
                "recipientNoOp": _logits_digest(noop_recipient),
                "donorNoOp": _logits_digest(noop_donor),
                "recipientPatched": _logits_digest(patched_recipient),
            },
            "activations": {
                "recipient": _activation_record(recipient_activation),
                "donor": _activation_record(donor_activation),
            },
            "forwardCalls": end - start,
            "forwardCallsByPhase": {phase: int(phase_counts.get(phase, 0)) for phase in PHASES[1:]},
            "interpretation": "single synthetic task-family engineering observation; no inference or mechanism claim",
        }
    except Exception as error:
        end = _integer(getattr(backend, "forward_count", start), "backend.forward_count")
        return _failed_row(
            planned,
            phase=current_phase,
            error=error,
            calls=max(0, end - start),
            phase_counts=phase_counts,
        )


def run_matrix(backend: Any, tokenizer: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Execute the frozen matrix using an injected backend and tokenizer."""
    if not callable(getattr(backend, "forward", None)):
        raise InterchangeMatrixError("backend must expose forward(token_ids, layer_index, position, donor)")
    _integer(getattr(backend, "forward_count", None), "backend.forward_count")
    planned = matrix_plan()
    rows = [_run_cell(backend, tokenizer, item) for item in planned]
    return planned, rows


def _design_payload() -> dict[str, Any]:
    return canonicalize({
        "taskValues": list(TASK_VALUES),
        "promptTemplate": "Compute {left} plus {right}. Reply with the integer only.",
        "recipientOperands": ["a", 1],
        "sameAnswerDonorOperands": [1, "a"],
        "wrongAnswerDonorOperands": ["a", 2],
        "recipientAnswerRule": "a + 1",
        "recipientFoilRule": "a + 2",
        "layers": [
            {"index": PRIMARY_LAYER_INDEX, "role": "primary"},
            {"index": CONTROL_LAYER_INDEX, "role": "control"},
        ],
        "donorConditions": list(DONOR_CONDITIONS),
        "patchSite": "post-block residual at final rendered prompt token",
        "controls": ["ordinary forward", "capture-only equivalence", "same-prompt no-op replacement"],
        "tolerance": TOLERANCE,
        "plannedRows": 24,
        "failurePolicy": "retain one terminal row for every planned task-layer-donor cell",
        "inferencePolicy": "no statistical inference, causal claim, or mechanism conclusion",
    })


def make_receipt(*, metadata: Mapping[str, Any], planned_rows: Sequence[Mapping[str, Any]], rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if not isinstance(metadata, Mapping):
        raise InterchangeMatrixError("metadata must be a mapping")
    if [dict(item) for item in planned_rows] != matrix_plan():
        raise InterchangeMatrixError("plannedRows must equal the frozen 24-cell matrix")
    if len(rows) != len(planned_rows):
        raise InterchangeMatrixError("receipt must retain one terminal row per planned cell")
    if [item.get("rowId") for item in rows] != [item["rowId"] for item in planned_rows]:
        raise InterchangeMatrixError("terminal rows must match planned row identities and order")
    payload = canonicalize({
        "schema": SCHEMA,
        "scope": "synthetic-only one-family engineering screen; excluded from scientific and benchmark denominators",
        "scientificUse": False,
        "modelDesign": {"id": MODEL_ID, "revision": MODEL_REVISION},
        "metadata": dict(metadata),
        "design": _design_payload(),
        "designDigest": digest(_design_payload()),
        "plannedRows": [dict(item) for item in planned_rows],
        "rows": [dict(item) for item in rows],
        "summary": {
            "plannedRows": len(rows),
            "completedRows": sum(item.get("status") == "completed" for item in rows),
            "failedRows": sum(item.get("status") == "failed" for item in rows),
            "actualForwardCalls": sum(int(item.get("forwardCalls", 0)) for item in rows),
        },
    })
    receipt = {"receiptDigest": digest(payload), **payload}
    _validate_receipt(receipt)
    return receipt


def _validate_row(planned: Mapping[str, Any], row: Mapping[str, Any]) -> None:
    for key in ("rowId", "taskId", "a", "layerIndex", "layerRole", "donorCondition"):
        if row.get(key) != planned.get(key):
            raise InterchangeMatrixError(f"row {planned['rowId']} identity field {key} differs from plan")
    if row.get("status") not in {"completed", "failed"}:
        raise InterchangeMatrixError("every matrix row must have a terminal status")
    failure_fields = (
        "rowId", "taskId", "a", "layerIndex", "layerRole", "donorCondition",
        "status", "failure", "forwardCalls", "forwardCallsByPhase",
    )
    completed_fields = (
        "rowId", "taskId", "a", "layerIndex", "layerRole", "donorCondition",
        "status", "failure", "position", "promptTokenCounts", "promptBindings",
        "tokenBindings", "controls", "logitMargins", "logitDigests", "activations",
        "forwardCalls", "forwardCallsByPhase", "interpretation",
    )
    _fields(row, failure_fields if row["status"] == "failed" else completed_fields, f"row {planned['rowId']}")
    calls = _integer(row.get("forwardCalls"), f"row.{planned['rowId']}.forwardCalls")
    phase_counts = _mapping(row.get("forwardCallsByPhase"), "row.forwardCallsByPhase")
    _fields(phase_counts, PHASES[1:], "row.forwardCallsByPhase")
    if sum(_integer(value, "row phase count") for value in phase_counts.values()) != calls:
        raise InterchangeMatrixError("row per-phase forward counts do not sum to forwardCalls")
    if row["status"] == "failed":
        failure = _mapping(row.get("failure"), "row.failure")
        _fields(failure, ("code", "phase", "errorType", "detailDigest"), "row.failure")
        if failure["code"] != "synthetic_interchange_cell_failed" or failure["phase"] not in PHASES:
            raise InterchangeMatrixError("failed row has an invalid failure code or phase")
        _string(failure["errorType"], "row.failure.errorType")
        _string(failure["detailDigest"], "row.failure.detailDigest")
        return
    if row.get("failure") is not None:
        raise InterchangeMatrixError("completed row must have null failure")
    _integer(row.get("position"), "row.position")
    counts = _mapping(row.get("promptTokenCounts"), "row.promptTokenCounts")
    _fields(counts, ("recipient", "donor"), "row.promptTokenCounts")
    recipient_count = _integer(counts["recipient"], "recipient prompt count", minimum=1)
    donor_count = _integer(counts["donor"], "donor prompt count", minimum=1)
    if recipient_count != donor_count:
        raise InterchangeMatrixError("completed row recipient/donor token counts must align")
    prompt_bindings = _mapping(row.get("promptBindings"), "row.promptBindings")
    _fields(prompt_bindings, ("recipient", "same_answer", "wrong_answer"), "row.promptBindings")
    expected_prompt_text = {
        "recipient": planned["recipientPrompt"],
        "same_answer": planned["sameAnswerDonorPrompt"],
        "wrong_answer": planned["wrongAnswerDonorPrompt"],
    }
    all_rendered: list[str] = []
    prompt_token_ids: dict[str, list[int]] = {}
    for role in ("recipient", "same_answer", "wrong_answer"):
        prompt_binding = _mapping(prompt_bindings[role], f"row.promptBindings.{role}")
        _fields(prompt_binding, ("promptText", "renderedText", "tokenIds", "promptDigest"), f"row.promptBindings.{role}")
        if prompt_binding["promptText"] != expected_prompt_text[role]:
            raise InterchangeMatrixError("prompt text differs from frozen task design")
        rendered_text = _string(prompt_binding["renderedText"], f"row.promptBindings.{role}.renderedText")
        if prompt_binding["promptText"] not in rendered_text:
            raise InterchangeMatrixError("rendered prompt does not contain frozen prompt text")
        token_ids = prompt_binding["tokenIds"]
        if not isinstance(token_ids, list) or not token_ids:
            raise InterchangeMatrixError("prompt token IDs must be a non-empty list")
        for token_id in token_ids:
            _integer(token_id, "prompt token ID")
        prompt_token_ids[role] = token_ids
        if len(token_ids) != recipient_count:
            raise InterchangeMatrixError("prompt token count differs from the bound token-ID sequence")
        if prompt_binding["promptDigest"] != digest({"rendered": rendered_text, "tokenIds": token_ids}):
            raise InterchangeMatrixError("prompt token digest is inconsistent")
        if not is_digest(prompt_binding["promptDigest"]):
            raise InterchangeMatrixError("promptDigest must use sha256 form")
        all_rendered.append(rendered_text)
    selected_donor_role = "same_answer" if planned["donorCondition"] == "same_answer" else "wrong_answer"
    if len(prompt_token_ids[selected_donor_role]) != donor_count:
        raise InterchangeMatrixError("selected donor token count differs from promptTokenCounts")
    if _integer(row.get("position"), "row.position") != recipient_count - 1:
        raise InterchangeMatrixError("patch position must be the final aligned prompt token")
    if len({len(items) for items in prompt_token_ids.values()}) != 1:
        raise InterchangeMatrixError("all rendered prompt token sequences must have equal length")
    bindings = _mapping(row.get("tokenBindings"), "row.tokenBindings")
    _fields(bindings, (
        "recipientAnswerText", "recipientFoilText", "sameAnswerDonorAnswerText", "wrongAnswerDonorAnswerText",
        "recipientAnswerTokenId", "recipientFoilTokenId", "sameAnswerDonorAnswerTokenId",
        "wrongAnswerDonorAnswerTokenId", "donorAnswerTokenId", "donorComparisonTokenId", "taskOracleDigest",
    ), "row.tokenBindings")
    expected_task = task_spec(int(planned["a"]))
    if bindings["recipientAnswerText"] != expected_task["recipient"]["answer"]:
        raise InterchangeMatrixError("recipient answer text differs from arithmetic oracle")
    if bindings["recipientFoilText"] != expected_task["foil"]:
        raise InterchangeMatrixError("recipient foil text differs from arithmetic oracle")
    if bindings["sameAnswerDonorAnswerText"] != expected_task["sameAnswerDonor"]["answer"]:
        raise InterchangeMatrixError("same-answer donor text differs from arithmetic oracle")
    if bindings["wrongAnswerDonorAnswerText"] != expected_task["wrongAnswerDonor"]["answer"]:
        raise InterchangeMatrixError("wrong-answer donor text differs from arithmetic oracle")
    if any(label in text for label in (bindings["recipientAnswerText"], bindings["recipientFoilText"]) for text in all_rendered):
        raise InterchangeMatrixError("recipient answer or foil leaked into a rendered prompt")
    if bindings["taskOracleDigest"] != digest(expected_task["oracle"]):
        raise InterchangeMatrixError("task oracle digest differs from frozen arithmetic oracle")
    if not is_digest(bindings["taskOracleDigest"]):
        raise InterchangeMatrixError("taskOracleDigest must use sha256 form")
    for key in ("recipientAnswerTokenId", "recipientFoilTokenId", "sameAnswerDonorAnswerTokenId", "wrongAnswerDonorAnswerTokenId", "donorAnswerTokenId", "donorComparisonTokenId"):
        _integer(bindings[key], f"row.tokenBindings.{key}")
    if bindings["recipientAnswerTokenId"] == bindings["recipientFoilTokenId"]:
        raise InterchangeMatrixError("target and foil token IDs must differ")
    if bindings["sameAnswerDonorAnswerTokenId"] != bindings["recipientAnswerTokenId"]:
        raise InterchangeMatrixError("same-answer donor token ID must equal recipient answer token ID")
    if bindings["wrongAnswerDonorAnswerTokenId"] != bindings["recipientFoilTokenId"]:
        raise InterchangeMatrixError("wrong-answer donor token ID must equal recipient foil token ID")
    if planned["donorCondition"] == "same_answer" and bindings["donorAnswerTokenId"] != bindings["recipientAnswerTokenId"]:
        raise InterchangeMatrixError("same-answer donor must bind recipient answer token")
    if planned["donorCondition"] == "wrong_answer" and bindings["donorAnswerTokenId"] != bindings["recipientFoilTokenId"]:
        raise InterchangeMatrixError("wrong-answer donor must bind recipient foil token")
    expected_donor_comparison = (
        bindings["recipientFoilTokenId"]
        if planned["donorCondition"] == "same_answer"
        else bindings["recipientAnswerTokenId"]
    )
    if bindings["donorComparisonTokenId"] != expected_donor_comparison:
        raise InterchangeMatrixError("donor comparison token differs from frozen donor condition")
    controls = _mapping(row.get("controls"), "row.controls")
    _fields(controls, ("captureOnlyMaxAbsError", "noOpMaxAbsError", "captureOnlyPassed", "noOpPassed"), "row.controls")
    for key in ("captureOnlyMaxAbsError", "noOpMaxAbsError"):
        number = controls[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or number < 0 or number > TOLERANCE:
            raise InterchangeMatrixError(f"completed control {key} is outside frozen tolerance")
    if controls["captureOnlyPassed"] is not True or controls["noOpPassed"] is not True:
        raise InterchangeMatrixError("completed row requires passing capture and no-op controls")
    expected_phase_counts = {"ordinaryForward": 2, "captureOnly": 2, "noOpReplacement": 2, "interchange": 1}
    if phase_counts != expected_phase_counts or calls != sum(expected_phase_counts.values()):
        raise InterchangeMatrixError("completed row must contain the frozen seven-forward phase design")
    margins = _mapping(row.get("logitMargins"), "row.logitMargins")
    _fields(margins, ("recipientTargetMinusFoil", "donorAnswerMinusComparison"), "row.logitMargins")
    recipient = _mapping(margins["recipientTargetMinusFoil"], "row.logitMargins.recipientTargetMinusFoil")
    _fields(recipient, ("answerTokenId", "foilTokenId", "baseline", "patched", "delta"), "recipient margin")
    if recipient["answerTokenId"] != bindings["recipientAnswerTokenId"] or recipient["foilTokenId"] != bindings["recipientFoilTokenId"]:
        raise InterchangeMatrixError("recipient margin token IDs differ from token bindings")
    values = [recipient[key] for key in ("baseline", "patched", "delta")]
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in values):
        raise InterchangeMatrixError("recipient margins must be finite numbers")
    if not math.isclose(float(recipient["delta"]), float(recipient["patched"]) - float(recipient["baseline"]), rel_tol=0, abs_tol=1e-10):
        raise InterchangeMatrixError("recipient margin delta is inconsistent")
    donor = _mapping(margins["donorAnswerMinusComparison"], "donor margin")
    _fields(donor, ("answerTokenId", "comparisonTokenId", "baseline"), "donor margin")
    if donor["answerTokenId"] != bindings["donorAnswerTokenId"] or donor["comparisonTokenId"] != bindings["donorComparisonTokenId"]:
        raise InterchangeMatrixError("donor margin token IDs differ from token bindings")
    if isinstance(donor["baseline"], bool) or not isinstance(donor["baseline"], (int, float)) or not math.isfinite(donor["baseline"]):
        raise InterchangeMatrixError("donor margin must be finite")
    logit_digests = _mapping(row.get("logitDigests"), "row.logitDigests")
    _fields(logit_digests, ("recipientOrdinary", "donorOrdinary", "recipientCaptureOnly", "donorCaptureOnly", "recipientNoOp", "donorNoOp", "recipientPatched"), "row.logitDigests")
    for value in logit_digests.values():
        if not is_digest(_string(value, "row.logitDigests digest")):
            raise InterchangeMatrixError("logit digest must use sha256 form")
    activations = _mapping(row.get("activations"), "row.activations")
    _fields(activations, ("recipient", "donor"), "row.activations")
    for name in ("recipient", "donor"):
        activation = _mapping(activations[name], f"row.activations.{name}")
        _fields(activation, ("shape", "dtype", "sha256"), f"row.activations.{name}")
        if not isinstance(activation["shape"], list) or not activation["shape"]:
            raise InterchangeMatrixError("activation shape must be a non-empty list")
        for dimension in activation["shape"]:
            _integer(dimension, "activation shape dimension", minimum=1)
        _string(activation["dtype"], "activation.dtype")
        if not is_digest(_string(activation["sha256"], "activation.sha256")):
            raise InterchangeMatrixError("activation digest must use sha256 form")
    if row.get("interpretation") != "single synthetic task-family engineering observation; no inference or mechanism claim":
        raise InterchangeMatrixError("completed row interpretation boundary is missing")


def _validate_receipt(receipt: Mapping[str, Any]) -> dict[str, Any]:
    fields = ("receiptDigest", "schema", "scope", "scientificUse", "modelDesign", "metadata", "design", "designDigest", "plannedRows", "rows", "summary")
    _fields(receipt, fields, "receipt")
    if receipt["schema"] != SCHEMA or receipt["scientificUse"] is not False:
        raise InterchangeMatrixError("receipt schema or scientific-use boundary is invalid")
    if receipt["scope"] != "synthetic-only one-family engineering screen; excluded from scientific and benchmark denominators":
        raise InterchangeMatrixError("receipt scope boundary is invalid")
    if receipt["modelDesign"] != {"id": MODEL_ID, "revision": MODEL_REVISION}:
        raise InterchangeMatrixError("receipt model design is not the pinned Qwen3 target")
    if not isinstance(receipt["metadata"], dict):
        raise InterchangeMatrixError("receipt metadata must be an object")
    design = _design_payload()
    if receipt["design"] != design or receipt["designDigest"] != digest(design):
        raise InterchangeMatrixError("receipt frozen design binding is invalid")
    planned = matrix_plan()
    if receipt["plannedRows"] != planned:
        raise InterchangeMatrixError("receipt planned row grid differs from frozen matrix")
    rows = receipt["rows"]
    if not isinstance(rows, list) or len(rows) != len(planned):
        raise InterchangeMatrixError("receipt must contain one row for all 24 planned cells")
    for plan_row, row in zip(planned, rows):
        _mapping(row, "receipt row")
        _validate_row(plan_row, row)
    payload = {key: value for key, value in receipt.items() if key != "receiptDigest"}
    if receipt["receiptDigest"] != digest(payload):
        raise InterchangeMatrixError("canonical receipt digest mismatch")
    summary = _mapping(receipt["summary"], "receipt.summary")
    _fields(summary, ("plannedRows", "completedRows", "failedRows", "actualForwardCalls"), "receipt.summary")
    expected_summary = {
        "plannedRows": len(rows),
        "completedRows": sum(row["status"] == "completed" for row in rows),
        "failedRows": sum(row["status"] == "failed" for row in rows),
        "actualForwardCalls": sum(row["forwardCalls"] for row in rows),
    }
    if summary != expected_summary:
        raise InterchangeMatrixError("receipt summary does not match terminal rows")
    return {"valid": True, "receiptDigest": receipt["receiptDigest"], **expected_summary}


def write_receipt(receipt: Mapping[str, Any], path: Path) -> tuple[str, str]:
    _validate_receipt(receipt)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(receipt, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    raw_digest = digest_bytes(serialized.encode("utf-8"))
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(serialized, encoding="utf-8")
    temporary.replace(path)
    path.with_suffix(path.suffix + ".sha256").write_text(raw_digest + "\n", encoding="ascii")
    return str(receipt["receiptDigest"]), raw_digest


def verify_receipt(path: Path) -> dict[str, Any]:
    path = Path(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        sidecar = path.with_suffix(path.suffix + ".sha256").read_text(encoding="ascii").strip()
    except (OSError, json.JSONDecodeError) as error:
        raise InterchangeMatrixError(f"cannot read receipt or raw digest sidecar: {error}") from error
    if not isinstance(value, dict):
        raise InterchangeMatrixError("receipt root must be an object")
    summary = _validate_receipt(value)
    actual = digest_bytes(path.read_bytes())
    if actual != sidecar:
        raise InterchangeMatrixError("raw-file SHA-256 sidecar mismatch")
    return {**summary, "rawFileSha256": actual}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verify", nargs="?", type=Path, help="verify an existing receipt without importing MLX")
    args = parser.parse_args()
    if args.verify is None:
        parser.error("this code-only slice exposes an injected-backend API; only receipt verification is available from the CLI")
    print(json.dumps(verify_receipt(args.verify), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover - script entry point
    raise SystemExit(main())

