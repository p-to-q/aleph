"""Single-site synthetic activation-interchange feasibility probe for pinned Qwen3.

This is an engineering probe, not a benchmark or a scientific mechanism test.
It uses one predeclared layer and a two-row synthetic arithmetic pair. The live
adapter mirrors the pinned mlx-lm Qwen3 forward path and fails closed unless
capture-only and same-prompt no-op passes reproduce ordinary logits.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.metadata
import json
import math
import platform
from pathlib import Path
from typing import Any, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, digest_bytes

SCHEMA = "aleph-local-mlx-intervention-feasibility/0.1.0"
PINNED_MODEL = "mlx-community/Qwen3-1.7B-4bit"
PINNED_REVISION = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
PINNED_MLX = "0.31.2"
PINNED_MLX_LM = "0.31.3"
PRIMARY_LAYER_INDEX = 3
DEFAULT_TOLERANCE = 1e-5
TASK_ORACLE_ID = "aleph-synthetic-addition-oracle"
TASK_ORACLE_REVISION = "0.1.0"
TASK_ORACLE_PREDICATE = "answer-string equals integer operand plus integer addend"


class InterventionProbeError(ValueError):
    """Raised when a stimulus, intervention, or receipt violates its contract."""


def synthetic_pair() -> dict[str, Any]:
    """Return the fixed, answer-free toy contrast used for path validation."""
    return {
        "pairId": "addition-2-vs-4-v1",
        "operation": "addition",
        "addend": 1,
        "source": {"operand": 2, "prompt": "Add 1 to 2. Reply with the integer only.", "answer": "3"},
        "destination": {"operand": 4, "prompt": "Add 1 to 4. Reply with the integer only.", "answer": "5"},
        "scope": "synthetic engineering feasibility only",
    }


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
            [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True
        )
    ids = tokenizer.encode(rendered)
    if hasattr(ids, "tolist"):
        ids = ids.tolist()
    if not isinstance(ids, (list, tuple)) or not ids:
        raise InterventionProbeError("rendered prompt must have at least one token")
    return str(rendered), [int(item) for item in ids]


def validate_pair(tokenizer: Any, pair: Mapping[str, Any]) -> dict[str, Any]:
    """Freeze rendered inputs and prove the two answer labels are one token."""
    if pair.get("operation") != "addition":
        raise InterventionProbeError("only the frozen synthetic addition task is supported")
    addend = pair.get("addend")
    if isinstance(addend, bool) or not isinstance(addend, int):
        raise InterventionProbeError("addition pair must declare an integer addend")
    source, destination = pair.get("source"), pair.get("destination")
    if not isinstance(source, Mapping) or not isinstance(destination, Mapping):
        raise InterventionProbeError("pair must contain source and destination mappings")
    rows = []
    for side, item in (("source", source), ("destination", destination)):
        prompt, answer = item.get("prompt"), item.get("answer")
        if not isinstance(prompt, str) or not isinstance(answer, str) or not answer:
            raise InterventionProbeError(f"{side} prompt and answer must be non-empty strings")
        operand = item.get("operand")
        if isinstance(operand, bool) or not isinstance(operand, int) or answer != str(operand + addend):
            raise InterventionProbeError(f"{side} answer does not match the independent addition oracle")
        expected_prompt = f"Add {addend} to {operand}. Reply with the integer only."
        if prompt != expected_prompt:
            raise InterventionProbeError(f"{side} prompt does not match the frozen task renderer")
        rendered, ids = _token_ids(tokenizer, prompt)
        if answer in rendered or answer in prompt:
            raise InterventionProbeError(f"{side} answer text appears in its prompt")
        answer_ids = tokenizer.encode(answer)
        if hasattr(answer_ids, "tolist"):
            answer_ids = answer_ids.tolist()
        answer_ids = [int(item) for item in answer_ids]
        if len(answer_ids) != 1:
            raise InterventionProbeError(f"{side} answer must tokenize to exactly one token")
        completion_ids = tokenizer.encode(rendered + answer)
        if hasattr(completion_ids, "tolist"):
            completion_ids = completion_ids.tolist()
        completion_ids = [int(item) for item in completion_ids]
        if completion_ids[:-1] != ids or completion_ids[-1] != answer_ids[0]:
            raise InterventionProbeError(
                f"{side} answer token must append unchanged to the rendered prompt"
            )
        rows.append({
            "side": side,
            "prompt": prompt,
            "renderedPrompt": rendered,
            "promptTokenIds": ids,
            "promptDigest": digest({"renderedPrompt": rendered, "tokenIds": ids}),
            "answer": answer,
            "answerTokenId": answer_ids[0],
            "answerContinuationTokenIds": completion_ids[len(ids):],
        })
    for answer_row in rows:
        for prompt_row in rows:
            if answer_row["answer"] in prompt_row["renderedPrompt"]:
                raise InterventionProbeError("a paired answer string appears in one of the rendered prompts")
    if len(rows[0]["promptTokenIds"]) != len(rows[1]["promptTokenIds"]):
        raise InterventionProbeError("paired prompts must have equal token counts for position alignment")
    changed_positions = [
        index
        for index, (source_id, destination_id) in enumerate(
            zip(rows[0]["promptTokenIds"], rows[1]["promptTokenIds"])
        )
        if source_id != destination_id
    ]
    if len(changed_positions) != 1:
        raise InterventionProbeError("paired prompts must differ at exactly one aligned operand token")
    oracle_payload = {
        "id": TASK_ORACLE_ID,
        "revision": TASK_ORACLE_REVISION,
        "predicate": TASK_ORACLE_PREDICATE,
    }
    return {
        "pairId": str(pair.get("pairId", "pair-unknown")),
        "operation": "addition",
        "source": rows[0],
        "destination": rows[1],
        "interventionPosition": len(rows[0]["promptTokenIds"]) - 1,
        "changedPromptPositions": changed_positions,
        "alignment": "identity token positions; equal rendered token counts",
        "oracleReceipt": {**oracle_payload, "digest": digest(oracle_payload), "checks": len(rows)},
    }


def _finite_vector(value: Any) -> list[float]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (tuple, list)) and len(value) == 1 and isinstance(value[0], (list, tuple)):
        value = value[0]
    result = [float(item) for item in value]
    if not result or any(not math.isfinite(item) for item in result):
        raise InterventionProbeError("model output logits must be a non-empty finite vector")
    return result


def _list_shape(value: Any) -> list[int]:
    shape: list[int] = []
    while isinstance(value, (list, tuple)):
        shape.append(len(value))
        if not value:
            break
        value = value[0]
    return shape


def _activation_record(activation: Any) -> dict[str, Any]:
    shape = [int(dimension) for dimension in activation.shape] if hasattr(activation, "shape") else None
    dtype = str(activation.dtype) if hasattr(activation, "dtype") else None
    if hasattr(activation, "tolist"):
        activation = activation.tolist()
    if shape is None:
        shape = _list_shape(activation)
    if dtype is None:
        dtype = "python-numeric"
    return {"shape": shape, "dtype": dtype, "sha256": digest({"activation": activation})}


def _margin(logits: Sequence[float], answer_id: int, foil_id: int) -> float:
    if answer_id < 0 or foil_id < 0 or max(answer_id, foil_id) >= len(logits):
        raise InterventionProbeError("answer token ID is outside the model vocabulary")
    return float(logits[answer_id] - logits[foil_id])


def _max_abs_difference(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise InterventionProbeError("forward logits shape differs from the ordinary baseline")
    return max((abs(x - y) for x, y in zip(left, right)), default=math.inf)


def run_pair(
    backend: Any,
    pair: Mapping[str, Any],
    *,
    layer_index: int = PRIMARY_LAYER_INDEX,
    tolerance: float = DEFAULT_TOLERANCE,
) -> dict[str, Any]:
    """Run ordinary, capture-only, no-op, and two directional swap passes.

    ``backend.forward(ids, layer_index=None, position=None, donor=None)`` must
    return ``{"logits": vector, "activation": opaque-or-None}``. A donor is
    the exact activation object captured from another forward. Implementations
    must report their own actual forward count through ``forward_count``.
    """
    if isinstance(layer_index, bool) or not isinstance(layer_index, int) or layer_index < 0:
        raise InterventionProbeError("layer_index must be a non-negative integer")
    if not isinstance(tolerance, (int, float)) or not math.isfinite(float(tolerance)) or tolerance < 0:
        raise InterventionProbeError("tolerance must be a finite non-negative number")
    source, destination = pair["source"], pair["destination"]
    source_ids, destination_ids = source["promptTokenIds"], destination["promptTokenIds"]
    position = int(pair["interventionPosition"])
    answer_a, answer_b = int(source["answerTokenId"]), int(destination["answerTokenId"])
    if answer_a == answer_b:
        raise InterventionProbeError("paired answer token IDs must differ")
    count_before = int(backend.forward_count)
    phase_counts: dict[str, int] = {}

    def call_phase(name: str, callback: Any) -> Any:
        before = int(backend.forward_count)
        try:
            return callback()
        finally:
            phase_counts[name] = int(backend.forward_count) - before

    try:
        ordinary_a, ordinary_b = call_phase("ordinaryForward", lambda: (
            _finite_vector(backend.forward(source_ids)["logits"]),
            _finite_vector(backend.forward(destination_ids)["logits"]),
        ))
        capture_a, capture_b = call_phase("captureOnly", lambda: (
            backend.forward(source_ids, layer_index=layer_index, position=position),
            backend.forward(destination_ids, layer_index=layer_index, position=position),
        ))
        logits_capture_a = _finite_vector(capture_a["logits"])
        logits_capture_b = _finite_vector(capture_b["logits"])
        if capture_a.get("activation") is None or capture_b.get("activation") is None:
            raise InterventionProbeError("capture-only forward returned no activation")
        capture_error_a = _max_abs_difference(ordinary_a, logits_capture_a)
        capture_error_b = _max_abs_difference(ordinary_b, logits_capture_b)
        if max(capture_error_a, capture_error_b) > tolerance:
            raise InterventionProbeError("capture-only logits exceeded the frozen tolerance")
        noop_a, noop_b = call_phase("noOpReplacement", lambda: (
            _finite_vector(backend.forward(source_ids, layer_index=layer_index, position=position, donor=capture_a["activation"])["logits"]),
            _finite_vector(backend.forward(destination_ids, layer_index=layer_index, position=position, donor=capture_b["activation"])["logits"]),
        ))
        noop_error_a = _max_abs_difference(ordinary_a, noop_a)
        noop_error_b = _max_abs_difference(ordinary_b, noop_b)
        if max(noop_error_a, noop_error_b) > tolerance:
            raise InterventionProbeError("same-sample no-op replacement exceeded the frozen tolerance")
        patched_b, patched_a = call_phase("bidirectionalInterchange", lambda: (
            _finite_vector(backend.forward(destination_ids, layer_index=layer_index, position=position, donor=capture_a["activation"])["logits"]),
            _finite_vector(backend.forward(source_ids, layer_index=layer_index, position=position, donor=capture_b["activation"])["logits"]),
        ))
        _max_abs_difference(ordinary_a, patched_a)
        _max_abs_difference(ordinary_b, patched_b)
        source_margin_before = _margin(ordinary_b, answer_a, answer_b)
        source_margin_after = _margin(patched_b, answer_a, answer_b)
        reverse_margin_before = _margin(ordinary_a, answer_b, answer_a)
        reverse_margin_after = _margin(patched_a, answer_b, answer_a)
        count_after = int(backend.forward_count)
        return {
            "pairId": str(pair["pairId"]),
            "status": "completed",
            "failure": None,
            "layerIndex": layer_index,
            "position": position,
            "tolerance": float(tolerance),
            "promptTokens": {"source": len(source_ids), "destination": len(destination_ids)},
            "answerTokenIds": {"source": answer_a, "destination": answer_b},
            "checks": {
                "captureOnlyMaxAbsError": round(max(capture_error_a, capture_error_b), 9),
                "noOpMaxAbsError": round(max(noop_error_a, noop_error_b), 9),
                "captureOnlyPassed": True,
                "noOpPassed": True,
            },
            "interchange": {
                "sourceToDestination": {
                    "baselineMargin": source_margin_before,
                    "patchedMargin": source_margin_after,
                    "delta": source_margin_after - source_margin_before,
                    "donorActivation": _activation_record(capture_a["activation"]),
                },
                "destinationToSource": {
                    "baselineMargin": reverse_margin_before,
                    "patchedMargin": reverse_margin_after,
                    "delta": reverse_margin_after - reverse_margin_before,
                    "donorActivation": _activation_record(capture_b["activation"]),
                },
                "interpretation": "descriptive engineering observation; no causal or scientific claim",
            },
            "forwardCalls": count_after - count_before,
            "forwardCallsByPhase": phase_counts,
        }
    except Exception as error:
        count_after = int(backend.forward_count)
        return {
            "pairId": str(pair.get("pairId", "pair-unknown")),
            "status": "failed",
            "failure": {
                "code": "intervention_feasibility_error",
                "errorType": type(error).__name__,
                "detailDigest": digest({"message": str(error)}),
            },
            "layerIndex": layer_index,
            "position": position,
            "tolerance": float(tolerance),
            "forwardCalls": count_after - count_before,
            "forwardCallsByPhase": phase_counts,
        }


def make_receipt(*, metadata: Mapping[str, Any], planned_pairs: Sequence[Mapping[str, Any]], rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Build an integrity-bound, failure-inclusive artifact."""
    if len(rows) != len(planned_pairs):
        raise InterventionProbeError("receipt must retain one terminal row per planned pair")
    pair_ids = [pair.get("pairId") for pair in planned_pairs]
    if len(pair_ids) != len(set(pair_ids)):
        raise InterventionProbeError("planned pair IDs must be unique")
    if any(row.get("pairId") != pair.get("pairId") for row, pair in zip(rows, planned_pairs)):
        raise InterventionProbeError("receipt row order and planned pair IDs must match")
    if any(row.get("status") not in {"completed", "failed"} for row in rows):
        raise InterventionProbeError("receipt rows must be terminal")
    payload = canonicalize({
        "schema": SCHEMA,
        "scope": "synthetic engineering feasibility only; excluded from all benchmark and scientific denominators",
        "metadata": dict(metadata),
        "design": {
            "task": "one-digit addition with same-length operand contrast",
            "plannedPairs": len(planned_pairs),
            "failureInclusive": True,
            "generationCalls": 0,
            "taskOracleChecks": sum(int(pair.get("oracleReceipt", {}).get("checks", 0)) for pair in planned_pairs),
            "generatedOutputEvaluatorCalls": 0,
            "primaryLayerIndex": PRIMARY_LAYER_INDEX,
            "position": "final prompt token",
            "controls": ["ordinary forward", "capture-only equivalence", "same-prompt no-op replacement", "bidirectional donor interchange"],
            "claimBoundary": "engineering feasibility only; no mechanism discovery, benchmark, or scientific result",
        },
        "plannedPairs": list(planned_pairs),
        "rows": list(rows),
        "summary": {
            "completedRows": sum(row.get("status") == "completed" for row in rows),
            "failedRows": sum(row.get("status") == "failed" for row in rows),
            "actualForwardCalls": sum(int(row.get("forwardCalls", 0)) for row in rows),
        },
    })
    return {"receiptDigest": digest(payload), **payload}


