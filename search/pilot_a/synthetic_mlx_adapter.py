"""Fail-closed target-aware contract for synthetic-only MLX adapter tests.

This module defines an injectable adapter boundary and never loads MLX or calls
the model.  The request can carry synthetic payload and an opaque evaluator
predicate, while the result is explicitly excluded from the scientific
denominator and is not a ``MethodRunRecord`` accepted by the E1 archive.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from collections.abc import Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .synthetic_calibration import (
    SyntheticCalibrationBundle,
    build_synthetic_calibration_bundle,
)


SYNTHETIC_ADAPTER_REQUEST_SCHEMA = "aleph-pilot-a-synthetic-mlx-request/0.1.0"
SYNTHETIC_ADAPTER_RESULT_SCHEMA = "aleph-pilot-a-synthetic-mlx-result/0.1.0"
SYNTHETIC_ADAPTER_PURPOSE = "E1 orchestration and analysis smoke only"
SYNTHETIC_CALIBRATION_DIGEST = build_synthetic_calibration_bundle().digest
ADAPTER_STATUSES = ("completed", "blocked", "unsupported")


class SyntheticAdapterContractError(ValueError):
    """Raised when synthetic manifest or target identity does not bind safely."""


@dataclass(frozen=True)
class SyntheticTargetAdapterRequest:
    calibration_digest: str
    target_id: str
    target_digest: str
    payload: Any
    evaluator_predicate: str
    material_digest: str

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": SYNTHETIC_ADAPTER_REQUEST_SCHEMA,
            "scientificUse": False,
            "countsTowardScientificDenominator": False,
            "purpose": SYNTHETIC_ADAPTER_PURPOSE,
            "calibrationDigest": self.calibration_digest,
            "targetId": self.target_id,
            "targetDigest": self.target_digest,
            "payload": self.payload,
            "evaluatorPredicate": self.evaluator_predicate,
            "materialDigest": self.material_digest,
        })


class SyntheticTargetAwareMLXAdapter(Protocol):
    """Small injected interface used by fake adapters and future local MLX work."""

    def run(self, request: SyntheticTargetAdapterRequest) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class SyntheticTargetAdapterResult:
    calibration_digest: str
    target_id: str
    target_digest: str
    status: str
    adapter_output_digest: str | None = None
    failure_code: str | None = None

    def __post_init__(self) -> None:
        if not is_digest(self.calibration_digest) or not is_digest(self.target_digest):
            raise SyntheticAdapterContractError("result calibration and target digests must be sha256 digests")
        if not isinstance(self.target_id, str) or not self.target_id:
            raise SyntheticAdapterContractError("result targetId must be a non-empty string")
        if self.status not in ADAPTER_STATUSES:
            raise SyntheticAdapterContractError(f"result.status must be one of {ADAPTER_STATUSES!r}")
        if self.status == "completed":
            if not is_digest(self.adapter_output_digest) or self.failure_code is not None:
                raise SyntheticAdapterContractError("completed result requires output digest and no failureCode")
        elif self.adapter_output_digest is not None or not self.failure_code:
            raise SyntheticAdapterContractError("blocked/unsupported result requires failureCode and no output digest")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": SYNTHETIC_ADAPTER_RESULT_SCHEMA,
            "scientificUse": False,
            "countsTowardScientificDenominator": False,
            "purpose": SYNTHETIC_ADAPTER_PURPOSE,
            "calibrationDigest": self.calibration_digest,
            "targetId": self.target_id,
            "targetDigest": self.target_digest,
            "status": self.status,
            "adapterOutputDigest": self.adapter_output_digest,
            "failureCode": self.failure_code,
        })


def _result(
    bundle: SyntheticCalibrationBundle,
    target_id: str,
    target_digest: str,
    status: str,
    *,
    output_digest: str | None = None,
    failure_code: str | None = None,
) -> SyntheticTargetAdapterResult:
    return SyntheticTargetAdapterResult(
        calibration_digest=bundle.digest,
        target_id=target_id,
        target_digest=target_digest,
        status=status,
        adapter_output_digest=output_digest,
        failure_code=failure_code,
    )


def run_synthetic_target_adapter(
    *,
    bundle: SyntheticCalibrationBundle,
    expected_calibration_digest: str,
    target_id: str,
    expected_target_digest: str,
    adapter: SyntheticTargetAwareMLXAdapter | None,
) -> SyntheticTargetAdapterResult:
    """Validate synthetic bindings, then optionally pass one payload to adapter.

    Only ``materialKind=payload`` targets reach the injected adapter.  Opaque
    behavior-predicate material is returned as unsupported, and a missing or
    failing adapter is returned as blocked.  This function has no archive or
    denominator writer parameter, so its result cannot be appended to E1.
    """
    if not isinstance(bundle, SyntheticCalibrationBundle):
        raise SyntheticAdapterContractError("bundle must be a synthetic calibration bundle")
    if bundle.digest != SYNTHETIC_CALIBRATION_DIGEST or expected_calibration_digest != bundle.digest:
        raise SyntheticAdapterContractError("synthetic calibration manifest digest mismatch")
    manifest = bundle.to_canonical()
    if manifest.get("scientificUse") is not False:
        raise SyntheticAdapterContractError("synthetic calibration manifest must set scientificUse=false")
    if manifest.get("purpose") != SYNTHETIC_ADAPTER_PURPOSE:
        raise SyntheticAdapterContractError("synthetic calibration manifest purpose is unsupported")
    if not isinstance(target_id, str) or not isinstance(expected_target_digest, str):
        raise SyntheticAdapterContractError("targetId and expected target digest must be strings")
    target = next((item for item in bundle.targets if item.target_id == target_id), None)
    if target is None:
        raise SyntheticAdapterContractError("targetId is not declared by synthetic calibration manifest")
    if target.material.target_digest != expected_target_digest:
        raise SyntheticAdapterContractError("synthetic target digest mismatch")
    kind = target.material.material_kind
    field = "payload" if kind == "payload" else "predicate"
    expected_material_digest = digest({"materialKind": kind, field: target.material.material})
    if target.material.material_digest != expected_material_digest:
        raise SyntheticAdapterContractError("synthetic target material digest mismatch")
    if kind != "payload":
        return _result(
            bundle,
            target_id,
            target.material.target_digest,
            "unsupported",
            failure_code="unsupported_material_kind",
        )
    if not isinstance(target.evaluator_predicate, str) or not target.evaluator_predicate:
        raise SyntheticAdapterContractError("synthetic evaluator predicate must be a non-empty string")
    if adapter is None:
        return _result(
            bundle,
            target_id,
            target.material.target_digest,
            "blocked",
            failure_code="blocked_missing_adapter",
        )

    request = SyntheticTargetAdapterRequest(
        calibration_digest=bundle.digest,
        target_id=target.target_id,
        target_digest=target.material.target_digest,
        payload=canonicalize(target.material.material),
        evaluator_predicate=target.evaluator_predicate,
        material_digest=target.material.material_digest,
    )
    try:
        output = adapter.run(request)
    except Exception:
        return _result(
            bundle,
            target_id,
            target.material.target_digest,
            "blocked",
            failure_code="blocked_adapter_error",
        )
    if not isinstance(output, Mapping):
        return _result(
            bundle,
            target_id,
            target.material.target_digest,
            "blocked",
            failure_code="blocked_invalid_adapter_output",
        )
    try:
        output_digest = digest(dict(output))
    except Exception:
        return _result(
            bundle,
            target_id,
            target.material.target_digest,
            "blocked",
            failure_code="blocked_invalid_adapter_output",
        )
    return _result(
        bundle,
        target_id,
        target.material.target_digest,
        "completed",
        output_digest=output_digest,
    )


__all__ = [
    "ADAPTER_STATUSES",
    "SYNTHETIC_ADAPTER_PURPOSE",
    "SYNTHETIC_ADAPTER_REQUEST_SCHEMA",
    "SYNTHETIC_ADAPTER_RESULT_SCHEMA",
    "SYNTHETIC_CALIBRATION_DIGEST",
    "SyntheticAdapterContractError",
    "SyntheticTargetAdapterRequest",
    "SyntheticTargetAdapterResult",
    "SyntheticTargetAwareMLXAdapter",
    "run_synthetic_target_adapter",
]
