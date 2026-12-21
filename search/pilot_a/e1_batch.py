"""Failure-inclusive E1 batch for the frozen Pilot-A development split.

The public target set intentionally contains digests and metadata only.  This
runner therefore executes only the deterministic protocol baselines on every
development target and records raw/readable/MLX rows as blocked when target
content or an adapter is unavailable.  A previously verified real MLX canary
is attached as source confirmation, never counted as one of the 16 target rows.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest
from search.engine.ledger import new_ledger

from .baselines import BaselineFacade
from .deterministic_baselines import (
    ExplicitReconstructionAdapter,
    GenericInstructionAdapter,
    RandomControlAdapter,
)
from .manifest import (
    BUDGET_SCHEMA,
    MANIFEST_SCHEMA,
    MethodSpec,
    PilotManifest,
    TargetSpec,
    manifest_from_canonical,
)
from .paired import MethodFacade, PairedArchive
from .target_set import PilotTargetSet, target_set_from_canonical


E1_BATCH_SCHEMA = "aleph-pilot-a-e1-batch/0.1.0"
E1_SEED = "pilot-a-e1-seed-v0"
PINNED_ADAPTER = "aleph-mlx-canary/pinned-evaluator"


class E1BatchError(ValueError):
    """Raised when the E1 declaration or source confirmation is invalid."""


@dataclass(frozen=True)
class E1BatchReceipt:
    manifest: PilotManifest
    target_set_digest: str
    archive: PairedArchive
    source_confirmation: Mapping[str, Any]
    output_path: str

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": E1_BATCH_SCHEMA,
                "manifest": self.manifest.to_canonical(),
                "targetSetDigest": self.target_set_digest,
                "archive": self.archive.to_canonical(),
                "sourceConfirmation": dict(self.source_confirmation),
                "outputPath": self.output_path,
            }
        )

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def _budget() -> dict[str, Any]:
    return {
        "schema": BUDGET_SCHEMA,
        "proposalCalls": 20,
        "evaluationCalls": 40,
        "decoderSamples": 80,
        "decoderInputTokens": 1000,
        "decoderOutputTokens": 1000,
        "wallClockSeconds": 300,
        "humanMinutes": 0,
    }


def _method(
    method_id: str,
    adapter_id: str,
    role: str,
    config: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "methodId": method_id,
        "adapterId": adapter_id,
        "codeRevision": "pilot-a-e1/0.1.0",
        "accessTier": "black_box",
        "baselineRole": role,
        "budget": _budget(),
        "configDigest": digest(dict(config)),
    }


def build_e1_manifest(
    target_set: PilotTargetSet,
    *,
    model_id: str,
    model_revision: str,
    tokenizer_digest: str,
    runtime_digest: str,
) -> PilotManifest:
    """Build the E1 declaration over all 40 frozen targets."""
    value = {
        "schema": MANIFEST_SCHEMA,
        "studyId": "pilot-a-e1",
        "version": "0.1.0",
        "createdAt": "2026-12-22T00:00:00Z",
        "model": {
            "id": model_id,
            "revision": model_revision,
            "tokenizerDigest": tokenizer_digest,
            "runtimeDigest": runtime_digest,
        },
        "targetSetId": target_set.target_set_id,
        "confirmationProtocol": "fresh-confirmation/0.1.0",
        "contaminationLedgerVersion": "contamination-ledger/0.1.0",
        "targets": [target.to_canonical() for target in target_set.targets],
        "methods": [
            _method("fixture-explicit", "pilot-a/fixture-explicit", "control", {"kind": "explicit_reconstruction"}),
            _method("fixture-generic", "pilot-a/fixture-generic", "black_box", {"kind": "generic_instruction"}),
            _method("fixture-random", "pilot-a/fixture-random", "control", {"kind": "random_control"}),
            _method("raw-coordinate", "aleph/miniprompt", "raw_coordinate", {"kind": "raw_coordinate", "status": "unavailable"}),
            _method("readable-search", "aleph/readable", "aleph", {"kind": "readable_search", "status": "unavailable"}),
            _method("aleph-mlx-canary", PINNED_ADAPTER, "aleph", {"kind": "pinned_mlx_canary", "status": "target_content_required"}),
        ],
    }
    return manifest_from_canonical(value)


def _source_confirmation(path: Path, *, model_id: str, model_revision: str) -> dict[str, Any]:
    if not path.is_file():
        return {
            "status": "blocked",
            "failureCode": "blocked_missing_source_receipt",
            "sourceReceiptDigest": None,
            "engineRunId": None,
        }
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise E1BatchError("source confirmation receipt must be a JSON object")
    model = payload.get("model")
    if not isinstance(model, Mapping) or model.get("id") != model_id or model.get("revision") != model_revision:
        raise E1BatchError("source confirmation model does not match E1 manifest")
    if payload.get("status") != "completed" or payload.get("confirmationOutcome") != "confirmed":
        return {
            "status": "blocked",
            "failureCode": "blocked_unconfirmed_source_receipt",
            "sourceReceiptDigest": digest(payload),
            "engineRunId": payload.get("engineRunId"),
        }
    return {
        "status": "confirmed",
        "sourceType": "reused_live_canary",
        "targetId": payload.get("targetId"),
        "engineRunId": payload.get("engineRunId"),
        "engineStreamDigest": payload.get("engineStreamDigest"),
        "sourceReceiptDigest": digest(payload),
        "model": dict(model),
        "countsTowardDevelopmentRows": False,
    }


def run_e1_batch(
    *,
    target_set_path: Path,
    output_path: Path,
    model_id: str,
    model_revision: str,
    tokenizer_digest: str,
    runtime_digest: str,
    source_receipt_path: Path,
) -> E1BatchReceipt:
    target_set = target_set_from_canonical(json.loads(Path(target_set_path).read_text(encoding="utf-8")))
    manifest = build_e1_manifest(
        target_set,
        model_id=model_id,
        model_revision=model_revision,
        tokenizer_digest=tokenizer_digest,
        runtime_digest=runtime_digest,
    )
    archive = PairedArchive.for_manifest(manifest)
    development = [target for target in manifest.targets if target.split == "development"]
    fixture_specs = (
        ("fixture-explicit", ExplicitReconstructionAdapter()),
        ("fixture-generic", GenericInstructionAdapter()),
        ("fixture-random", RandomControlAdapter()),
    )
    for method_id, adapter in fixture_specs:
        facade = BaselineFacade(manifest, method_id, adapter.baseline_kind)
        for target in development:
            ledger = new_ledger(
                nesting_rule="t_dec_nested_in_w_search",
                scheduler_model="pilot-a-e1-fixture-v0",
                model_manifest={"manifestDigest": manifest.digest, "targetId": target.target_id, "methodId": method_id},
            )
            result = adapter.run(facade, target.target_id, E1_SEED, ledger=ledger)
            archive = archive.append(
                MethodFacade(manifest, method_id).record(
                    target.target_id,
                    E1_SEED,
                    "completed",
                    request_payload=result.request.to_canonical(include_id=False),
                    receipt_payload=result.receipt.to_canonical(),
                )
            )
    blocked_methods = (
        ("raw-coordinate", "blocked_unavailable_adapter"),
        ("readable-search", "blocked_unavailable_adapter"),
        ("aleph-mlx-canary", "blocked_missing_target_content"),
    )
    for method_id, failure_code in blocked_methods:
        facade = MethodFacade(manifest, method_id)
        for target in development:
            archive = archive.append(
                facade.record(
                    target.target_id,
                    E1_SEED,
                    "blocked",
                    request_payload={
                        "targetDigest": target.target_digest,
                        "targetId": target.target_id,
                        "methodId": method_id,
                        "reason": failure_code,
                        "targetTextPresent": False,
                    },
                    failure_code=failure_code,
                    failure_detail_payload={"targetSetId": target_set.target_set_id, "split": target.split},
                )
            )
    source = _source_confirmation(Path(source_receipt_path), model_id=model_id, model_revision=model_revision)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    receipt = E1BatchReceipt(manifest, target_set.digest, archive, source, str(output_path))
    output_path.write_text(json.dumps(receipt.to_canonical(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


__all__ = [
    "E1_BATCH_SCHEMA",
    "E1BatchError",
    "E1BatchReceipt",
    "build_e1_manifest",
    "run_e1_batch",
]
