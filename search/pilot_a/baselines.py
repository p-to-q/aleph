"""Baseline facade and resource-ledger bindings for Pilot A.

This module freezes comparable baseline requests and terminal receipts without
running any adapter.  It keeps the five minimum baseline families explicit,
matches usage against the manifest's multidimensional budget, and binds every
request/receipt to a ``ResourceLedger`` digest and reservation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Protocol, runtime_checkable

from search.engine.canonical import canonicalize, digest, is_digest
from search.engine.ledger import ResourceLedger

from .manifest import ACCESS_TIERS, SPLITS, BudgetVector, PilotManifest


BASELINE_SCHEMA = "aleph-pilot-a-baseline/0.1.0"
REQUEST_SCHEMA = "aleph-pilot-a-baseline-request/0.2.0"
RECEIPT_SCHEMA = "aleph-pilot-a-baseline-receipt/0.1.0"
USAGE_SCHEMA = "aleph-pilot-a-baseline-usage/0.1.0"
BASELINE_KINDS = (
    "explicit_reconstruction",
    "human_reference",
    "generic_instruction",
    "random_control",
    "audited_search",
)
PHASES = ("discovery", "confirmation", "held_out")
TARGET_VISIBILITIES = ("none", "digest_only", "predicate_only", "target_text")
COPY_POLICIES = ("copy_allowed", "copy_restricted", "no_target_content")
# A request phase is a protocol boundary.  The default policy is deliberately
# fail-closed so a discovery or confirmation run cannot silently read held-out
# targets through a broad caller-provided split list.
PHASE_ALLOWED_SPLITS = {
    "discovery": ("development",),
    "confirmation": ("confirmation",),
    "held_out": ("held_out",),
}


def _validate_visibility_copy_policy(target_visibility: str, copy_policy: str, where: str) -> None:
    """Reject visibility/copy combinations that contradict their names."""
    if target_visibility == "target_text" and copy_policy == "no_target_content":
        raise BaselineError(f"{where}: target_text is incompatible with no_target_content")
RUN_STATUSES = ("completed", "failed", "indeterminate", "blocked")
FAILURE_CODES = (
    "unsupported_access_tier",
    "unsupported_method",
    "unsupported_model",
    "unsupported_budget",
    "blocked_no_model",
    "blocked_missing_dependency",
    "blocked_offline",
    "blocked_permission",
    "adapter_error",
    "indeterminate_timeout",
    "indeterminate_partial",
)


class BaselineError(ValueError):
    """Raised when a baseline request, receipt, or ledger binding is invalid."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BaselineError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise BaselineError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise BaselineError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise BaselineError(f"{where}.{key}: expected a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise BaselineError(f"{where}.{key}: expected sha256:<64 hex> digest")
    return item


def _optional_digest(value: Mapping[str, Any], key: str, where: str) -> str | None:
    item = value[key]
    if item is not None and (not isinstance(item, str) or not is_digest(item)):
        raise BaselineError(f"{where}.{key}: expected null or sha256:<64 hex> digest")
    return item


def _integer(value: Mapping[str, Any], key: str, where: str, *, minimum: int = 0) -> int:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, int) or item < minimum:
        raise BaselineError(f"{where}.{key}: expected an integer >= {minimum}")
    return item


def _enum(value: Mapping[str, Any], key: str, where: str, choices: tuple[str, ...]) -> str:
    item = _string(value, key, where)
    if item not in choices:
        raise BaselineError(f"{where}.{key}: expected one of {choices!r}")
    return item


