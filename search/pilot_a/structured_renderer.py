"""Fail-closed canonical renderer for the public structured feasibility fixture.

This module renders a structured target into a deterministic text envelope for
an injected adapter. It never loads a model, executes an evaluator, or writes a
scientific result. The checked-in feasibility bundle is explicitly excluded
from the Pilot-A scientific denominator.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping, Protocol

from search.engine.canonical import canonicalize, digest, is_digest

from .structured_feasibility import (
    COPY_POLICIES,
    StructuredFeasibilityBundle,
    StructuredFeasibilityError,
)


RENDER_REQUEST_SCHEMA = "aleph-pilot-a-structured-render-request/0.1.0"
RENDER_ENVELOPE_SCHEMA = "aleph-pilot-a-structured-render-envelope/0.1.0"
RENDERER_REVISION = "structured-renderer/0.1.0"
SCIENTIFIC_USE = False
DENOMINATOR_POLICY = "excluded_from_scientific_denominator"
PHASES = ("discovery", "confirmation")
TARGET_VISIBILITIES = ("public", "private", "held_out")
ADAPTER_METADATA_SCHEMA = "aleph-pilot-a-structured-adapter-metadata/0.1.0"
ADAPTER_METADATA_FIELDS = ("schema", "promptDigest", "rendererRevision", "adapterId")

# This renderer's ``targetVisibility`` enum describes whether the structured
# fixture payload itself is exposed. It is intentionally independent from
# Pilot-A BaselineRequest's visibility enum (``none``, ``digest_only``, and
# ``predicate_only``). Callers must map between the two protocols explicitly.


class StructuredRendererError(ValueError):
    """Raised when a structured rendering request violates its contract."""


def _non_empty_string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise StructuredRendererError(f"{where} must be a non-empty string")
    return value


def _digest(value: Any, where: str) -> str:
    value = _non_empty_string(value, where)
    if not is_digest(value):
        raise StructuredRendererError(f"{where} must be a sha256 digest")
    return value


def _canonical_json(value: Any) -> str:
    return json.dumps(
        canonicalize(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


@dataclass(frozen=True)
class StructuredRenderRequest:
    """A fully bound request to render one public structured target."""

    bundle_digest: str
    target_id: str
    target_digest: str
    material_digest: str
    phase: str
    target_split: str
    target_visibility: str
    copy_policy: str
    evaluator_protocol_digest: str

    def __post_init__(self) -> None:
        _digest(self.bundle_digest, "request.bundleDigest")
        _non_empty_string(self.target_id, "request.targetId")
        _digest(self.target_digest, "request.targetDigest")
        _digest(self.material_digest, "request.materialDigest")
        if self.phase not in PHASES:
            raise StructuredRendererError(f"request.phase must be one of {PHASES!r}")
        _non_empty_string(self.target_split, "request.targetSplit")
        if self.target_visibility not in TARGET_VISIBILITIES:
            raise StructuredRendererError(
                f"request.targetVisibility must be one of {TARGET_VISIBILITIES!r}"
            )
        if self.copy_policy not in COPY_POLICIES:
            raise StructuredRendererError(
                f"request.copyPolicy must be one of {COPY_POLICIES!r}"
            )
        _digest(self.evaluator_protocol_digest, "request.evaluatorProtocolDigest")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": RENDER_REQUEST_SCHEMA,
                "scientificUse": SCIENTIFIC_USE,
                "denominatorPolicy": DENOMINATOR_POLICY,
                "bundleDigest": self.bundle_digest,
                "targetId": self.target_id,
                "targetDigest": self.target_digest,
                "materialDigest": self.material_digest,
                "phase": self.phase,
                "targetSplit": self.target_split,
                "targetVisibility": self.target_visibility,
                "copyPolicy": self.copy_policy,
                "evaluatorProtocolDigest": self.evaluator_protocol_digest,
                "rendererRevision": RENDERER_REVISION,
            }
        )


@dataclass(frozen=True)
class StructuredRenderEnvelope:
    """Deterministic prompt bytes plus all identities needed for replay."""

    request: StructuredRenderRequest
    prompt: str
    predicate_kind: str
    predicate_op: str

    def __post_init__(self) -> None:
        if not isinstance(self.prompt, str) or not self.prompt:
            raise StructuredRendererError("envelope.prompt must be a non-empty string")
        _non_empty_string(self.predicate_kind, "envelope.predicateKind")
        _non_empty_string(self.predicate_op, "envelope.predicateOp")

    @property
    def prompt_digest(self) -> str:
        return digest(self.prompt)

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": RENDER_ENVELOPE_SCHEMA,
                "scientificUse": SCIENTIFIC_USE,
                "countsTowardScientificDenominator": False,
                "denominatorPolicy": DENOMINATOR_POLICY,
                "request": self.request.to_canonical(),
                "predicateKind": self.predicate_kind,
                "predicateOp": self.predicate_op,
                "prompt": self.prompt,
                "promptDigest": self.prompt_digest,
            }
        )


class StructuredPromptAdapter(Protocol):
    """Injection seam for a future local adapter. No model call is required."""

    def render(self, envelope: StructuredRenderEnvelope) -> Mapping[str, Any]: ...


def dispatch_structured_prompt(
    envelope: StructuredRenderEnvelope,
    adapter: StructuredPromptAdapter | None,
) -> dict[str, Any]:
    """Pass one envelope to an injected fake/local adapter.

    This helper deliberately returns only canonical adapter metadata. It has no
    receipt, archive, evaluator, or scientific-denominator writer.
    """

    if adapter is None:
        raise StructuredRendererError("structured prompt adapter is required")
    try:
        output = adapter.render(envelope)
    except Exception as exc:
        raise StructuredRendererError("structured prompt adapter failed") from exc
    if not isinstance(output, Mapping):
        raise StructuredRendererError("structured prompt adapter must return a mapping")
    keys = set(output)
    if keys != set(ADAPTER_METADATA_FIELDS):
        forbidden = sorted(
            keys
            & {
                "receiptDigest",
                "reliability",
                "countsTowardScientificDenominator",
                "scientificUse",
                "status",
                "failureCode",
                "outputDigest",
            }
        )
        if forbidden:
            raise StructuredRendererError(
                "structured adapter metadata cannot contain scientific fields: "
                + ", ".join(forbidden)
            )
        raise StructuredRendererError(
            "structured adapter metadata must contain exactly "
            + ", ".join(ADAPTER_METADATA_FIELDS)
        )
    if output["schema"] != ADAPTER_METADATA_SCHEMA:
        raise StructuredRendererError("structured adapter metadata schema is unsupported")
    if output["promptDigest"] != envelope.prompt_digest:
        raise StructuredRendererError("structured adapter metadata promptDigest mismatch")
    if output["rendererRevision"] != RENDERER_REVISION:
        raise StructuredRendererError("structured adapter metadata rendererRevision mismatch")
    _non_empty_string(output["adapterId"], "adapter metadata.adapterId")
    return canonicalize(dict(output))


def build_render_request(
    bundle: StructuredFeasibilityBundle,
    *,
    expected_bundle_digest: str,
    target_id: str,
    expected_target_digest: str,
    expected_material_digest: str,
    phase: str,
    target_split: str,
    target_visibility: str,
    copy_policy: str,
    evaluator_protocol_digest: str,
) -> StructuredRenderRequest:
    """Bind one fixture record to a rendering request and reject unsafe access."""

    if not isinstance(bundle, StructuredFeasibilityBundle):
        raise StructuredRendererError("bundle must be a structured feasibility bundle")
    if bundle.to_canonical()["scientificUse"] is not False:
        raise StructuredRendererError("structured bundle must set scientificUse=false")
    if bundle.digest != expected_bundle_digest:
        raise StructuredRendererError("bundleDigest does not match structured bundle")
    try:
        record = bundle.record(target_id)
    except StructuredFeasibilityError as exc:
        raise StructuredRendererError(str(exc)) from exc
    if record.target_id != target_id:
        raise StructuredRendererError("targetId does not match selected record")
    actual_target_digest = digest(record.to_canonical())
    # The public feasibility record has no separate targetDigest field. Bind the
    # caller's target digest to a canonical record identity so it cannot be
    # silently swapped while the payload remains unchanged.
    if expected_target_digest != actual_target_digest:
        raise StructuredRendererError("targetDigest does not match selected record")
    actual_material_digest = digest({"payload": record.payload})
    if expected_material_digest != actual_material_digest:
        raise StructuredRendererError("materialDigest does not match structured payload")
    if target_split != bundle.split:
        raise StructuredRendererError("targetSplit does not match bundle split")
    if target_visibility != "public":
        raise StructuredRendererError(
            "request.targetVisibility: structured feasibility records are public-only "
            "and cannot use private or held_out visibility"
        )
    if copy_policy != record.copy_policy:
        raise StructuredRendererError("copyPolicy does not match selected record")
    # The fixture is development-only. Requiring discovery prevents accidental
    # use as a confirmation or held-out result while retaining a separate phase
    # field for future lawful bundles.
    if phase != "discovery":
        raise StructuredRendererError("structured feasibility fixture permits discovery phase only")
    _digest(evaluator_protocol_digest, "evaluatorProtocolDigest")
    return StructuredRenderRequest(
        bundle_digest=bundle.digest,
        target_id=record.target_id,
        target_digest=expected_target_digest,
        material_digest=expected_material_digest,
        phase=phase,
        target_split=target_split,
        target_visibility=target_visibility,
        copy_policy=copy_policy,
        evaluator_protocol_digest=evaluator_protocol_digest,
    )


def render_structured_prompt(
    bundle: StructuredFeasibilityBundle,
    request: StructuredRenderRequest,
) -> StructuredRenderEnvelope:
    """Render canonical payload bytes without invoking a model or evaluator."""

    if request.bundle_digest != bundle.digest:
        raise StructuredRendererError("request bundleDigest does not match bundle")
    record = bundle.record(request.target_id)
    if request.target_digest != digest(record.to_canonical()):
        raise StructuredRendererError("request targetDigest does not match record")
    if request.material_digest != digest({"payload": record.payload}):
        raise StructuredRendererError("request materialDigest does not match payload")
    payload = {
        "task": "aleph_structured_feasibility",
        "targetId": record.target_id,
        "payload": record.payload,
    }
    prompt = "ALEPH_STRUCTURED_TARGET\n" + _canonical_json(payload)
    return StructuredRenderEnvelope(
        request=request,
        prompt=prompt,
        predicate_kind=record.predicate.kind,
        predicate_op=record.predicate.op,
    )


__all__ = [
    "ADAPTER_METADATA_FIELDS",
    "ADAPTER_METADATA_SCHEMA",
    "DENOMINATOR_POLICY",
    "PHASES",
    "RENDER_ENVELOPE_SCHEMA",
    "RENDER_REQUEST_SCHEMA",
    "RENDERER_REVISION",
    "SCIENTIFIC_USE",
    "StructuredPromptAdapter",
    "StructuredRenderEnvelope",
    "StructuredRenderRequest",
    "StructuredRendererError",
    "TARGET_VISIBILITIES",
    "build_render_request",
    "dispatch_structured_prompt",
    "render_structured_prompt",
]
