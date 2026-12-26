"""Strict Pilot A manifest for cross-method, cross-model comparisons.

The manifest is a declaration, not a result.  It freezes the target split,
contamination ledger, access tier, and comparable budget caps before any
candidate search or confirmation begins.  It deliberately stores target
identities as digests rather than target text, so a public manifest can be
checked without becoming a target-leakage channel.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

MANIFEST_SCHEMA = "aleph-pilot-a-manifest/0.1.0"
MANIFEST_SCHEMA_V2 = "aleph-pilot-a-manifest/0.2.0"
TARGET_SCHEMA = "aleph-pilot-a-target/0.1.0"
BUDGET_SCHEMA = "aleph-pilot-a-budget/0.1.0"

SPLITS = ("development", "confirmation", "held_out")
SOURCE_KINDS = ("canonical", "paraphrase", "novel", "synthetic", "control")
CONTAMINATION_STATUSES = ("unassessed", "screened_clean", "screened_risk", "excluded")
ACCESS_TIERS = ("black_box", "white_box", "oracle_finite", "human")
BASELINE_ROLES = ("aleph", "closest_white_box", "raw_coordinate", "black_box", "control", "oracle")


class PilotManifestError(ValueError):
    """Raised when a Pilot A declaration violates its strict contract."""


def _mapping(value: Any, where: str) -> dict:
    if not isinstance(value, dict):
        raise PilotManifestError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise PilotManifestError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise PilotManifestError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise PilotManifestError(f"{where}.{key}: expected a non-empty string")
    return item


def _enum(value: Mapping[str, Any], key: str, where: str, choices: tuple[str, ...]) -> str:
    item = _string(value, key, where)
    if item not in choices:
        raise PilotManifestError(f"{where}.{key}: expected one of {choices!r}, got {item!r}")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise PilotManifestError(f"{where}.{key}: expected a sha256:<64 hex> digest")
    return item


def _integer(value: Mapping[str, Any], key: str, where: str) -> int:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, int) or item < 0:
        raise PilotManifestError(f"{where}.{key}: expected a non-negative integer")
    return item


def _list(value: Mapping[str, Any], key: str, where: str) -> list:
    item = value[key]
    if not isinstance(item, list) or not item:
        raise PilotManifestError(f"{where}.{key}: expected a non-empty list")
    return item


@dataclass(frozen=True)
class BudgetVector:
    """Declared caps used to match methods at one access tier.

    The fields stay separate.  They are not summed into a scalar because a
    white-box logit call and a black-box API call do not have interchangeable
    costs.  ``humanMinutes`` is only meaningful for the human access tier.
    """

    proposal_calls: int
    evaluation_calls: int
    decoder_samples: int
    decoder_input_tokens: int
    decoder_output_tokens: int
    wall_clock_seconds: int
    human_minutes: int

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": BUDGET_SCHEMA,
            "proposalCalls": self.proposal_calls,
            "evaluationCalls": self.evaluation_calls,
            "decoderSamples": self.decoder_samples,
            "decoderInputTokens": self.decoder_input_tokens,
            "decoderOutputTokens": self.decoder_output_tokens,
            "wallClockSeconds": self.wall_clock_seconds,
            "humanMinutes": self.human_minutes,
        }


@dataclass(frozen=True)
class Contamination:
    status: str
    screen_version: str
    evidence_digest: str | None

    def to_canonical(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "screenVersion": self.screen_version,
            "evidenceDigest": self.evidence_digest,
        }


@dataclass(frozen=True)
class TargetSpec:
    target_id: str
    target_digest: str
    split: str
    source_kind: str
    stratum: str
    contamination: Contamination

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": TARGET_SCHEMA,
            "targetId": self.target_id,
            "targetDigest": self.target_digest,
            "split": self.split,
            "sourceKind": self.source_kind,
            "stratum": self.stratum,
            "contamination": self.contamination.to_canonical(),
        }


@dataclass(frozen=True)
class MethodSpec:
    method_id: str
    adapter_id: str
    code_revision: str
    access_tier: str
    baseline_role: str
    budget: BudgetVector
    config_digest: str

    def to_canonical(self) -> dict[str, Any]:
        return {
            "methodId": self.method_id,
            "adapterId": self.adapter_id,
            "codeRevision": self.code_revision,
            "accessTier": self.access_tier,
            "baselineRole": self.baseline_role,
            "budget": self.budget.to_canonical(),
            "configDigest": self.config_digest,
        }


@dataclass(frozen=True)
class PilotManifest:
    study_id: str
    version: str
    created_at: str
    model_id: str
    model_revision: str
    tokenizer_digest: str
    runtime_digest: str
    target_set_id: str
    confirmation_protocol: str
    contamination_ledger_version: str
    targets: tuple[TargetSpec, ...]
    methods: tuple[MethodSpec, ...]
    # ``schema_version`` keeps historical 0.1 manifests byte-for-byte
    # replayable.  The target-set digest is an external artifact identity and
    # is therefore only emitted by the explicit 0.2 schema.
    schema_version: str = MANIFEST_SCHEMA
    target_set_digest: str | None = None

    def __post_init__(self) -> None:
        if self.schema_version not in (MANIFEST_SCHEMA, MANIFEST_SCHEMA_V2):
            raise PilotManifestError(f"manifest.schema: unsupported schema {self.schema_version!r}")
        if self.schema_version == MANIFEST_SCHEMA_V2:
            if self.target_set_digest is None or not is_digest(self.target_set_digest):
                raise PilotManifestError("manifest.targetSetDigest: expected a sha256:<64 hex> digest")
        elif self.target_set_digest is not None:
            raise PilotManifestError("manifest.targetSetDigest is only valid for schema 0.2.0")

    def to_canonical(self) -> dict[str, Any]:
        value = {
            "schema": self.schema_version,
            "studyId": self.study_id,
            "version": self.version,
            "createdAt": self.created_at,
            "model": {
                "id": self.model_id,
                "revision": self.model_revision,
                "tokenizerDigest": self.tokenizer_digest,
                "runtimeDigest": self.runtime_digest,
            },
            "targetSetId": self.target_set_id,
            "confirmationProtocol": self.confirmation_protocol,
            "contaminationLedgerVersion": self.contamination_ledger_version,
            "targets": [target.to_canonical() for target in self.targets],
            "methods": [method.to_canonical() for method in self.methods],
        }
        if self.schema_version == MANIFEST_SCHEMA_V2:
            value["targetSetDigest"] = self.target_set_digest
        return value

    @property
    def digest(self) -> str:
        """Digest of the declaration, excluding any self-referential field."""
        return digest(self.to_canonical())

    @property
    def split_counts(self) -> dict[str, int]:
        counts = {split: 0 for split in SPLITS}
        for target in self.targets:
            counts[target.split] += 1
        return counts


def _budget_from_canonical(value: Any, where: str) -> BudgetVector:
    mapping = _mapping(value, where)
    required = (
        "schema",
        "proposalCalls",
        "evaluationCalls",
        "decoderSamples",
        "decoderInputTokens",
        "decoderOutputTokens",
        "wallClockSeconds",
        "humanMinutes",
    )
    _fields(mapping, required, where)
    if mapping["schema"] != BUDGET_SCHEMA:
        raise PilotManifestError(f"{where}.schema: expected {BUDGET_SCHEMA!r}")
    return BudgetVector(
        proposal_calls=_integer(mapping, "proposalCalls", where),
        evaluation_calls=_integer(mapping, "evaluationCalls", where),
        decoder_samples=_integer(mapping, "decoderSamples", where),
        decoder_input_tokens=_integer(mapping, "decoderInputTokens", where),
        decoder_output_tokens=_integer(mapping, "decoderOutputTokens", where),
        wall_clock_seconds=_integer(mapping, "wallClockSeconds", where),
        human_minutes=_integer(mapping, "humanMinutes", where),
    )


def _contamination_from_canonical(value: Any, where: str) -> Contamination:
    mapping = _mapping(value, where)
    required = ("status", "screenVersion", "evidenceDigest")
    _fields(mapping, required, where)
    status = _enum(mapping, "status", where, CONTAMINATION_STATUSES)
    evidence = mapping["evidenceDigest"]
    if evidence is not None and (not isinstance(evidence, str) or not is_digest(evidence)):
        raise PilotManifestError(f"{where}.evidenceDigest: expected null or sha256:<64 hex>")
    return Contamination(status, _string(mapping, "screenVersion", where), evidence)


def _target_from_canonical(value: Any, position: int) -> TargetSpec:
    where = f"targets[{position}]"
    mapping = _mapping(value, where)
    required = (
        "schema",
        "targetId",
        "targetDigest",
        "split",
        "sourceKind",
        "stratum",
        "contamination",
    )
    _fields(mapping, required, where)
    if mapping["schema"] != TARGET_SCHEMA:
        raise PilotManifestError(f"{where}.schema: expected {TARGET_SCHEMA!r}")
    return TargetSpec(
        target_id=_string(mapping, "targetId", where),
        target_digest=_digest(mapping, "targetDigest", where),
        split=_enum(mapping, "split", where, SPLITS),
        source_kind=_enum(mapping, "sourceKind", where, SOURCE_KINDS),
        stratum=_string(mapping, "stratum", where),
        contamination=_contamination_from_canonical(mapping["contamination"], f"{where}.contamination"),
    )


def _method_from_canonical(value: Any, position: int) -> MethodSpec:
    where = f"methods[{position}]"
    mapping = _mapping(value, where)
    required = (
        "methodId",
        "adapterId",
        "codeRevision",
        "accessTier",
        "baselineRole",
        "budget",
        "configDigest",
    )
    _fields(mapping, required, where)
    return MethodSpec(
        method_id=_string(mapping, "methodId", where),
        adapter_id=_string(mapping, "adapterId", where),
        code_revision=_string(mapping, "codeRevision", where),
        access_tier=_enum(mapping, "accessTier", where, ACCESS_TIERS),
        baseline_role=_enum(mapping, "baselineRole", where, BASELINE_ROLES),
        budget=_budget_from_canonical(mapping["budget"], f"{where}.budget"),
        config_digest=_digest(mapping, "configDigest", where),
    )


def manifest_from_canonical(value: Any) -> PilotManifest:
    """Strictly parse and validate a Pilot A declaration."""
    mapping = _mapping(value, "manifest")
    schema = _string(mapping, "schema", "manifest")
    if schema not in (MANIFEST_SCHEMA, MANIFEST_SCHEMA_V2):
        raise PilotManifestError(
            f"manifest.schema: expected one of {(MANIFEST_SCHEMA, MANIFEST_SCHEMA_V2)!r}"
        )
    required = (
        "schema",
        "studyId",
        "version",
        "createdAt",
        "model",
        "targetSetId",
        "confirmationProtocol",
        "contaminationLedgerVersion",
        "targets",
        "methods",
    )
    if schema == MANIFEST_SCHEMA_V2:
        required = (*required, "targetSetDigest")
    _fields(mapping, required, "manifest")
    model = _mapping(mapping["model"], "manifest.model")
    _fields(model, ("id", "revision", "tokenizerDigest", "runtimeDigest"), "manifest.model")
    targets_raw = _list(mapping, "targets", "manifest")
    methods_raw = _list(mapping, "methods", "manifest")
    targets = tuple(_target_from_canonical(item, i) for i, item in enumerate(targets_raw))
    methods = tuple(_method_from_canonical(item, i) for i, item in enumerate(methods_raw))
    target_ids = [target.target_id for target in targets]
    if len(set(target_ids)) != len(target_ids):
        raise PilotManifestError("manifest.targets: duplicate targetId")
    method_ids = [method.method_id for method in methods]
    if len(set(method_ids)) != len(method_ids):
        raise PilotManifestError("manifest.methods: duplicate methodId")
    if not {target.split for target in targets} >= {"development", "confirmation", "held_out"}:
        raise PilotManifestError("manifest.targets: development, confirmation, and held_out splits are required")
    return PilotManifest(
        study_id=_string(mapping, "studyId", "manifest"),
        version=_string(mapping, "version", "manifest"),
        created_at=_string(mapping, "createdAt", "manifest"),
        model_id=_string(model, "id", "manifest.model"),
        model_revision=_string(model, "revision", "manifest.model"),
        tokenizer_digest=_digest(model, "tokenizerDigest", "manifest.model"),
        runtime_digest=_digest(model, "runtimeDigest", "manifest.model"),
        target_set_id=_string(mapping, "targetSetId", "manifest"),
        confirmation_protocol=_string(mapping, "confirmationProtocol", "manifest"),
        contamination_ledger_version=_string(mapping, "contaminationLedgerVersion", "manifest"),
        targets=targets,
        methods=methods,
        schema_version=schema,
        target_set_digest=_digest(mapping, "targetSetDigest", "manifest") if schema == MANIFEST_SCHEMA_V2 else None,
    )


def canonical_manifest(value: Any) -> dict[str, Any]:
    """Return the canonical strict projection for JSON serialization."""
    return canonicalize(manifest_from_canonical(value).to_canonical())