@dataclass(frozen=True)
class BudgetUsage:
    """Observed multidimensional usage, kept separate by access tier."""

    proposal_calls: int = 0
    evaluation_calls: int = 0
    decoder_samples: int = 0
    decoder_input_tokens: int = 0
    decoder_output_tokens: int = 0
    wall_clock_seconds: int = 0
    human_minutes: int = 0

    def __post_init__(self) -> None:
        for name in (
            "proposal_calls",
            "evaluation_calls",
            "decoder_samples",
            "decoder_input_tokens",
            "decoder_output_tokens",
            "wall_clock_seconds",
            "human_minutes",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise BaselineError(f"usage.{name}: expected a non-negative integer")

    def within(self, budget: BudgetVector) -> bool:
        pairs = (
            (self.proposal_calls, budget.proposal_calls),
            (self.evaluation_calls, budget.evaluation_calls),
            (self.decoder_samples, budget.decoder_samples),
            (self.decoder_input_tokens, budget.decoder_input_tokens),
            (self.decoder_output_tokens, budget.decoder_output_tokens),
            (self.wall_clock_seconds, budget.wall_clock_seconds),
            (self.human_minutes, budget.human_minutes),
        )
        return all(actual <= declared for actual, declared in pairs)

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": USAGE_SCHEMA,
            "proposalCalls": self.proposal_calls,
            "evaluationCalls": self.evaluation_calls,
            "decoderSamples": self.decoder_samples,
            "decoderInputTokens": self.decoder_input_tokens,
            "decoderOutputTokens": self.decoder_output_tokens,
            "wallClockSeconds": self.wall_clock_seconds,
            "humanMinutes": self.human_minutes,
        }


@dataclass(frozen=True)
class BaselineRequest:
    manifest_digest: str
    method_id: str
    baseline_kind: str
    adapter_id: str
    code_revision: str
    config_digest: str
    target_id: str
    model_id: str
    model_revision: str
    seed: str
    access_tier: str
    budget: BudgetVector
    reservation_id: str
    ledger_digest: str
    payload_digest: str
    phase: str = "discovery"
    target_split: str = "development"
    allowed_splits: tuple[str, ...] = ("development",)
    target_visibility: str = "digest_only"
    copy_policy: str = "no_target_content"

    def __post_init__(self) -> None:
        for name in ("manifest_digest", "ledger_digest", "payload_digest", "config_digest"):
            if not is_digest(getattr(self, name)):
                raise BaselineError(f"request.{name}: expected a sha256 digest")
        for name in ("method_id", "adapter_id", "code_revision", "target_id", "model_id", "model_revision", "seed", "access_tier", "reservation_id"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name):
                raise BaselineError(f"request.{name}: expected a non-empty string")
        if self.baseline_kind not in BASELINE_KINDS:
            raise BaselineError(f"request.baseline_kind: expected one of {BASELINE_KINDS!r}")
        if self.phase not in PHASES:
            raise BaselineError(f"request.phase: expected one of {PHASES!r}")
        if self.target_split not in SPLITS:
            raise BaselineError(f"request.target_split: expected one of {SPLITS!r}")
        if isinstance(self.allowed_splits, str) or not isinstance(self.allowed_splits, (tuple, list)):
            raise BaselineError("request.allowed_splits: expected a tuple or list of split names")
        if not self.allowed_splits:
            raise BaselineError("request.allowed_splits: expected a non-empty tuple")
        if len(set(self.allowed_splits)) != len(self.allowed_splits):
            raise BaselineError("request.allowed_splits: duplicate split")
        if any(split not in SPLITS for split in self.allowed_splits):
            raise BaselineError(f"request.allowed_splits: expected values from {SPLITS!r}")
        if self.target_split not in self.allowed_splits:
            raise BaselineError("request.target_split must be included in allowed_splits")
        if set(self.allowed_splits) - set(PHASE_ALLOWED_SPLITS[self.phase]):
            raise BaselineError("request.allowed_splits are not permitted for request.phase")
        if self.target_visibility not in TARGET_VISIBILITIES:
            raise BaselineError(f"request.target_visibility: expected one of {TARGET_VISIBILITIES!r}")
        if self.copy_policy not in COPY_POLICIES:
            raise BaselineError(f"request.copy_policy: expected one of {COPY_POLICIES!r}")
        _validate_visibility_copy_policy(self.target_visibility, self.copy_policy, "request")

    @property
    def request_digest(self) -> str:
        return digest(self.to_canonical(include_id=False))

    def to_canonical(self, *, include_id: bool = True) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": REQUEST_SCHEMA,
            "manifestDigest": self.manifest_digest,
            "methodId": self.method_id,
            "baselineKind": self.baseline_kind,
            "adapterId": self.adapter_id,
            "codeRevision": self.code_revision,
            "configDigest": self.config_digest,
            "targetId": self.target_id,
            "targetSplit": self.target_split,
            "model": {"id": self.model_id, "revision": self.model_revision},
            "seed": self.seed,
            "accessTier": self.access_tier,
            "phase": self.phase,
            "allowedSplits": list(self.allowed_splits),
            "targetVisibility": self.target_visibility,
            "copyPolicy": self.copy_policy,
            "budget": self.budget.to_canonical(),
            "reservationId": self.reservation_id,
            "ledgerDigest": self.ledger_digest,
            "payloadDigest": self.payload_digest,
        }
        if include_id:
            value["requestDigest"] = self.request_digest
        return canonicalize(value)


