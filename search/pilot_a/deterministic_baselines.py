"""Deterministic, model-free Pilot A baseline adapters.

These adapters are protocol fixtures for the first offline pilot.  They create
opaque candidate coordinates from declared target digests, account for a
``ResourceLedger`` reservation, and emit the same request/receipt artifacts as
future model-backed adapters.  They make no model or network calls.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest
from search.engine.ledger import Reservation, ResourceLedger

from .baselines import (
    BaselineError,
    BaselineFacade,
    BaselineReceipt,
    BaselineRequest,
    BudgetUsage,
)


DETERMINISTIC_RUN_SCHEMA = "aleph-pilot-a-deterministic-baseline-run/0.1.0"


@dataclass(frozen=True)
class DeterministicBaselineRun:
    adapter_id: str
    baseline_kind: str
    candidate: str | None
    request: BaselineRequest
    receipt: BaselineReceipt

    def __post_init__(self) -> None:
        if not self.adapter_id or not self.baseline_kind:
            raise BaselineError("deterministic run identity must be non-empty")
        self.receipt.validate_request(self.request)
        if self.receipt.status == "completed" and not self.candidate:
            raise BaselineError("completed deterministic runs require a candidate")
        if self.receipt.status != "completed" and self.candidate is not None:
            raise BaselineError("non-completed deterministic runs cannot carry a candidate")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": DETERMINISTIC_RUN_SCHEMA,
            "adapterId": self.adapter_id,
            "baselineKind": self.baseline_kind,
            "candidate": self.candidate,
            "request": self.request.to_canonical(),
            "receipt": self.receipt.to_canonical(),
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


class DeterministicBaselineAdapter:
    """Base class for a no-model candidate generator."""

    baseline_kind: str

    def candidate_for(self, *, target_digest: str, seed: str) -> str:
        raise NotImplementedError

    def run(
        self,
        facade: BaselineFacade,
        target_id: str,
        seed: str,
        *,
        ledger: ResourceLedger,
        available: bool = True,
        reservation_id: str | None = None,
    ) -> DeterministicBaselineRun:
        if facade.baseline_kind != self.baseline_kind:
            raise BaselineError("facade baseline kind does not match deterministic adapter")
        target = next((item for item in facade.manifest.targets if item.target_id == target_id), None)
        if target is None:
            raise BaselineError(f"unknown targetId: {target_id!r}")
        phase = {
            "development": "discovery",
            "confirmation": "confirmation",
            "held_out": "held_out",
        }[target.split]
        if reservation_id is None:
            reservation_id = digest({
                "adapter": facade.method.adapter_id,
                "kind": self.baseline_kind,
                "target": target_id,
                "seed": seed,
            })
        ledger.reserve(Reservation(
            reservation_id=reservation_id,
            account="W_search",
            stage=phase,
            event_id=f"pilot-a:{self.baseline_kind}:{target_id}:{seed}",
            limits={"budget": facade.method.budget.to_canonical(), "deterministic": True},
        ))
        request = facade.request(
            target_id,
            seed,
            request_payload={
                "baselineKind": self.baseline_kind,
                "targetDigest": target.target_digest,
                "seed": seed,
                "deterministic": True,
            },
            ledger=ledger,
            reservation_id=reservation_id,
            phase=phase,
        )
        if not available:
            ledger.settle(reservation_id, "failed")
            receipt = facade.receipt(
                request,
                status="blocked",
                usage=BudgetUsage(),
                ledger=ledger,
                failure_code="blocked_no_model",
                failure_detail_payload={"adapter": facade.method.adapter_id, "reason": "fixture unavailable"},
            )
            return DeterministicBaselineRun(facade.method.adapter_id, self.baseline_kind, None, request, receipt)

        candidate = self.candidate_for(target_digest=target.target_digest, seed=seed)
        ledger.settle(reservation_id, "committed")
        receipt = facade.receipt(
            request,
            status="completed",
            usage=BudgetUsage(),
            ledger=ledger,
            output_payload={"candidate": candidate, "deterministic": True},
        )
        return DeterministicBaselineRun(facade.method.adapter_id, self.baseline_kind, candidate, request, receipt)


@dataclass(frozen=True)
class FixtureAdapter:
    """Request-level adapter that executes a declared fixture against a ledger.

    ``DeterministicBaselineAdapter.run`` remains the convenience orchestration
    API that creates a request from a facade.  This adapter is the protocol
    boundary for callers that already hold a ``BaselineRequest``: the caller
    owns reservation creation, while this object settles it and returns the
    same receipt schema.
    """

    facade: BaselineFacade
    ledger: ResourceLedger
    generator: DeterministicBaselineAdapter
    available: bool = True

    def __post_init__(self) -> None:
        if self.facade.baseline_kind != self.generator.baseline_kind:
            raise BaselineError("facade baseline kind does not match fixture adapter")

    @property
    def adapter_id(self) -> str:
        return self.facade.method.adapter_id

    def run(self, request: BaselineRequest) -> BaselineReceipt:
        if request.baseline_kind != self.generator.baseline_kind:
            raise BaselineError("request baseline kind does not match fixture adapter")
        target = next((item for item in self.facade.manifest.targets if item.target_id == request.target_id), None)
        if target is None:
            raise BaselineError(f"unknown targetId: {request.target_id!r}")
        self.ledger.require_open(request.reservation_id)
        if not self.available:
            self.ledger.settle(request.reservation_id, "failed")
            return self.facade.receipt(
                request,
                status="blocked",
                usage=BudgetUsage(),
                ledger=self.ledger,
                failure_code="blocked_no_model",
                failure_detail_payload={"adapter": self.adapter_id, "reason": "fixture unavailable"},
            )
        candidate = self.generator.candidate_for(target_digest=target.target_digest, seed=request.seed)
        self.ledger.settle(request.reservation_id, "committed")
        return self.facade.receipt(
            request,
            status="completed",
            usage=BudgetUsage(),
            ledger=self.ledger,
            output_payload={"candidate": candidate, "deterministic": True},
        )


class ExplicitReconstructionAdapter(DeterministicBaselineAdapter):
    baseline_kind = "explicit_reconstruction"

    def candidate_for(self, *, target_digest: str, seed: str) -> str:
        return f"reconstruct:{target_digest[7:23]}"


class GenericInstructionAdapter(DeterministicBaselineAdapter):
    baseline_kind = "generic_instruction"

    def candidate_for(self, *, target_digest: str, seed: str) -> str:
        return "follow the target-specific instruction"


class RandomControlAdapter(DeterministicBaselineAdapter):
    baseline_kind = "random_control"

    def candidate_for(self, *, target_digest: str, seed: str) -> str:
        token = digest({"seed": seed})[7:23]
        return f"random-control:{token}"


def deterministic_baseline_adapters() -> tuple[DeterministicBaselineAdapter, ...]:
    return (ExplicitReconstructionAdapter(), GenericInstructionAdapter(), RandomControlAdapter())


__all__ = [
    "DETERMINISTIC_RUN_SCHEMA",
    "DeterministicBaselineAdapter",
    "DeterministicBaselineRun",
    "FixtureAdapter",
    "ExplicitReconstructionAdapter",
    "GenericInstructionAdapter",
    "RandomControlAdapter",
    "deterministic_baseline_adapters",
]
