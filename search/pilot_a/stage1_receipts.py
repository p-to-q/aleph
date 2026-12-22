"""Append-only sidecars and replay checks for one Stage-1 target run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .live_mlx import ParameterizedLiveBindingReceipt
from .target_runner import TargetRunnerResult


SIDECAR_SCHEMA = "aleph-pilot-a-stage1-receipt-sidecar/0.1.0"
DEFAULT_SEED = "pilot-a-stage1-development-v1"


class Stage1ReceiptError(ValueError):
    """Raised when a Stage-1 sidecar is missing or inconsistent."""


def _write_append_only(path: Path, payload: Mapping[str, Any]) -> None:
    canonical = canonicalize(dict(payload))
    serialized = json.dumps(canonical, indent=2, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != serialized:
            raise Stage1ReceiptError(f"append-only sidecar already exists with different content: {path}")
        return
    path.write_text(serialized, encoding="utf-8")


def write_stage1_sidecars(
    output_dir: Path,
    *,
    binding: ParameterizedLiveBindingReceipt,
    result: TargetRunnerResult,
    seed: str = DEFAULT_SEED,
) -> dict[str, Path]:
    """Persist source/output/evaluator payloads without overwriting evidence."""
    if binding.status != "completed" or result.status != "completed":
        raise Stage1ReceiptError("sidecars require a completed binding and target result")
    if binding.scientific_use or binding.to_canonical()["countsTowardScientificDenominator"]:
        raise Stage1ReceiptError("Stage-1 sidecars must remain outside the scientific denominator")
    if not isinstance(seed, str) or not seed:
        raise Stage1ReceiptError("seed must be a non-empty string")
    if result.source_receipt is None or result.output_payload is None or result.evaluator_receipt is None:
        raise Stage1ReceiptError("target result does not retain receipt payloads")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    common = {
        "schema": SIDECAR_SCHEMA,
        "bindingReceiptDigest": binding.digest,
        "targetId": binding.target_id,
        "targetDigest": binding.target_digest,
        "targetMaterialDigest": binding.target_material_digest,
        "targetSetDigest": binding.target_set_digest,
        "phase": binding.target_split,
        "seed": seed,
        "status": binding.status,
        "scientificUse": False,
        "countsTowardScientificDenominator": False,
        "sourceMaterialDigest": binding.target_material_digest,
        "sourceOutputDigest": binding.output_digest,
        "evaluatorProtocolDigest": binding.evaluator_protocol_digest,
    }
    payloads = {
        "source": result.source_receipt,
        "output": result.output_payload,
        "evaluator": result.evaluator_receipt,
    }
    paths: dict[str, Path] = {}
    for kind, payload in payloads.items():
        field = {"source": "sourceReceiptDigest", "output": "outputDigest", "evaluator": "evaluatorReceiptDigest"}[kind]
        payload_digest = digest(dict(payload))
        if payload_digest != getattr(binding, {"source": "source_receipt_digest", "output": "output_digest", "evaluator": "evaluator_receipt_digest"}[kind]):
            raise Stage1ReceiptError(f"{kind} payload digest does not match binding receipt")
        envelope = dict(common)
        envelope.update({"kind": kind, field: payload_digest, "payload": canonicalize(dict(payload))})
        path = output_dir / f"stage1-{kind}-receipt.json"
        _write_append_only(path, envelope)
        paths[kind] = path
    return paths


def replay_stage1_sidecars(output_dir: Path) -> dict[str, Any]:
    """Verify binding and all three sidecars from disk."""
    output_dir = Path(output_dir)
    binding_path = output_dir / "pilot-a-parameterized-binding.json"
    if not binding_path.is_file():
        raise Stage1ReceiptError("missing parameterized binding receipt")
    binding_payload = json.loads(binding_path.read_text(encoding="utf-8"))
    required = ("targetId", "targetDigest", "targetMaterialDigest", "targetSetDigest", "evaluatorProtocolDigest", "outputDigest", "sourceReceiptDigest", "evaluatorReceiptDigest", "status", "scientificUse", "countsTowardScientificDenominator")
    if any(field not in binding_payload for field in required):
        raise Stage1ReceiptError("binding receipt is missing required sidecar identity fields")
    if binding_payload["status"] != "completed" or binding_payload["scientificUse"] or binding_payload["countsTowardScientificDenominator"]:
        raise Stage1ReceiptError("binding receipt is not a completed non-scientific Stage-1 run")
    binding = ParameterizedLiveBindingReceipt(
        manifest_digest=binding_payload["manifestDigest"], bundle_digest=binding_payload["bundleDigest"], target_set_id=binding_payload["targetSetId"], target_set_digest=binding_payload["targetSetDigest"], target_id=binding_payload["targetId"], target_split=binding_payload["targetSplit"], target_digest=binding_payload["targetDigest"], target_material_digest=binding_payload["targetMaterialDigest"], method_id=binding_payload["methodId"], adapter_id=binding_payload["adapterId"], model_id=binding_payload["model"]["id"], model_revision=binding_payload["model"]["revision"], tokenizer_digest=binding_payload["tokenizerDigest"], runtime_digest=binding_payload["runtimeDigest"], evaluator_protocol_digest=binding_payload["evaluatorProtocolDigest"], prompt_digest=binding_payload["promptDigest"], source_receipt_digest=binding_payload["sourceReceiptDigest"], output_digest=binding_payload["outputDigest"], evaluator_receipt_digest=binding_payload["evaluatorReceiptDigest"], ledger_digest_before=binding_payload["ledgerDigestBefore"], ledger_digest_after=binding_payload["ledgerDigestAfter"], status=binding_payload["status"], scientific_use=binding_payload["scientificUse"], failure_code=binding_payload["failureCode"], failure_detail_digest=binding_payload["failureDetailDigest"], created_at=binding_payload["createdAt"],
    )
    results = {}
    for kind in ("source", "output", "evaluator"):
        path = output_dir / f"stage1-{kind}-receipt.json"
        if not path.is_file():
            raise Stage1ReceiptError(f"missing {kind} sidecar")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("schema") != SIDECAR_SCHEMA or payload.get("bindingReceiptDigest") != binding.digest:
            raise Stage1ReceiptError(f"{kind} sidecar binding mismatch")
        if payload.get("targetId") != binding.target_id or payload.get("phase") != binding.target_split:
            raise Stage1ReceiptError(f"{kind} sidecar target/phase mismatch")
        if payload.get("scientificUse") is not False or payload.get("countsTowardScientificDenominator") is not False:
            raise Stage1ReceiptError(f"{kind} sidecar scientific flags are unsafe")
        inner = payload.get("payload")
        if not isinstance(inner, Mapping) or digest(dict(inner)) != payload.get({"source": "sourceReceiptDigest", "output": "outputDigest", "evaluator": "evaluatorReceiptDigest"}[kind]):
            raise Stage1ReceiptError(f"{kind} sidecar payload digest mismatch")
        results[kind] = payload
    return {"bindingDigest": binding.digest, "targetId": binding.target_id, "sidecars": results}


__all__ = ["DEFAULT_SEED", "SIDECAR_SCHEMA", "Stage1ReceiptError", "replay_stage1_sidecars", "write_stage1_sidecars"]