@dataclass(frozen=True)
class BaselineReceipt:
    request_digest: str
    reservation_id: str
    ledger_digest_before: str
    ledger_digest_after: str
    status: str
    usage: BudgetUsage
    output_digest: str | None = None
    failure_code: str | None = None
    failure_detail_digest: str | None = None

    def __post_init__(self) -> None:
        for name in ("request_digest", "ledger_digest_before", "ledger_digest_after"):
            if not is_digest(getattr(self, name)):
                raise BaselineError(f"receipt.{name}: expected a sha256 digest")
        if not isinstance(self.reservation_id, str) or not self.reservation_id:
            raise BaselineError("receipt.reservation_id: expected a non-empty string")
        if self.status not in RUN_STATUSES:
            raise BaselineError(f"receipt.status: expected one of {RUN_STATUSES!r}")
        if self.output_digest is not None and not is_digest(self.output_digest):
            raise BaselineError("receipt.output_digest: expected null or sha256 digest")
        if self.failure_detail_digest is not None and not is_digest(self.failure_detail_digest):
            raise BaselineError("receipt.failure_detail_digest: expected null or sha256 digest")
        if self.failure_code is not None and self.failure_code not in FAILURE_CODES:
            raise BaselineError(f"receipt.failure_code: expected one of {FAILURE_CODES!r}")
        if self.status == "completed" and self.output_digest is None:
            raise BaselineError("completed receipts require outputDigest")
        if self.status in ("failed", "indeterminate", "blocked") and self.failure_code is None:
            raise BaselineError(f"{self.status} receipts require failureCode")
        if self.status == "completed" and self.failure_code is not None:
            raise BaselineError("completed receipts cannot carry failureCode")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": RECEIPT_SCHEMA,
            "requestDigest": self.request_digest,
            "reservationId": self.reservation_id,
            "ledgerDigestBefore": self.ledger_digest_before,
            "ledgerDigestAfter": self.ledger_digest_after,
            "status": self.status,
            "usage": self.usage.to_canonical(),
            "outputDigest": self.output_digest,
            "failureCode": self.failure_code,
            "failureDetailDigest": self.failure_detail_digest,
        })

    @property
    def receipt_digest(self) -> str:
        return digest(self.to_canonical())

    def validate_request(self, request: BaselineRequest) -> None:
        """Verify that this terminal receipt belongs to one request."""
        if self.request_digest != request.request_digest:
            raise BaselineError("receipt.requestDigest does not match request")
        if self.reservation_id != request.reservation_id:
            raise BaselineError("receipt.reservationId does not match request")
        if self.ledger_digest_before != request.ledger_digest:
            raise BaselineError("receipt.ledgerDigestBefore does not match request")


@runtime_checkable
class BaselineAdapter(Protocol):
    """Minimal adapter boundary for a declared baseline method.

    Implementations may be local, hosted, or fixture-backed.  This protocol
    defines only the request/receipt hand-off and does not perform execution.
    """

    @property
    def adapter_id(self) -> str: ...

    def run(self, request: BaselineRequest) -> BaselineReceipt: ...


