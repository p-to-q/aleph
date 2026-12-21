"""Minimal real-model binding for Pilot A development targets.

This module deliberately wraps the existing pinned MLX canary instead of
changing its search policy.  It binds one development target to a strict
Pilot-A manifest, copies the model/runtime identity and measured resource use
into a Pilot-A receipt, and keeps the engine bundle as the raw evidence.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from search.engine.canonical import canonicalize, digest, digest_bytes
from search.engine.canary import run_canary
from search.engine.fixtures import canary as canary_fixture
from search.engine.ledger import Reservation, new_ledger

from .baselines import BudgetUsage
from .manifest import PilotManifest


LIVE_BINDING_SCHEMA = "aleph-pilot-a-live-mlx-binding/0.2.0"
EXPECTED_ADAPTER_ID = "aleph-mlx-canary/pinned-evaluator"


class LiveBindingError(ValueError):
    """Raised when a real-model run cannot be bound to Pilot A."""


@dataclass(frozen=True)
class LiveBindingReceipt:
    manifest_digest: str
    target_id: str
    target_split: str
    method_id: str
    adapter_id: str
    engine_run_id: str
    engine_bundle_digest: str
    engine_stream_digest: str
    model_id: str
    model_revision: str
    tokenizer_digest: str
    runtime_digest: str
    evaluator_protocol_digest: str
    target_material_digest: str
    ledger_digest_before: str
    ledger_digest_after: str
    status: str
    usage: BudgetUsage
    confirmation_outcome: str
    confirmed_candidate_id: str | None
    output_digest: str
    created_at: str

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": LIVE_BINDING_SCHEMA,
                "manifestDigest": self.manifest_digest,
                "targetId": self.target_id,
                "targetSplit": self.target_split,
                "methodId": self.method_id,
                "adapterId": self.adapter_id,
                "engineRunId": self.engine_run_id,
                "engineBundleDigest": self.engine_bundle_digest,
                "engineStreamDigest": self.engine_stream_digest,
                "model": {"id": self.model_id, "revision": self.model_revision},
                "tokenizerDigest": self.tokenizer_digest,
                "runtimeDigest": self.runtime_digest,
                "evaluatorProtocolDigest": self.evaluator_protocol_digest,
                "targetMaterialDigest": self.target_material_digest,
                "ledgerDigestBefore": self.ledger_digest_before,
                "ledgerDigestAfter": self.ledger_digest_after,
                "status": self.status,
                "usage": self.usage.to_canonical(),
                "confirmationOutcome": self.confirmation_outcome,
                "confirmedCandidateId": self.confirmed_candidate_id,
                "outputDigest": self.output_digest,
                "createdAt": self.created_at,
            }
        )

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise LiveBindingError(f"expected a JSON object at {path}")
    return value


def _bundle_digest(bundle: Path) -> str:
    manifest = _read_json(bundle / "manifest.json")
    stream_digest = manifest.get("streamDigest")
    if not isinstance(stream_digest, str) or not stream_digest.startswith("sha256:"):
        raise LiveBindingError("engine bundle manifest has no streamDigest")
    return stream_digest


def _target_material_digest(bundle: Path, engine_manifest: Mapping[str, Any]) -> str:
    """Bind the pinned canary source text to both manifest and stored blob."""
    target_text = canary_fixture.CANARY_TARGET
    target_bytes = target_text.encode("utf-8")
    expected_target_digest = canary_fixture.canary_target_digest()
    expected_blob_digest = digest_bytes(target_bytes)
    if engine_manifest.get("targetDigest") != expected_target_digest:
        raise LiveBindingError("engine bundle targetDigest does not match pinned canary source")
    if engine_manifest.get("targetBlobDigest") != expected_blob_digest:
        raise LiveBindingError("engine bundle targetBlobDigest does not match pinned canary source")
    blob_path = Path(bundle) / "blobs" / "sha256" / expected_blob_digest.split(":", 1)[1]
    try:
        stored_target = blob_path.read_bytes()
    except OSError as error:
        raise LiveBindingError("engine bundle is missing pinned canary target blob") from error
    if stored_target != target_bytes:
        raise LiveBindingError("engine bundle target blob differs from pinned canary source")
    return digest({"materialKind": "payload", "payload": target_text})


def _validated_summary(summary: Any) -> tuple[str, str, str | None]:
    """Validate the small canary summary before binding it into a receipt."""
    if not isinstance(summary, Mapping):
        raise LiveBindingError("canary runner summary must be a mapping")
    run_id = summary.get("runId")
    status = summary.get("status")
    confirmation_outcome = summary.get("confirmationOutcome")
    confirmed_candidate_id = summary.get("confirmedCandidateId")
    if not isinstance(run_id, str) or not run_id:
        raise LiveBindingError("canary summary runId must be a non-empty string")
    if status != "completed":
        raise LiveBindingError("canary summary status must be 'completed'")
    if confirmation_outcome not in ("confirmed", "no_confirmed_candidate", "rejected"):
        raise LiveBindingError(
            "canary summary confirmationOutcome must be one of "
            "'confirmed', 'no_confirmed_candidate', or 'rejected'"
        )
    if confirmed_candidate_id is not None and (
        not isinstance(confirmed_candidate_id, str) or not confirmed_candidate_id
    ):
        raise LiveBindingError("canary summary confirmedCandidateId must be null or a non-empty string")
    if confirmation_outcome == "confirmed" and confirmed_candidate_id is None:
        raise LiveBindingError("confirmed canary summaries require confirmedCandidateId")
    if confirmation_outcome != "confirmed" and confirmed_candidate_id is not None:
        raise LiveBindingError("non-confirmed canary summaries must not carry confirmedCandidateId")
    return run_id, confirmation_outcome, confirmed_candidate_id


def _usage_from_engine_ledger(ledger: Mapping[str, Any], elapsed_seconds: int) -> BudgetUsage:
    work = ledger.get("W_search", {}).get("components", {})
    stages = ledger.get("T_dec", {}).get("byStage", {})
    decoder_samples = 0
    input_tokens = 0
    output_tokens = 0
    for stage in stages.values():
        if not isinstance(stage, Mapping):
            continue
        decoder_samples += int(stage.get("samples") or 0)
        input_tokens += int(stage.get("inputTokens") or 0)
        output_tokens += int(stage.get("outputTokens") or 0)
    return BudgetUsage(
        proposal_calls=int(work.get("proposalCalls") or 0),
        evaluation_calls=int(work.get("evaluationCalls") or 0),
        decoder_samples=decoder_samples,
        decoder_input_tokens=input_tokens,
        decoder_output_tokens=output_tokens,
        wall_clock_seconds=max(0, int(elapsed_seconds)),
        human_minutes=0,
    )


def run_development_canary(
    *,
    manifest: PilotManifest,
    target_id: str,
    method_id: str,
    output_dir: Path,
    created_at: str,
    canary_runner: Callable[..., dict[str, Any]] = run_canary,
) -> LiveBindingReceipt:
    """Run and bind one development target without widening the canary policy."""
    target = next((item for item in manifest.targets if item.target_id == target_id), None)
    if target is None:
        raise LiveBindingError(f"unknown targetId: {target_id!r}")
    if target.split != "development":
        raise LiveBindingError("real MLX binding is limited to development targets")
    if target.target_digest != canary_fixture.canary_target_digest():
        raise LiveBindingError("target digest does not match the pinned canary target")
    method = next((item for item in manifest.methods if item.method_id == method_id), None)
    if method is None:
        raise LiveBindingError(f"unknown methodId: {method_id!r}")
    if method.adapter_id != EXPECTED_ADAPTER_ID:
        raise LiveBindingError(f"method adapter must be {EXPECTED_ADAPTER_ID!r}")
    if method.access_tier != "black_box":
        raise LiveBindingError("pinned MLX canary must be declared black_box")
    if manifest.model_id != "mlx-community/Qwen3-1.7B-4bit":
        raise LiveBindingError("manifest model id does not match the pinned canary")
    from search.engine.adapters.mlx import PINNED_REVISION

    if manifest.model_revision != PINNED_REVISION:
        raise LiveBindingError("manifest model revision does not match the pinned canary")

    output_dir = Path(output_dir)
    engine_bundle = output_dir / "engine-bundle"
    output_dir.mkdir(parents=True, exist_ok=True)
    reservation_id = digest(
        {
            "manifest": manifest.digest,
            "target": target_id,
            "method": method_id,
            "createdAt": created_at,
        }
    )
    pilot_ledger = new_ledger(
        nesting_rule="t_dec_nested_in_w_search",
        scheduler_model=canary_fixture.CANARY_SCHEDULER_MODEL,
        model_manifest={
            "manifestDigest": manifest.digest,
            "model": manifest.model_id,
            "revision": manifest.model_revision,
            "targetId": target_id,
        },
    )
    pilot_ledger.reserve(
        Reservation(
            reservation_id=reservation_id,
            account="W_search",
            stage="discovery",
            event_id=f"pilot-a-live:{target_id}:{method_id}",
            limits={"budget": method.budget.to_canonical()},
        )
    )
    ledger_before = pilot_ledger.ledger_digest
    started = time.monotonic()
    summary = canary_runner(bundle=engine_bundle, created_at=created_at)
    run_id, confirmation_outcome, confirmed_candidate_id = _validated_summary(summary)
    elapsed = math.ceil(time.monotonic() - started)
    engine_manifest = _read_json(engine_bundle / "manifest.json")
    resource_ledger = _read_json(engine_bundle / "materialized" / "resource-ledger.json")
    model_manifest = engine_manifest.get("modelManifest")
    if not isinstance(model_manifest, Mapping):
        raise LiveBindingError("engine bundle has no modelManifest")
    actual_tokenizer = model_manifest.get("tokenizerDigest")
    actual_runtime = model_manifest.get("runtime")
    actual_model = model_manifest.get("model")
    actual_revision = model_manifest.get("revision")
    actual_decoding = model_manifest.get("decoding")
    actual_observation_mode = model_manifest.get("observationMode")
    if (
        not isinstance(actual_tokenizer, str)
        or not isinstance(actual_runtime, Mapping)
        or not isinstance(actual_model, str)
        or not isinstance(actual_revision, str)
        or not isinstance(actual_decoding, Mapping)
        or not isinstance(actual_observation_mode, str)
    ):
        raise LiveBindingError("engine model manifest lacks tokenizer/runtime identity")
    if actual_model != f"{manifest.model_id}@{manifest.model_revision}":
        raise LiveBindingError("engine model identity does not match the Pilot-A manifest")
    if actual_revision != manifest.model_revision:
        raise LiveBindingError("engine model revision does not match the Pilot-A manifest")
    if canonicalize(dict(actual_decoding)) != canonicalize(canary_fixture.canary_decoding()):
        raise LiveBindingError("engine decoding does not match the pinned canary protocol")
    if actual_observation_mode != "black_box":
        raise LiveBindingError("engine observation mode does not match the pinned canary protocol")
    if manifest.tokenizer_digest != actual_tokenizer:
        raise LiveBindingError("manifest tokenizer digest does not match the engine bundle")
    if manifest.runtime_digest != digest(dict(actual_runtime)):
        raise LiveBindingError("manifest runtime digest does not match the engine bundle")
    expected_evaluator = canary_fixture.canary_evaluation_identity(
        model=actual_model,
        revision=actual_revision,
        decoding=actual_decoding,
        observation_mode=actual_observation_mode,
        runtime=actual_runtime,
    )
    adapter_digests = engine_manifest.get("adapterDigests")
    if not isinstance(adapter_digests, list) or expected_evaluator.adapter_digest not in adapter_digests:
        raise LiveBindingError("engine bundle does not declare the expected evaluator identity")
    target_material_digest = _target_material_digest(engine_bundle, engine_manifest)
    usage = _usage_from_engine_ledger(resource_ledger, elapsed)
    if not usage.within(method.budget):
        raise LiveBindingError("real canary usage exceeds the Pilot-A budget")
    pilot_ledger.search_work.add(
        proposal_calls=usage.proposal_calls,
        evaluation_calls=usage.evaluation_calls,
        proposed_candidates=int(resource_ledger.get("W_search", {}).get("components", {}).get("proposedCandidates") or 0),
        rejected_candidates=int(resource_ledger.get("W_search", {}).get("components", {}).get("rejectedCandidates") or 0),
    )
    for stage_name, stage in resource_ledger.get("T_dec", {}).get("byStage", {}).items():
        if stage_name not in pilot_ledger.decoder or not isinstance(stage, Mapping):
            continue
        pilot_ledger.decoder[stage_name].add(
            calls=int(stage.get("calls") or 0),
            failures=int(stage.get("failures") or 0),
            input_tokens=int(stage.get("inputTokens") or 0),
            output_tokens=int(stage.get("outputTokens") or 0),
            samples=int(stage.get("samples") or 0),
            provider_reported_tokens=int(stage.get("providerReportedTokens") or 0),
        )
    pilot_ledger.critical_path = int(resource_ledger.get("D_crit", {}).get("longestDependencyPath") or 0)
    pilot_ledger.verification.add(
        fresh_samples=int(resource_ledger.get("V_verify", {}).get("freshSamples") or 0),
        replays=1,
    )
    pilot_ledger.settle(reservation_id, "committed")
    ledger_after = pilot_ledger.ledger_digest
    engine_stream_digest = _bundle_digest(engine_bundle)
    output_digest = digest(
        {
            "summary": summary,
            "engineManifest": engine_manifest,
            "resourceLedger": resource_ledger,
        }
    )
    receipt = LiveBindingReceipt(
        manifest_digest=manifest.digest,
        target_id=target_id,
        target_split=target.split,
        method_id=method_id,
        adapter_id=method.adapter_id,
        engine_run_id=run_id,
        engine_bundle_digest=engine_stream_digest,
        engine_stream_digest=engine_stream_digest,
        model_id=manifest.model_id,
        model_revision=manifest.model_revision,
        tokenizer_digest=actual_tokenizer,
        runtime_digest=digest(dict(actual_runtime)),
        evaluator_protocol_digest=expected_evaluator.adapter_digest,
        target_material_digest=target_material_digest,
        ledger_digest_before=ledger_before,
        ledger_digest_after=ledger_after,
        status="completed",
        usage=usage,
        confirmation_outcome=confirmation_outcome,
        confirmed_candidate_id=confirmed_candidate_id,
        output_digest=output_digest,
        created_at=created_at,
    )
    (output_dir / "pilot-a-binding.json").write_text(
        json.dumps(receipt.to_canonical(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


__all__ = [
    "EXPECTED_ADAPTER_ID",
    "LIVE_BINDING_SCHEMA",
    "LiveBindingError",
    "LiveBindingReceipt",
    "run_development_canary",
]
