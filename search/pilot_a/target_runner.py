"""Digest-bound generic target-material runner seam for Pilot A.

This module is an adapter boundary, not a scientific result writer.  It accepts
one digest-bound private target, asks an injected renderer to create the model
prompt, and asks an injected MLX-compatible adapter to return source, output,
and evaluator receipts.  The runner never calls MLX directly and never appends
to a scientific archive.  Missing or malformed receipts fail closed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

from search.engine.canonical import canonicalize, digest, is_digest

from .baselines import BudgetUsage, budget_usage_from_canonical
from .target_material import PrivateTargetBundle


TARGET_RUNNER_REQUEST_SCHEMA = "aleph-pilot-a-target-runner-request/0.1.0"
TARGET_RUNNER_RESULT_SCHEMA = "aleph-pilot-a-target-runner-result/0.2.0"
RUNNER_STATUSES = ("completed", "blocked", "failed", "unsupported")


class TargetRunnerError(ValueError):
    """Raised for an invalid binding before adapter dispatch."""


@dataclass(frozen=True)
class TargetRunnerRequest:
    bundle_digest: str
    target_set_id: str
    target_set_digest: str
    split: str
    target_id: str
    target_digest: str
    material_digest: str
    payload: Any
    evaluator_predicate: str
    evaluator_protocol_digest: str
    renderer_revision: str
    prompt: str
    prompt_digest: str
    method_id: str
    scientific_use: bool = False

    def __post_init__(self) -> None:
        for name in (
            "bundle_digest",
            "target_set_digest",
            "target_digest",
            "material_digest",
            "evaluator_protocol_digest",
            "prompt_digest",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not is_digest(value):
                raise TargetRunnerError(f"request.{name} must be a sha256 digest")
        for name in (
            "target_set_id",
            "split",
            "target_id",
            "renderer_revision",
            "evaluator_predicate",
            "method_id",
            "prompt",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise TargetRunnerError(f"request.{name} must be a non-empty string")
        if not isinstance(self.scientific_use, bool):
            raise TargetRunnerError("request.scientificUse must be boolean")
        if digest(self.prompt) != self.prompt_digest:
            raise TargetRunnerError("request.promptDigest does not match prompt")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": TARGET_RUNNER_REQUEST_SCHEMA,
                "bundleDigest": self.bundle_digest,
                "targetSetId": self.target_set_id,
                "targetSetDigest": self.target_set_digest,
                "split": self.split,
                "targetId": self.target_id,
                "targetDigest": self.target_digest,
                "materialDigest": self.material_digest,
                "payload": self.payload,
                "evaluatorPredicate": self.evaluator_predicate,
                "evaluatorProtocolDigest": self.evaluator_protocol_digest,
                "rendererRevision": self.renderer_revision,
                "prompt": self.prompt,
                "promptDigest": self.prompt_digest,
                "methodId": self.method_id,
                "scientificUse": self.scientific_use,
            }
        )


class TargetPromptRenderer(Protocol):
    """Render one validated target into a model prompt."""

    revision: str

    def render(self, request: Mapping[str, Any]) -> str: ...


class TargetAwareMLXAdapter(Protocol):
    """Injected local MLX adapter contract.

    A real adapter may load the pinned model and evaluate the prompt.  It must
    return three mappings named ``sourceReceipt``, ``output``, and
    ``evaluatorReceipt`` so each evidence stream receives its own digest.
    """

    def run(self, request: TargetRunnerRequest) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class TargetRunnerResult:
    bundle_digest: str
    target_set_id: str
    target_set_digest: str
    split: str
    target_id: str
    target_digest: str
    material_digest: str
    method_id: str
    evaluator_protocol_digest: str
    prompt_digest: str
    status: str
    scientific_use: bool
    source_receipt_digest: str | None = None
    output_digest: str | None = None
    evaluator_receipt_digest: str | None = None
    usage: BudgetUsage | None = None
    failure_code: str | None = None
    failure_detail_digest: str | None = None
    # Retained in-memory so the live wrapper can persist append-only sidecars.
    # These fields are excluded from the canonical result identity because the
    # digest fields above remain the protocol-level binding.
    source_receipt: Mapping[str, Any] | None = field(default=None, repr=False, compare=False)
    output_payload: Mapping[str, Any] | None = field(default=None, repr=False, compare=False)
    evaluator_receipt: Mapping[str, Any] | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        for name in (
            "bundle_digest",
            "target_set_digest",
            "target_digest",
            "material_digest",
            "evaluator_protocol_digest",
            "prompt_digest",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not is_digest(value):
                raise TargetRunnerError(f"result.{name} must be a sha256 digest")
        for name in ("target_set_id", "split", "target_id", "method_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise TargetRunnerError(f"result.{name} must be a non-empty string")
        if self.status not in RUNNER_STATUSES:
            raise TargetRunnerError(f"result.status must be one of {RUNNER_STATUSES!r}")
        if not isinstance(self.scientific_use, bool):
            raise TargetRunnerError("result.scientificUse must be boolean")
        if self.status == "completed":
            for name in ("source_receipt_digest", "output_digest", "evaluator_receipt_digest"):
                if not is_digest(getattr(self, name)):
                    raise TargetRunnerError(f"completed result requires {name}")
            if self.failure_code is not None or self.failure_detail_digest is not None:
                raise TargetRunnerError("completed result cannot carry failure fields")
            for name in ("source_receipt", "output_payload", "evaluator_receipt"):
                value = getattr(self, name)
                if not isinstance(value, Mapping):
                    raise TargetRunnerError(f"completed result requires {name} payload")
            if self.usage is not None and not isinstance(self.usage, BudgetUsage):
                raise TargetRunnerError("result.usage must be BudgetUsage or None")
            if digest(dict(self.source_receipt)) != self.source_receipt_digest:
                raise TargetRunnerError("source receipt payload does not match sourceReceiptDigest")
            if digest(dict(self.output_payload)) != self.output_digest:
                raise TargetRunnerError("output payload does not match outputDigest")
            if digest(dict(self.evaluator_receipt)) != self.evaluator_receipt_digest:
                raise TargetRunnerError("evaluator receipt payload does not match evaluatorReceiptDigest")
        else:
            if any(getattr(self, name) is not None for name in ("source_receipt_digest", "output_digest", "evaluator_receipt_digest")):
                raise TargetRunnerError("non-completed result cannot carry receipt digests")
            if not isinstance(self.failure_code, str) or not self.failure_code:
                raise TargetRunnerError("non-completed result requires failureCode")
            if not is_digest(self.failure_detail_digest):
                raise TargetRunnerError("non-completed result requires failureDetailDigest")
            if any(getattr(self, name) is not None for name in ("source_receipt", "output_payload", "evaluator_receipt")):
                raise TargetRunnerError("non-completed result cannot carry receipt payloads")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": TARGET_RUNNER_RESULT_SCHEMA,
                "bundleDigest": self.bundle_digest,
                "targetSetId": self.target_set_id,
                "targetSetDigest": self.target_set_digest,
                "split": self.split,
                "targetId": self.target_id,
                "targetDigest": self.target_digest,
                "materialDigest": self.material_digest,
                "methodId": self.method_id,
                "evaluatorProtocolDigest": self.evaluator_protocol_digest,
                "promptDigest": self.prompt_digest,
                "status": self.status,
                "scientificUse": self.scientific_use,
                "countsTowardScientificDenominator": False,
                "sourceReceiptDigest": self.source_receipt_digest,
                "outputDigest": self.output_digest,
                "evaluatorReceiptDigest": self.evaluator_receipt_digest,
                "usage": None if self.usage is None else self.usage.to_canonical(),
                "failureCode": self.failure_code,
                "failureDetailDigest": self.failure_detail_digest,
            }
        )

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def _failure(
    *,
    bundle: PrivateTargetBundle,
    target_id: str,
    method_id: str,
    evaluator_protocol_digest: str,
    prompt_digest: str,
    status: str,
    failure_code: str,
    error: BaseException,
    scientific_use: bool,
) -> TargetRunnerResult:
    target = next(item for item in bundle.targets if item.target_id == target_id)
    return TargetRunnerResult(
        bundle_digest=bundle.digest,
        target_set_id=bundle.target_set_id,
        target_set_digest=bundle.target_set_digest,
        split=bundle.split,
        target_id=target_id,
        target_digest=target.target_digest,
        material_digest=target.material_digest,
        method_id=method_id,
        evaluator_protocol_digest=evaluator_protocol_digest,
        prompt_digest=prompt_digest,
        status=status,
        scientific_use=scientific_use,
        failure_code=failure_code,
        failure_detail_digest=digest({"type": type(error).__name__, "message": str(error)}),
    )


def run_target_material(
    *,
    bundle: PrivateTargetBundle,
    expected_bundle_digest: str,
    target_id: str,
    expected_target_digest: str,
    evaluator_predicate: str,
    evaluator_protocol_digest: str,
    method_id: str,
    renderer: TargetPromptRenderer | None,
    adapter: TargetAwareMLXAdapter | None,
    scientific_use: bool = False,
    require_usage: bool = False,
) -> TargetRunnerResult:
    """Validate one target, render it, and dispatch to an injected adapter.

    The returned result is deliberately not an archive row and always sets
    ``countsTowardScientificDenominator`` to false.  Promotion into a scientific
    denominator remains the responsibility of the later archive/promotion gate.
    """

    if not isinstance(bundle, PrivateTargetBundle):
        raise TargetRunnerError("bundle must be a PrivateTargetBundle")
    if bundle.digest != expected_bundle_digest:
        raise TargetRunnerError("bundleDigest does not match private target bundle")
    if not isinstance(target_id, str) or not target_id:
        raise TargetRunnerError("targetId must be a non-empty string")
    target = next((item for item in bundle.targets if item.target_id == target_id), None)
    if target is None:
        raise TargetRunnerError(f"targetId is not declared by private bundle: {target_id!r}")
    if target.target_digest != expected_target_digest:
        raise TargetRunnerError("targetDigest does not match private target bundle")
    if target.material_kind != "payload":
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=digest(""),
            status="unsupported",
            failure_code="unsupported_material_kind",
            error=TargetRunnerError("private target material is not a payload"),
            scientific_use=scientific_use,
        )
    if not isinstance(evaluator_predicate, str) or not evaluator_predicate:
        raise TargetRunnerError("evaluatorPredicate must be a non-empty string")
    if not is_digest(evaluator_protocol_digest):
        raise TargetRunnerError("evaluatorProtocolDigest must be a sha256 digest")
    if not isinstance(method_id, str) or not method_id:
        raise TargetRunnerError("methodId must be a non-empty string")
    if renderer is None:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=digest(""),
            status="blocked",
            failure_code="blocked_missing_renderer",
            error=TargetRunnerError("target prompt renderer is required"),
            scientific_use=scientific_use,
        )
    if adapter is None:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=digest(""),
            status="blocked",
            failure_code="blocked_missing_adapter",
            error=TargetRunnerError("target-aware MLX adapter is required"),
            scientific_use=scientific_use,
        )
    render_request = {
        "targetId": target.target_id,
        "targetDigest": target.target_digest,
        "materialDigest": target.material_digest,
        "payload": canonicalize(target.material),
        "evaluatorPredicate": evaluator_predicate,
        "evaluatorProtocolDigest": evaluator_protocol_digest,
        "methodId": method_id,
    }
    try:
        prompt = renderer.render(render_request)
    except Exception as error:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=digest(""),
            status="blocked",
            failure_code="blocked_renderer_error",
            error=error,
            scientific_use=scientific_use,
        )
    if not isinstance(prompt, str) or not prompt:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=digest(""),
            status="blocked",
            failure_code="blocked_invalid_prompt",
            error=TargetRunnerError("renderer returned an empty or non-string prompt"),
            scientific_use=scientific_use,
        )
    prompt_digest = digest(prompt)
    request = TargetRunnerRequest(
        bundle_digest=bundle.digest,
        target_set_id=bundle.target_set_id,
        target_set_digest=bundle.target_set_digest,
        split=bundle.split,
        target_id=target.target_id,
        target_digest=target.target_digest,
        material_digest=target.material_digest,
        payload=canonicalize(target.material),
        evaluator_predicate=evaluator_predicate,
        evaluator_protocol_digest=evaluator_protocol_digest,
        renderer_revision=str(getattr(renderer, "revision", "unknown")),
        prompt=prompt,
        prompt_digest=prompt_digest,
        method_id=method_id,
        scientific_use=scientific_use,
    )
    try:
        output = adapter.run(request)
    except Exception as error:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=prompt_digest,
            status="blocked",
            failure_code="blocked_adapter_error",
            error=error,
            scientific_use=scientific_use,
        )
    if not isinstance(output, Mapping):
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=prompt_digest,
            status="blocked",
            failure_code="blocked_invalid_adapter_output",
            error=TargetRunnerError("adapter must return a mapping"),
            scientific_use=scientific_use,
        )
    required = ("sourceReceipt", "output", "evaluatorReceipt") + (("usage",) if require_usage else ())
    missing = [name for name in required if name not in output]
    if missing:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=prompt_digest,
            status="blocked",
            failure_code="blocked_missing_usage" if require_usage and "usage" in missing else "blocked_missing_receipt_fields",
            error=TargetRunnerError("adapter output missing " + ", ".join(missing)),
            scientific_use=scientific_use,
        )
    try:
        source_receipt_digest = digest(dict(output["sourceReceipt"]))
        output_digest = digest(dict(output["output"]))
        evaluator_receipt_digest = digest(dict(output["evaluatorReceipt"]))
        usage = budget_usage_from_canonical(output["usage"]) if require_usage else None
        if require_usage:
            rows = output["output"].get("sampleTokenRows") if isinstance(output["output"], Mapping) else None
            if not isinstance(rows, list) or len(rows) != usage.decoder_samples:
                raise TargetRunnerError("usage decoderSamples must equal output sampleTokenRows count")
            input_tokens = 0
            output_tokens = 0
            for index, row in enumerate(rows):
                if not isinstance(row, Mapping):
                    raise TargetRunnerError(f"output sampleTokenRows[{index}] must be an object")
                pair = (row.get("inputTokens"), row.get("outputTokens"))
                if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in pair):
                    raise TargetRunnerError(f"output sampleTokenRows[{index}] token counts must be non-negative integers")
                input_tokens += pair[0]
                output_tokens += pair[1]
            if input_tokens != usage.decoder_input_tokens or output_tokens != usage.decoder_output_tokens:
                raise TargetRunnerError("usage token totals do not match output sampleTokenRows")
    except Exception as error:
        return _failure(
            bundle=bundle,
            target_id=target_id,
            method_id=method_id,
            evaluator_protocol_digest=evaluator_protocol_digest,
            prompt_digest=prompt_digest,
            status="blocked",
            failure_code="blocked_invalid_receipt_payload",
            error=error,
            scientific_use=scientific_use,
        )
    return TargetRunnerResult(
        bundle_digest=bundle.digest,
        target_set_id=bundle.target_set_id,
        target_set_digest=bundle.target_set_digest,
        split=bundle.split,
        target_id=target.target_id,
        target_digest=target.target_digest,
        material_digest=target.material_digest,
        method_id=method_id,
        evaluator_protocol_digest=evaluator_protocol_digest,
        prompt_digest=prompt_digest,
        status="completed",
        scientific_use=scientific_use,
        source_receipt_digest=source_receipt_digest,
        output_digest=output_digest,
        evaluator_receipt_digest=evaluator_receipt_digest,
        usage=usage,
        source_receipt=dict(output["sourceReceipt"]),
        output_payload=dict(output["output"]),
        evaluator_receipt=dict(output["evaluatorReceipt"]),
    )


__all__ = [
    "RUNNER_STATUSES",
    "TARGET_RUNNER_REQUEST_SCHEMA",
    "TARGET_RUNNER_RESULT_SCHEMA",
    "TargetAwareMLXAdapter",
    "TargetPromptRenderer",
    "TargetRunnerError",
    "TargetRunnerRequest",
    "TargetRunnerResult",
    "run_target_material",
]