@dataclass(frozen=True)
class BaselineFacade:
    """Bind one declared manifest method and baseline family."""

    manifest: PilotManifest
    method_id: str
    baseline_kind: str
    target_visibility: str = "digest_only"
    copy_policy: str = "no_target_content"

    def __post_init__(self) -> None:
        if self.baseline_kind not in BASELINE_KINDS:
            raise BaselineError(f"baseline_kind: expected one of {BASELINE_KINDS!r}")
        if self.target_visibility not in TARGET_VISIBILITIES:
            raise BaselineError(f"target_visibility: expected one of {TARGET_VISIBILITIES!r}")
        if self.copy_policy not in COPY_POLICIES:
            raise BaselineError(f"copy_policy: expected one of {COPY_POLICIES!r}")
        _validate_visibility_copy_policy(self.target_visibility, self.copy_policy, "facade")
        methods = [method for method in self.manifest.methods if method.method_id == self.method_id]
        if len(methods) != 1:
            raise BaselineError(f"unknown or duplicate methodId: {self.method_id!r}")

    @property
    def method(self):
        return next(method for method in self.manifest.methods if method.method_id == self.method_id)

    def request(
        self,
        target_id: str,
        seed: str,
        *,
        request_payload: Mapping[str, Any],
        ledger: ResourceLedger,
        reservation_id: str,
        phase: str = "discovery",
        allowed_splits: tuple[str, ...] | None = None,
        target_visibility: str | None = None,
        copy_policy: str | None = None,
    ) -> BaselineRequest:
        targets = [target for target in self.manifest.targets if target.target_id == target_id]
        if len(targets) != 1:
            raise BaselineError(f"unknown or duplicate targetId: {target_id!r}")
        if not isinstance(request_payload, Mapping):
            raise BaselineError("request_payload must be a mapping")
        if phase not in PHASES:
            raise BaselineError(f"phase: expected one of {PHASES!r}")
        target_split = targets[0].split
        permitted = PHASE_ALLOWED_SPLITS[phase]
        resolved_splits = tuple(permitted if allowed_splits is None else allowed_splits)
        if not resolved_splits:
            raise BaselineError("allowed_splits: expected a non-empty tuple")
        if target_split not in resolved_splits:
            raise BaselineError(f"target {target_id!r} split {target_split!r} is not in allowed_splits")
        if set(resolved_splits) - set(permitted):
            raise BaselineError(f"allowed_splits are not permitted for phase {phase!r}")
        resolved_visibility = self.target_visibility if target_visibility is None else target_visibility
        resolved_copy_policy = self.copy_policy if copy_policy is None else copy_policy
        if resolved_visibility != self.target_visibility:
            raise BaselineError("targetVisibility does not match facade policy")
        if resolved_copy_policy != self.copy_policy:
            raise BaselineError("copyPolicy does not match facade policy")
        try:
            ledger.require_open(reservation_id)
        except Exception as exc:
            raise BaselineError(str(exc)) from exc
        return BaselineRequest(
            manifest_digest=self.manifest.digest,
            method_id=self.method_id,
            baseline_kind=self.baseline_kind,
            adapter_id=self.method.adapter_id,
            code_revision=self.method.code_revision,
            config_digest=self.method.config_digest,
            target_id=target_id,
            model_id=self.manifest.model_id,
            model_revision=self.manifest.model_revision,
            seed=seed,
            access_tier=self.method.access_tier,
            budget=self.method.budget,
            reservation_id=reservation_id,
            ledger_digest=ledger.ledger_digest,
            payload_digest=digest(request_payload),
            phase=phase,
            target_split=target_split,
            allowed_splits=resolved_splits,
            target_visibility=resolved_visibility,
            copy_policy=resolved_copy_policy,
        )

    def receipt(
        self,
        request: BaselineRequest,
        *,
        status: str,
        usage: BudgetUsage,
        ledger: ResourceLedger,
        output_payload: Mapping[str, Any] | None = None,
        failure_code: str | None = None,
        failure_detail_payload: Mapping[str, Any] | None = None,
    ) -> BaselineReceipt:
        if (
            request.method_id != self.method_id
            or request.baseline_kind != self.baseline_kind
            or request.adapter_id != self.method.adapter_id
            or request.code_revision != self.method.code_revision
            or request.config_digest != self.method.config_digest
            or request.manifest_digest != self.manifest.digest
            or request.model_id != self.manifest.model_id
            or request.model_revision != self.manifest.model_revision
            or request.access_tier != self.method.access_tier
            or request.budget != self.method.budget
            or request.target_id not in {target.target_id for target in self.manifest.targets}
            or request.target_visibility != self.target_visibility
            or request.copy_policy != self.copy_policy
        ):
            raise BaselineError("request is not bound to this facade")
        target = next(target for target in self.manifest.targets if target.target_id == request.target_id)
        if request.target_split != target.split:
            raise BaselineError("request targetSplit does not match manifest target")
        if set(request.allowed_splits) - set(PHASE_ALLOWED_SPLITS[request.phase]):
            raise BaselineError("request allowedSplits are not permitted for phase")
        if not usage.within(request.budget):
            raise BaselineError("observed usage exceeds declared budget")
        if output_payload is not None and not isinstance(output_payload, Mapping):
            raise BaselineError("output_payload must be a mapping or None")
        if failure_detail_payload is not None and not isinstance(failure_detail_payload, Mapping):
            raise BaselineError("failure_detail_payload must be a mapping or None")
        outcome = "committed" if status == "completed" else "failed"
        settled = ledger.settled_reservations.get(request.reservation_id)
        if settled != outcome:
            raise BaselineError("ledger reservation is not settled with the required outcome")
        return BaselineReceipt(
            request_digest=request.request_digest,
            reservation_id=request.reservation_id,
            ledger_digest_before=request.ledger_digest,
            ledger_digest_after=ledger.ledger_digest,
            status=status,
            usage=usage,
            output_digest=digest(output_payload) if output_payload is not None else None,
            failure_code=failure_code,
            failure_detail_digest=digest(failure_detail_payload) if failure_detail_payload is not None else None,
        )