def write_receipt(receipt: Mapping[str, Any], path: Path) -> tuple[str, str]:
    """Write JSON plus raw-file SHA-256 sidecar and return both digests."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(receipt, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    raw_digest = digest_bytes(serialized.encode("utf-8"))
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(serialized, encoding="utf-8")
    temp_path.replace(path)
    sidecar = path.with_suffix(path.suffix + ".sha256")
    sidecar.write_text(raw_digest + "\n", encoding="ascii")
    return str(receipt["receiptDigest"]), raw_digest


def verify_receipt(path: Path) -> dict[str, Any]:
    """Verify canonical and raw-file digests without importing MLX."""
    path = Path(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        sidecar = path.with_suffix(path.suffix + ".sha256").read_text(encoding="ascii").strip()
    except (OSError, json.JSONDecodeError) as error:
        raise InterventionProbeError(f"cannot read receipt or raw digest sidecar: {error}") from error
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise InterventionProbeError("receipt schema is invalid")
    declared = value.get("receiptDigest")
    payload = {key: item for key, item in value.items() if key != "receiptDigest"}
    if declared != digest(payload):
        raise InterventionProbeError("canonical receipt digest mismatch")
    actual_raw = digest_bytes(path.read_bytes())
    if actual_raw != sidecar:
        raise InterventionProbeError("raw-file SHA-256 sidecar mismatch")
    planned, rows = value.get("plannedPairs"), value.get("rows")
    if not isinstance(planned, list) or not isinstance(rows, list) or len(planned) != len(rows):
        raise InterventionProbeError("receipt is not failure-inclusive for its planned pairs")
    if any(not isinstance(item, dict) for item in planned) or any(not isinstance(row, dict) for row in rows):
        raise InterventionProbeError("planned pairs and terminal rows must be objects")
    planned_ids = [pair.get("pairId") for pair in planned]
    row_ids = [row.get("pairId") for row in rows]
    if len(planned_ids) != len(set(planned_ids)) or row_ids != planned_ids:
        raise InterventionProbeError("receipt pair IDs do not bind rows to the planned grid")
    if any(row.get("status") not in {"completed", "failed"} for row in rows):
        raise InterventionProbeError("receipt has a non-terminal row")
    summary = value.get("summary")
    if not isinstance(summary, dict):
        raise InterventionProbeError("receipt summary must be an object")
    if summary.get("completedRows") != sum(row.get("status") == "completed" for row in rows):
        raise InterventionProbeError("receipt completed-row total is inconsistent")
    if summary.get("failedRows") != sum(row.get("status") == "failed" for row in rows):
        raise InterventionProbeError("receipt failed-row total is inconsistent")
    if summary.get("actualForwardCalls") != sum(int(row.get("forwardCalls", 0)) for row in rows):
        raise InterventionProbeError("receipt forward-call total is inconsistent")
    for row in rows:
        phases = row.get("forwardCallsByPhase")
        if not isinstance(phases, dict):
            raise InterventionProbeError("row forwardCallsByPhase must be an object")
        for count in phases.values():
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise InterventionProbeError("per-phase forward counts must be non-negative integers")
        forward_calls = row.get("forwardCalls")
        if isinstance(forward_calls, bool) or not isinstance(forward_calls, int) or forward_calls < 0:
            raise InterventionProbeError("row forwardCalls must be a non-negative integer")
        if sum(phases.values()) != forward_calls:
            raise InterventionProbeError("receipt per-phase forward-call total is inconsistent")
    return {"valid": True, "receiptDigest": declared, "rawFileSha256": actual_raw, "plannedPairs": len(planned), "completedRows": summary["completedRows"], "failedRows": summary["failedRows"]}


class Qwen3InterventionBackend:
    """Pinned Qwen3 adapter with temporary full-sequence activation capture."""

    def __init__(self, model: Any, mx_module: Any, qwen3_module: Any):
        self.model = model
        self.mx = mx_module
        self.qwen3 = qwen3_module
        self.forward_count = 0
        if not hasattr(model, "model") or not hasattr(model.model, "layers"):
            raise InterventionProbeError("model does not expose the pinned Qwen3 layer structure")
        self.layers = model.model.layers

    def forward(self, token_ids: Sequence[int], *, layer_index: int | None = None, position: int | None = None, donor: Any = None) -> dict[str, Any]:
        self.forward_count += 1
        inputs = self.mx.array([list(token_ids)])
        if layer_index is None:
            if position is not None or donor is not None:
                raise InterventionProbeError("ordinary forward cannot accept an intervention position or donor")
            logits = self.model(inputs)
            self.mx.eval(logits)
            return {"logits": logits[:, -1, :], "activation": None}
        if layer_index >= len(self.layers) or position is None or position < 0 or position >= len(token_ids):
            raise InterventionProbeError("layer or intervention position is outside the model input")
        hidden = self.model.model.embed_tokens(inputs)
        cache = [None] * len(self.layers)
        mask = self.qwen3.create_attention_mask(hidden, cache[0])
        captured = None
        for index, (layer, layer_cache) in enumerate(zip(self.layers, cache)):
            hidden = layer(hidden, mask, layer_cache)
            if index == layer_index:
                if donor is None:
                    captured = hidden[:, position : position + 1, :]
                    self.mx.eval(captured)
                else:
                    if tuple(donor.shape) != tuple(hidden[:, position : position + 1, :].shape):
                        raise InterventionProbeError("donor activation shape does not match destination position")
                    hidden = self.mx.concatenate(
                        (hidden[:, :position, :], donor, hidden[:, position + 1 :, :]), axis=1
                    )
        hidden = self.model.model.norm(hidden)
        if self.model.args.tie_word_embeddings:
            logits = self.model.model.embed_tokens.as_linear(hidden)
        else:
            logits = self.model.lm_head(hidden)
        self.mx.eval(logits)
        return {"logits": logits[:, -1, :], "activation": captured}


def _live_metadata(snapshot: Path) -> dict[str, Any]:
    mlx_version = importlib.metadata.version("mlx")
    mlx_lm_version = importlib.metadata.version("mlx-lm")
    if mlx_version != PINNED_MLX or mlx_lm_version != PINNED_MLX_LM:
        raise InterventionProbeError(f"unexpected runtime versions mlx={mlx_version}, mlx-lm={mlx_lm_version}")
    from search.engine.adapters.mlx import snapshot_files

    files = snapshot_files(snapshot)
    tokenizer_path = snapshot / "tokenizer.json"
    if not tokenizer_path.is_file():
        raise InterventionProbeError("pinned snapshot has no tokenizer.json")
    return {
        "model": {"id": PINNED_MODEL, "revision": PINNED_REVISION, "snapshotPath": str(snapshot), "snapshotFilesDigest": digest(list(files))},
        "runtime": {"mlx": mlx_version, "mlxLm": mlx_lm_version, "python": platform.python_version(), "platform": platform.platform(), "architecture": platform.machine()},
        "tokenizerDigest": digest_bytes(tokenizer_path.read_bytes()),
        "probeSourceDigest": digest_bytes(Path(__file__).read_bytes()),
        "execution": {"startedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "temperature": 0.0, "generationUsed": False},
    }


def run_live(output: Path, *, snapshot: Path) -> dict[str, Any]:
    """Run the fixed single-pair feasibility check on the pinned local model."""
    import mlx.core as mx
    import mlx_lm
    import mlx_lm.models.qwen3 as qwen3

    from search.engine.adapters import mlx as mlx_adapter

    resolved = mlx_adapter.resolve_pinned_snapshot(snapshot.parent.parent.parent)
    if resolved != snapshot or snapshot.name != PINNED_REVISION:
        raise InterventionProbeError("snapshot path does not resolve to the exact pinned revision")
    model, tokenizer = mlx_lm.load(str(snapshot))
    metadata = _live_metadata(snapshot)
    metadata["model"]["layerCount"] = len(model.model.layers)
    metadata["design"] = {"layerIndex": PRIMARY_LAYER_INDEX, "tolerance": DEFAULT_TOLERANCE}
    if PRIMARY_LAYER_INDEX >= len(model.model.layers):
        raise InterventionProbeError("pinned layer index is outside the loaded model")
    pair = validate_pair(tokenizer, synthetic_pair())
    backend = Qwen3InterventionBackend(model, mx, qwen3)
    row = run_pair(backend, pair, layer_index=PRIMARY_LAYER_INDEX, tolerance=DEFAULT_TOLERANCE)
    receipt = make_receipt(metadata=metadata, planned_pairs=[pair], rows=[row])
    canonical_digest, raw_digest = write_receipt(receipt, output)
    return {"path": str(output), "receiptDigest": canonical_digest, "rawFileSha256": raw_digest, "summary": receipt["summary"], "rowStatus": row["status"], "failure": row.get("failure")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--snapshot", type=Path, required=True)
    run_parser.add_argument("--output", type=Path, required=True)
    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.command == "verify":
        print(json.dumps(verify_receipt(args.receipt), sort_keys=True))
    else:
        print(json.dumps(run_live(args.output, snapshot=args.snapshot), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised as a script
    raise SystemExit(main())
