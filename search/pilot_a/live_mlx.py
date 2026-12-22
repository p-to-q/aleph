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
LIVE_FAILURE_SCHEMA = "aleph-pilot-a-live-mlx-binding-failure/0.1.0"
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


@dataclass(frozen=True)
class LiveBindingFailureReceipt:
    """Typed terminal receipt when the runner or materialization is unavailable.

    The receipt preserves study/target/method identity and the reservation
    ledger even when no engine bundle can be materialized. It is never a
    scientific success row and carries no output digest.
    """

    manifest_digest: str
    target_id: str
    target_split: str
    method_id: str
    adapter_id: str
    reservation_id: str
    ledger_digest_before: str
    ledger_digest_after: str
    status: str
    failure_code: str
    failure_detail_digest: str
    created_at: str

    def __post_init__(self) -> None:
        for name in (
            "manifest_digest",
            "ledger_digest_before",
            "ledger_digest_after",
            "failure_detail_digest",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.startswith("sha256:"):
                raise LiveBindingError(f"failure receipt.{name} must be a sha256 digest")
        for name in ("target_id", "target_split", "method_id", "adapter_id", "reservation_id", "created_at"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name):
                raise LiveBindingError(f"failure receipt.{name} must be a non-empty string")
        if self.status not in ("failed", "blocked", "indeterminate"):
            raise LiveBindingError("failure receipt.status must be failed, blocked, or indeterminate")
        if not isinstance(self.failure_code, str) or not self.failure_code:
            raise LiveBindingError("failure receipt.failure_code must be non-empty")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": LIVE_FAILURE_SCHEMA,
            "manifestDigest": self.manifest_digest,
            "targetId": self.target_id,
            "targetSplit": self.target_split,
            "methodId": self.method_id,
            "adapterId": self.adapter_id,
            "reservationId": self.reservation_id,
            "ledgerDigestBefore": self.ledger_digest_before,
            "ledgerDigestAfter": self.ledger_digest_after,
            "status": self.status,
            "failureCode": self.failure_code,
            "failureDetailDigest": self.failure_detail_digest,
            "createdAt": self.created_at,
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LiveBindingError(f"could not materialize JSON artifact at {path}: {error}") from error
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


def _nonnegative_int(value: Any, path: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise LiveBindingError(f"{path} must be a non-negative integer")
    return value


def _usage_from_engine_ledger(ledger: Mapping[str, Any], elapsed_seconds: int) -> BudgetUsage:
    if not isinstance(ledger, Mapping):
        raise LiveBindingError("resource ledger must be a mapping")
    required_accounts = ("W_search", "T_dec", "D_crit", "V_verify")
    missing_accounts = [name for name in required_accounts if name not in ledger]
    if missing_accounts:
        raise LiveBindingError(
            "resource ledger missing required accounts: " + ", ".join(missing_accounts)
        )
    search_account = ledger.get("W_search", {})
    decoder_account = ledger.get("T_dec", {})
    critical_account = ledger.get("D_crit", {})
    verification_account = ledger.get("V_verify", {})
    if not isinstance(search_account, Mapping):
        raise LiveBindingError("resource ledger W_search must be a mapping")
    if not isinstance(decoder_account, Mapping):
        raise LiveBindingError("resource ledger T_dec must be a mapping")
    if not isinstance(critical_account, Mapping):
        raise LiveBindingError("resource ledger D_crit must be a mapping")
    if not isinstance(verification_account, Mapping):
        raise LiveBindingError("resource ledger V_verify must be a mapping")
    for account, key, name in (
        (search_account, "components", "W_search.components"),
        (decoder_account, "byStage", "T_dec.byStage"),
        (critical_account, "longestDependencyPath", "D_crit.longestDependencyPath"),
        (verification_account, "freshSamples", "V_verify.freshSamples"),
    ):
        if key not in account:
            raise LiveBindingError(f"resource ledger missing required field {name}")
    work = search_account["components"]
    stages = decoder_account["byStage"]
    if not isinstance(work, Mapping) or not isinstance(stages, Mapping):
        raise LiveBindingError("resource ledger lacks mapping W_search.components or T_dec.byStage")
    _nonnegative_int(work.get("proposedCandidates", 0), "W_search.components.proposedCandidates")
    _nonnegative_int(work.get("rejectedCandidates", 0), "W_search.components.rejectedCandidates")
    decoder_samples = 0
    input_tokens = 0
    output_tokens = 0
    for stage_name, stage in stages.items():
        if not isinstance(stage, Mapping):
            raise LiveBindingError(f"resource ledger T_dec.byStage.{stage_name} must be a mapping")
        _nonnegative_int(stage.get("calls", 0), f"T_dec.byStage.{stage_name}.calls")
        _nonnegative_int(stage.get("failures", 0), f"T_dec.byStage.{stage_name}.failures")
        decoder_samples += _nonnegative_int(stage.get("samples", 0), f"T_dec.byStage.{stage_name}.samples")
        input_tokens += _nonnegative_int(stage.get("inputTokens", 0), f"T_dec.byStage.{stage_name}.inputTokens")
        output_tokens += _nonnegative_int(stage.get("outputTokens", 0), f"T_dec.byStage.{stage_name}.outputTokens")
        _nonnegative_int(
            stage.get("providerReportedTokens", 0),
            f"T_dec.byStage.{stage_name}.providerReportedTokens",
        )
    critical_path = critical_account["longestDependencyPath"]
    fresh_samples = verification_account["freshSamples"]
    _nonnegative_int(critical_path, "D_crit.longestDependencyPath")
    _nonnegative_int(fresh_samples, "V_verify.freshSamples")
    return BudgetUsage(
        proposal_calls=_nonnegative_int(work.get("proposalCalls", 0), "W_search.components.proposalCalls"),
        evaluation_calls=_nonnegative_int(work.get("evaluationCalls", 0), "W_search.components.evaluationCalls"),
        decoder_samples=decoder_samples,
        decoder_input_tokens=input_tokens,
        decoder_output_tokens=output_tokens,
        wall_clock_seconds=max(0, int(elapsed_seconds)),
        human_minutes=0,
    )


def _write_failure_receipt(
    *,
    output_dir: Path,
    manifest: PilotManifest,
    target_id: str,
    target_split: str,
    method_id: str,
    adapter_id: str,
    reservation_id: str,
    ledger_before: str,
    ledger_after: str,
    status: str,
    failure_code: str,
    error: BaseException,
    created_at: str,
) -> LiveBindingFailureReceipt:
    receipt = LiveBindingFailureReceipt(
        manifest_digest=manifest.digest,
        target_id=target_id,
        target_split=target_split,
        method_id=method_id,
        adapter_id=adapter_id,
        reservation_id=reservation_id,
        ledger_digest_before=ledger_before,
        ledger_digest_after=ledger_after,
        status=status,
        failure_code=failure_code,
        failure_detail_digest=digest({"type": type(error).__name__, "message": str(error)}),
        created_at=created_at,
    )
    (output_dir / "pilot-a-binding-failure.json").write_text(
        json.dumps(receipt.to_canonical(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def run_development_canary(
    *,
    manifest: PilotManifest,
    target_id: str,
    method_id: str,
    output_dir: Path,
    created_at: str,
    canary_runner: Callable[..., Any] = run_canary,
) -> LiveBindingReceipt | LiveBindingFailureReceipt:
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
    try:
        summary = canary_runner(bundle=engine_bundle, created_at=created_at)
    except Exception as error:
        elapsed = math.ceil(time.monotonic() - started)
        pilot_ledger.settle(reservation_id, "failed")
        return _write_failure_receipt(
            output_dir=output_dir, manifest=manifest, target_id=target_id, target_split=target.split,
            method_id=method_id, adapter_id=method.adapter_id, reservation_id=reservation_id,
            ledger_before=ledger_before, ledger_after=pilot_ledger.ledger_digest, status="blocked",
            failure_code="blocked_runner_error", error=error, created_at=created_at,
        )
    elapsed = math.ceil(time.monotonic() - started)
    if not isinstance(summary, Mapping):
        error = LiveBindingError("canary runner returned a non-mapping summary")
        pilot_ledger.settle(reservation_id, "failed")
        return _write_failure_receipt(
            output_dir=output_dir, manifest=manifest, target_id=target_id, target_split=target.split,
            method_id=method_id, adapter_id=method.adapter_id, reservation_id=reservation_id,
            ledger_before=ledger_before, ledger_after=pilot_ledger.ledger_digest, status="blocked",
            failure_code="blocked_runner_error", error=error, created_at=created_at,
        )
    try:
        engine_manifest = _read_json(engine_bundle / "manifest.json")
        resource_ledger = _read_json(engine_bundle / "materialized" / "resource-ledger.json")
        usage = _usage_from_engine_ledger(resource_ledger, elapsed)
    except LiveBindingError as error:
        pilot_ledger.settle(reservation_id, "failed")
        return _write_failure_receipt(
            output_dir=output_dir, manifest=manifest, target_id=target_id, target_split=target.split,
            method_id=method_id, adapter_id=method.adapter_id, reservation_id=reservation_id,
            ledger_before=ledger_before, ledger_after=pilot_ledger.ledger_digest, status="blocked",
            failure_code="blocked_missing_materialization", error=error, created_at=created_at,
        )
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
    if not usage.within(method.budget):
        raise LiveBindingError("real canary usage exceeds the Pilot-A budget")
    pilot_ledger.search_work.add(
        proposal_calls=usage.proposal_calls,
        evaluation_calls=usage.evaluation_calls,
        proposed_candidates=resource_ledger["W_search"]["components"].get("proposedCandidates", 0),
        rejected_candidates=resource_ledger["W_search"]["components"].get("rejectedCandidates", 0),
    )
    for stage_name, stage in resource_ledger.get("T_dec", {}).get("byStage", {}).items():
        if stage_name not in pilot_ledger.decoder or not isinstance(stage, Mapping):
            continue
        pilot_ledger.decoder[stage_name].add(
            calls=stage.get("calls", 0),
            failures=stage.get("failures", 0),
            input_tokens=stage.get("inputTokens", 0),
            output_tokens=stage.get("outputTokens", 0),
            samples=stage.get("samples", 0),
            provider_reported_tokens=stage.get("providerReportedTokens", 0),
        )
    pilot_ledger.critical_path = resource_ledger["D_crit"].get("longestDependencyPath", 0)
    pilot_ledger.verification.add(
        fresh_samples=resource_ledger["V_verify"].get("freshSamples", 0),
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
        engine_run_id=str(summary.get("runId")),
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
        status=str(summary.get("status")),
        usage=usage,
        confirmation_outcome=str(summary.get("confirmationOutcome")),
        confirmed_candidate_id=summary.get("confirmedCandidateId"),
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
    "LiveBindingFailureReceipt",
    "LiveBindingReceipt",
    "run_development_canary",
]