def budget_usage_from_canonical(value: Any) -> BudgetUsage:
    mapping = _mapping(value, "usage")
    _fields(mapping, ("schema", "proposalCalls", "evaluationCalls", "decoderSamples", "decoderInputTokens", "decoderOutputTokens", "wallClockSeconds", "humanMinutes"), "usage")
    if mapping["schema"] != USAGE_SCHEMA:
        raise BaselineError(f"usage.schema: expected {USAGE_SCHEMA!r}")
    return BudgetUsage(
        proposal_calls=_integer(mapping, "proposalCalls", "usage"),
        evaluation_calls=_integer(mapping, "evaluationCalls", "usage"),
        decoder_samples=_integer(mapping, "decoderSamples", "usage"),
        decoder_input_tokens=_integer(mapping, "decoderInputTokens", "usage"),
        decoder_output_tokens=_integer(mapping, "decoderOutputTokens", "usage"),
        wall_clock_seconds=_integer(mapping, "wallClockSeconds", "usage"),
        human_minutes=_integer(mapping, "humanMinutes", "usage"),
    )


def baseline_request_from_canonical(value: Any) -> BaselineRequest:
    mapping = _mapping(value, "request")
    _fields(mapping, ("schema", "requestDigest", "manifestDigest", "methodId", "baselineKind", "adapterId", "codeRevision", "configDigest", "targetId", "targetSplit", "model", "seed", "accessTier", "phase", "allowedSplits", "targetVisibility", "copyPolicy", "budget", "reservationId", "ledgerDigest", "payloadDigest"), "request")
    if mapping["schema"] != REQUEST_SCHEMA:
        raise BaselineError(f"request.schema: expected {REQUEST_SCHEMA!r}")
    model = _mapping(mapping["model"], "request.model")
    _fields(model, ("id", "revision"), "request.model")
    from .manifest import _budget_from_canonical

    try:
        budget = _budget_from_canonical(mapping["budget"], "request.budget")
    except Exception as exc:
        raise BaselineError(str(exc)) from exc
    allowed_splits = mapping["allowedSplits"]
    if not isinstance(allowed_splits, list) or not allowed_splits or any(not isinstance(split, str) for split in allowed_splits):
        raise BaselineError("request.allowedSplits: expected a non-empty list of strings")
    request = BaselineRequest(
        manifest_digest=_digest(mapping, "manifestDigest", "request"),
        method_id=_string(mapping, "methodId", "request"),
        baseline_kind=_enum(mapping, "baselineKind", "request", BASELINE_KINDS),
        adapter_id=_string(mapping, "adapterId", "request"),
        code_revision=_string(mapping, "codeRevision", "request"),
        config_digest=_digest(mapping, "configDigest", "request"),
        target_id=_string(mapping, "targetId", "request"),
        target_split=_enum(mapping, "targetSplit", "request", SPLITS),
        model_id=_string(model, "id", "request.model"),
        model_revision=_string(model, "revision", "request.model"),
        seed=_string(mapping, "seed", "request"),
        access_tier=_enum(mapping, "accessTier", "request", ACCESS_TIERS),
        phase=_enum(mapping, "phase", "request", PHASES),
        allowed_splits=tuple(allowed_splits),
        target_visibility=_enum(mapping, "targetVisibility", "request", TARGET_VISIBILITIES),
        copy_policy=_enum(mapping, "copyPolicy", "request", COPY_POLICIES),
        budget=budget,
        reservation_id=_string(mapping, "reservationId", "request"),
        ledger_digest=_digest(mapping, "ledgerDigest", "request"),
        payload_digest=_digest(mapping, "payloadDigest", "request"),
    )
    if mapping["requestDigest"] != request.request_digest:
        raise BaselineError("request.requestDigest does not match canonical request")
    return request


def baseline_receipt_from_canonical(value: Any) -> BaselineReceipt:
    mapping = _mapping(value, "receipt")
    _fields(mapping, ("schema", "requestDigest", "reservationId", "ledgerDigestBefore", "ledgerDigestAfter", "status", "usage", "outputDigest", "failureCode", "failureDetailDigest"), "receipt")
    if mapping["schema"] != RECEIPT_SCHEMA:
        raise BaselineError(f"receipt.schema: expected {RECEIPT_SCHEMA!r}")
    failure_code = mapping["failureCode"]
    if failure_code is not None and (not isinstance(failure_code, str) or failure_code not in FAILURE_CODES):
        raise BaselineError(f"receipt.failureCode: expected null or one of {FAILURE_CODES!r}")
    receipt = BaselineReceipt(
        request_digest=_digest(mapping, "requestDigest", "receipt"),
        reservation_id=_string(mapping, "reservationId", "receipt"),
        ledger_digest_before=_digest(mapping, "ledgerDigestBefore", "receipt"),
        ledger_digest_after=_digest(mapping, "ledgerDigestAfter", "receipt"),
        status=_enum(mapping, "status", "receipt", RUN_STATUSES),
        usage=budget_usage_from_canonical(mapping["usage"]),
        output_digest=_optional_digest(mapping, "outputDigest", "receipt"),
        failure_code=failure_code,
        failure_detail_digest=_optional_digest(mapping, "failureDetailDigest", "receipt"),
    )
    if canonicalize(mapping) != receipt.to_canonical():
        raise BaselineError("receipt is not in canonical form")
    return receipt


__all__ = [
    "BASELINE_KINDS",
    "COPY_POLICIES",
    "BaselineAdapter",
    "BASELINE_SCHEMA",
    "BaselineError",
    "BaselineFacade",
    "BaselineReceipt",
    "BaselineRequest",
    "BudgetUsage",
    "FAILURE_CODES",
    "PHASES",
    "PHASE_ALLOWED_SPLITS",
    "RECEIPT_SCHEMA",
    "REQUEST_SCHEMA",
    "RUN_STATUSES",
    "TARGET_VISIBILITIES",
    "USAGE_SCHEMA",
    "baseline_receipt_from_canonical",
    "baseline_request_from_canonical",
    "budget_usage_from_canonical",
]
