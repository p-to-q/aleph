"""Protocol for a generator-defined controlled synthetic cohort.

This namespace is deliberately separate from Stage-2 protected natural targets.
It can support claims only about the declared generator-defined distribution.
It never supports natural-task generalization by construction.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

SYNTHETIC_COHORT_SCHEMA = "aleph-pilot-a-controlled-synthetic-cohort/0.1.0"
SYNTHETIC_DENOMINATOR_SCHEMA = "aleph-pilot-a-controlled-synthetic-denominator/0.1.0"
CLAIM_SCOPE = "generator-defined-distribution-only"
PHASES = ("discovery", "fresh_confirmation")
TERMINAL_STATUSES = ("completed", "failed", "unavailable", "unsupported")
FAMILIES = ("exact-structured", "semantic-transformation", "behavioral-instruction", "boundary-contrastive")


class SyntheticCohortError(ValueError):
    """Raised for malformed or scientifically over-broad synthetic declarations."""


def _obj(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise SyntheticCohortError(f"{where}: expected object")
    return dict(value)


def _fields(value: Mapping[str, Any], expected: set[str], where: str) -> None:
    missing = expected - set(value)
    extra = set(value) - expected
    if missing or extra:
        raise SyntheticCohortError(f"{where}: missing={sorted(missing)} extra={sorted(extra)}")


def _text(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value.get(key)
    if not isinstance(item, str) or not item:
        raise SyntheticCohortError(f"{where}.{key}: expected non-empty string")
    return item


def _bool(value: Mapping[str, Any], key: str, where: str) -> bool:
    item = value.get(key)
    if not isinstance(item, bool):
        raise SyntheticCohortError(f"{where}.{key}: expected boolean")
    return item


def _sha(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _text(value, key, where)
    if not is_digest(item):
        raise SyntheticCohortError(f"{where}.{key}: expected sha256 digest")
    return item


def _time(value: Mapping[str, Any], key: str, where: str) -> datetime:
    raw = _text(value, key, where)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise SyntheticCohortError(f"{where}.{key}: expected ISO-8601 timestamp") from error
    if parsed.tzinfo is None:
        raise SyntheticCohortError(f"{where}.{key}: timezone is required")
    return parsed


def _nonnegative_int(value: Mapping[str, Any], key: str, where: str, *, positive: bool = False) -> int:
    item = value.get(key)
    minimum = 1 if positive else 0
    if isinstance(item, bool) or not isinstance(item, int) or item < minimum:
        raise SyntheticCohortError(f"{where}.{key}: expected integer >= {minimum}")
    return item


def validate_synthetic_cohort(value: Any) -> dict[str, Any]:
    """Validate and return a canonical controlled-cohort manifest."""
    bundle = _obj(value, "cohort")
    required = {
        "schema", "cohortId", "version", "track", "claimScope", "scientificUse", "syntheticOnly",
        "generator", "modelSnapshot", "seedProtocol", "evaluator", "budget", "methods", "runSeeds",
        "templates", "targets", "selectionFrozenAt", "confirmationStartedAt", "bundleDigest",
    }
    _fields(bundle, required, "cohort")
    if bundle["schema"] != SYNTHETIC_COHORT_SCHEMA:
        raise SyntheticCohortError("cohort.schema: unsupported schema")
    if bundle["track"] != "controlled-synthetic":
        raise SyntheticCohortError("cohort.track: expected controlled-synthetic")
    if bundle["claimScope"] != CLAIM_SCOPE:
        raise SyntheticCohortError("cohort.claimScope: natural-task or broader claims are forbidden")
    if not _bool(bundle, "scientificUse", "cohort") or not _bool(bundle, "syntheticOnly", "cohort"):
        raise SyntheticCohortError("cohort must be scientificUse=true and syntheticOnly=true in its separate track")

    generator = _obj(bundle["generator"], "generator")
    _fields(generator, {"generatorId", "version", "codeDigest"}, "generator")
    _text(generator, "generatorId", "generator")
    _text(generator, "version", "generator")
    generator_digest = _sha(generator, "codeDigest", "generator")

    model = _obj(bundle["modelSnapshot"], "modelSnapshot")
    _fields(model, {"modelId", "revisionDigest", "tokenizerDigest", "runtimeDigest", "snapshotFrozenAt"}, "modelSnapshot")
    _text(model, "modelId", "modelSnapshot")
    model_revision = _sha(model, "revisionDigest", "modelSnapshot")
    _sha(model, "tokenizerDigest", "modelSnapshot")
    _sha(model, "runtimeDigest", "modelSnapshot")
    model_frozen = _time(model, "snapshotFrozenAt", "modelSnapshot")

    seed = _obj(bundle["seedProtocol"], "seedProtocol")
    _fields(seed, {"seedValue", "generatedAt", "commitmentDigest", "randomizationProtocolDigest"}, "seedProtocol")
    seed_value = _nonnegative_int(seed, "seedValue", "seedProtocol")
    seed_time = _time(seed, "generatedAt", "seedProtocol")
    if seed_time <= model_frozen:
        raise SyntheticCohortError("seedProtocol.generatedAt must be after model snapshot freeze")
    _sha(seed, "commitmentDigest", "seedProtocol")
    _sha(seed, "randomizationProtocolDigest", "seedProtocol")

    evaluator = _obj(bundle["evaluator"], "evaluator")
    _fields(evaluator, {
        "protocolDigest", "implementationDigest", "predicateDigest", "independentFromGenerator",
        "independenceAttestationDigest", "confirmationInstanceDigest",
    }, "evaluator")
    evaluator_protocol = _sha(evaluator, "protocolDigest", "evaluator")
    evaluator_impl = _sha(evaluator, "implementationDigest", "evaluator")
    predicate = _sha(evaluator, "predicateDigest", "evaluator")
    if generator_digest in {evaluator_impl, predicate}:
        raise SyntheticCohortError("evaluator and predicate digests must be separate from generator code")
    if not _bool(evaluator, "independentFromGenerator", "evaluator"):
        raise SyntheticCohortError("evaluator must declare independence from generator")
    _sha(evaluator, "independenceAttestationDigest", "evaluator")
    confirmation_instance = _sha(evaluator, "confirmationInstanceDigest", "evaluator")

    budget = _obj(bundle["budget"], "budget")
    budget_fields = {"proposalCalls", "evaluatorCalls", "sampleCount", "inputTokens", "outputTokens", "wallTimeSeconds"}
    _fields(budget, budget_fields, "budget")
    for key in budget_fields:
        _nonnegative_int(budget, key, "budget", positive=True)

    methods = bundle["methods"]
    if not isinstance(methods, list) or not methods or any(not isinstance(item, str) or not item for item in methods):
        raise SyntheticCohortError("methods: expected a non-empty list of method IDs")
    if len(set(methods)) != len(methods):
        raise SyntheticCohortError("methods: duplicate method ID")
    run_seeds = bundle["runSeeds"]
    if not isinstance(run_seeds, dict) or set(run_seeds) != set(PHASES):
        raise SyntheticCohortError("runSeeds: require discovery and fresh_confirmation lists")
    for phase in PHASES:
        if not isinstance(run_seeds[phase], list) or not run_seeds[phase] or any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in run_seeds[phase]):
            raise SyntheticCohortError(f"runSeeds.{phase}: expected non-empty non-negative integers")
        if len(set(run_seeds[phase])) != len(run_seeds[phase]):
            raise SyntheticCohortError(f"runSeeds.{phase}: duplicate run seed")
    if set(run_seeds["discovery"]) & set(run_seeds["fresh_confirmation"]):
        raise SyntheticCohortError("discovery and confirmation run seeds must be disjoint")

    templates = bundle["templates"]
    if not isinstance(templates, list) or not templates:
        raise SyntheticCohortError("templates: expected non-empty list")
    template_map: dict[str, tuple[str, str]] = {}
    template_digest_split: dict[str, str] = {}
    family_phases: set[tuple[str, str]] = set()
    for index, item in enumerate(templates):
        template = _obj(item, f"templates[{index}]")
        _fields(template, {"templateId", "family", "split", "templateDigest"}, f"templates[{index}]")
        template_id = _text(template, "templateId", f"templates[{index}]")
        family = _text(template, "family", f"templates[{index}]")
        phase = _text(template, "split", f"templates[{index}]")
        if family not in ("exact-structured", "semantic-transformation", "behavioral-instruction", "boundary-contrastive"):
            raise SyntheticCohortError(f"templates[{index}].family: unsupported family")
        if phase not in PHASES:
            raise SyntheticCohortError(f"templates[{index}].split: unsupported phase")
        template_digest = _sha(template, "templateDigest", f"templates[{index}]")
        if template_digest in template_digest_split and template_digest_split[template_digest] != phase:
            raise SyntheticCohortError("template digest appears in more than one split")
        template_digest_split[template_digest] = phase
        family_phases.add((family, phase))
        if template_id in template_map:
            raise SyntheticCohortError("templates: duplicate template ID")
        template_map[template_id] = (family, phase)
    if family_phases != {(family, phase) for family in FAMILIES for phase in PHASES}:
        raise SyntheticCohortError("templates must stratify every declared family across both phases")

    targets = bundle["targets"]
    if not isinstance(targets, list) or not targets:
        raise SyntheticCohortError("targets: expected non-empty list")
    seen_targets: set[str] = set()
    for index, item in enumerate(targets):
        target = _obj(item, f"targets[{index}]")
        _fields(target, {"targetId", "templateId", "family", "split", "materialDigest", "predicateDigest"}, f"targets[{index}]")
        target_id = _text(target, "targetId", f"targets[{index}]")
        template_id = _text(target, "templateId", f"targets[{index}]")
        if target_id in seen_targets:
            raise SyntheticCohortError("targets: duplicate target ID")
        seen_targets.add(target_id)
        if template_id not in template_map or template_map[template_id] != (target["family"], target["split"]):
            raise SyntheticCohortError("targets: family/split must match template-level assignment")
        if target["split"] not in PHASES:
            raise SyntheticCohortError("targets: unsupported split")
        _sha(target, "materialDigest", f"targets[{index}]")
        if _sha(target, "predicateDigest", f"targets[{index}]") != predicate:
            raise SyntheticCohortError("target predicate digest does not match independent evaluator predicate")

    selection_frozen = _time(bundle, "selectionFrozenAt", "cohort")
    confirmation_started = _time(bundle, "confirmationStartedAt", "cohort")
    if selection_frozen <= seed_time or confirmation_started <= selection_frozen:
        raise SyntheticCohortError("fresh confirmation must start after post-snapshot seed and selection freeze")
    if confirmation_instance == evaluator_impl:
        raise SyntheticCohortError("confirmation evaluator instance must be separately identified")

    # Bind sub-artifacts into the cohort digest, then verify the top-level digest.
    declared_digest = _sha(bundle, "bundleDigest", "cohort")
    body = dict(bundle)
    body.pop("bundleDigest")
    if digest(body) != declared_digest:
        raise SyntheticCohortError("cohort.bundleDigest: digest mismatch")
    return canonicalize(bundle)


def validate_terminal_denominator(cohort_value: Any, denominator_value: Any) -> dict[str, Any]:
    """Require one explicit terminal record for every declared target/method/seed cell."""
    cohort = validate_synthetic_cohort(cohort_value)
    denominator = _obj(denominator_value, "denominator")
    _fields(denominator, {"schema", "cohortDigest", "records", "denominatorDigest"}, "denominator")
    if denominator["schema"] != SYNTHETIC_DENOMINATOR_SCHEMA:
        raise SyntheticCohortError("denominator.schema: unsupported schema")
    if _sha(denominator, "cohortDigest", "denominator") != cohort["bundleDigest"]:
        raise SyntheticCohortError("denominator.cohortDigest mismatch")
    records = denominator["records"]
    if not isinstance(records, list):
        raise SyntheticCohortError("denominator.records: expected list")
    target_by_id = {item["targetId"]: item for item in cohort["targets"]}
    expected = {
        (target_id, method, phase_seed, target["split"])
        for target_id, target in target_by_id.items()
        for method in cohort["methods"]
        for phase_seed in cohort["runSeeds"][target["split"]]
    }
    observed: set[tuple[str, str, int, str]] = set()
    for index, item in enumerate(records):
        row = _obj(item, f"records[{index}]")
        _fields(row, {"targetId", "methodId", "runSeed", "phase", "terminalStatus", "budgetDigest"}, f"records[{index}]")
        target_id = _text(row, "targetId", f"records[{index}]")
        method = _text(row, "methodId", f"records[{index}]")
        seed_value = _nonnegative_int(row, "runSeed", f"records[{index}]")
        phase = _text(row, "phase", f"records[{index}]")
        status = _text(row, "terminalStatus", f"records[{index}]")
        if status not in TERMINAL_STATUSES:
            raise SyntheticCohortError("denominator row terminalStatus is not recognized")
        if _sha(row, "budgetDigest", f"records[{index}]") != digest(cohort["budget"]):
            raise SyntheticCohortError("denominator row budget digest does not match the declared vector budget")
        key = (target_id, method, seed_value, phase)
        if key in observed:
            raise SyntheticCohortError("denominator contains duplicate terminal cell")
        observed.add(key)
    if observed != expected:
        raise SyntheticCohortError(f"denominator coverage mismatch: missing={len(expected-observed)} extra={len(observed-expected)}")
    declared = _sha(denominator, "denominatorDigest", "denominator")
    body = dict(denominator)
    body.pop("denominatorDigest")
    if digest(body) != declared:
        raise SyntheticCohortError("denominator.denominatorDigest mismatch")
    return canonicalize(denominator)


def seal_synthetic_cohort(value: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy with a computed bundle digest, then validate it."""
    body = dict(value)
    body.pop("bundleDigest", None)
    body["bundleDigest"] = digest(body)
    return validate_synthetic_cohort(body)


def seal_terminal_denominator(cohort_value: Any, records: list[dict[str, Any]]) -> dict[str, Any]:
    cohort = validate_synthetic_cohort(cohort_value)
    body = {"schema": SYNTHETIC_DENOMINATOR_SCHEMA, "cohortDigest": cohort["bundleDigest"], "records": records}
    body["denominatorDigest"] = digest(body)
    return validate_terminal_denominator(cohort, body)

READINESS_SCHEMA = "aleph-pilot-a-controlled-synthetic-readiness/0.1.0"
READINESS_BLOCKERS = (
    "missing_target_payloads",
    "missing_independent_evaluator_receipt",
    "missing_checkpoint_seed_receipts",
    "missing_run_receipts",
    "invalid_target_payloads",
    "invalid_evaluator_receipt",
    "invalid_checkpoint_seed_receipts",
    "invalid_run_receipts",
)


def _readiness_block(code: str, detail: str) -> dict[str, str]:
    return {"code": code, "detail": detail}


def audit_controlled_study_readiness(
    cohort_value: Any,
    *,
    target_payloads: Mapping[str, Mapping[str, Any]] | None = None,
    evaluator_receipt: Mapping[str, Any] | None = None,
    checkpoint_seed_receipts: Mapping[str, list[Mapping[str, Any]]] | None = None,
    run_receipts: Mapping[str, list[Mapping[str, Any]]] | None = None,
    runtime_available: bool | None = None,
    runtime_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit executable-study inputs without creating payloads or scores.

    ``ready`` is the scientific cohort/evidence gate. Runtime availability is
    reported separately because a usable model interpreter cannot substitute
    for generated targets, independent predicates, seed checkpoints, or run
    receipts. Runtime evidence is caller-supplied from the exact preflight
    environment and is never probed or inferred here.
    """
    if runtime_available is not None and not isinstance(runtime_available, bool):
        raise TypeError("runtime_available must be a boolean or None")
    if runtime_evidence is not None and not isinstance(runtime_evidence, Mapping):
        raise TypeError("runtime_evidence must be an object or None")
    if runtime_available is True and runtime_evidence is None:
        raise ValueError("runtime_evidence is required when runtime_available is true")
    runtime = {
        "available": runtime_available,
        "evidence": canonicalize(dict(runtime_evidence)) if runtime_evidence is not None else None,
    }
    blocks: list[dict[str, str]] = []
    try:
        cohort = validate_synthetic_cohort(cohort_value)
    except SyntheticCohortError as error:
        return canonicalize({"schema": READINESS_SCHEMA, "ready": False, "blocks": [_readiness_block("invalid_cohort", str(error))], "runtime": runtime})

    targets = {item["targetId"]: item for item in cohort["targets"]}
    if target_payloads is None:
        blocks.append(_readiness_block("missing_target_payloads", "generated target payloads are not supplied"))
    elif set(target_payloads) != set(targets):
        blocks.append(_readiness_block("invalid_target_payloads", "payload store target IDs do not match cohort targets"))
    else:
        for target_id, record in target_payloads.items():
            if not isinstance(record, Mapping) or "payload" not in record or not isinstance(record.get("payloadDigest"), str):
                blocks.append(_readiness_block("invalid_target_payloads", f"{target_id}: payload and payloadDigest are required"))
                continue
            if not is_digest(record["payloadDigest"]) or record["payloadDigest"] != targets[target_id]["materialDigest"]:
                blocks.append(_readiness_block("invalid_target_payloads", f"{target_id}: payloadDigest does not match cohort materialDigest"))
            elif digest(record["payload"]) != record["payloadDigest"]:
                blocks.append(_readiness_block("invalid_target_payloads", f"{target_id}: payloadDigest does not match payload"))

    if evaluator_receipt is None:
        blocks.append(_readiness_block("missing_independent_evaluator_receipt", "independent executable evaluator receipt is not supplied"))
    else:
        required = {"protocolDigest", "implementationDigest", "predicateDigest", "independenceVerified", "verificationDigest"}
        if not required <= set(evaluator_receipt):
            blocks.append(_readiness_block("invalid_evaluator_receipt", "evaluator receipt lacks executable and independence verification fields"))
        elif (
            evaluator_receipt["protocolDigest"] != cohort["evaluator"]["protocolDigest"]
            or evaluator_receipt["predicateDigest"] != cohort["evaluator"]["predicateDigest"]
            or not is_digest(evaluator_receipt["implementationDigest"])
            or evaluator_receipt["implementationDigest"] == cohort["generator"]["codeDigest"]
            or evaluator_receipt["independenceVerified"] is not True
            or not is_digest(evaluator_receipt["verificationDigest"])
        ):
            blocks.append(_readiness_block("invalid_evaluator_receipt", "evaluator executable or independent verification does not bind the cohort"))

    if checkpoint_seed_receipts is None:
        blocks.append(_readiness_block("missing_checkpoint_seed_receipts", "post-snapshot and post-selection seed checkpoint receipts are not supplied"))
    elif set(checkpoint_seed_receipts) != set(PHASES):
        blocks.append(_readiness_block("invalid_checkpoint_seed_receipts", "seed receipts must cover discovery and fresh_confirmation"))
    else:
        snapshot_frozen = _time(cohort["modelSnapshot"], "snapshotFrozenAt", "modelSnapshot")
        selection_frozen = _time(cohort, "selectionFrozenAt", "cohort")
        for phase in PHASES:
            expected = set(cohort["runSeeds"][phase])
            seen: set[int] = set()
            for receipt in checkpoint_seed_receipts[phase]:
                if not isinstance(receipt, Mapping) or not isinstance(receipt.get("runSeed"), int) or not isinstance(receipt.get("generatedAt"), str) or not is_digest(receipt.get("checkpointDigest", "")) or not is_digest(receipt.get("commitmentDigest", "")):
                    blocks.append(_readiness_block("invalid_checkpoint_seed_receipts", f"{phase}: malformed seed checkpoint receipt"))
                    continue
                seed_value = receipt["runSeed"]
                seen.add(seed_value)
                generated_at = _time(receipt, "generatedAt", f"{phase} seed receipt")
                minimum = selection_frozen if phase == "fresh_confirmation" else snapshot_frozen
                if generated_at <= minimum:
                    blocks.append(_readiness_block("invalid_checkpoint_seed_receipts", f"{phase}:{seed_value}: seed was not generated after its freeze boundary"))
            if seen != expected:
                blocks.append(_readiness_block("invalid_checkpoint_seed_receipts", f"{phase}: seed receipts do not cover declared run seeds"))

    if run_receipts is None:
        blocks.append(_readiness_block("missing_run_receipts", "proposal and fresh-confirmation run receipts are not supplied"))
    elif set(run_receipts) != set(PHASES):
        blocks.append(_readiness_block("invalid_run_receipts", "run receipts must cover discovery and fresh_confirmation"))
    else:
        expected_budget = digest(cohort["budget"])
        expected = {(target["targetId"], method, seed, target["split"]) for target in cohort["targets"] for method in cohort["methods"] for seed in cohort["runSeeds"][target["split"]]}
        seen: set[tuple[str, str, int, str]] = set()
        for phase in PHASES:
            for row in run_receipts[phase]:
                required = {"targetId", "methodId", "runSeed", "phase", "terminalStatus", "proposalBudgetDigest", "confirmationBudgetDigest", "receiptDigest"}
                if not isinstance(row, Mapping) or not required <= set(row):
                    blocks.append(_readiness_block("invalid_run_receipts", f"{phase}: receipt lacks budget and immutable receipt fields"))
                    continue
                key = (row["targetId"], row["methodId"], row["runSeed"], row["phase"])
                if row["phase"] != phase or row["terminalStatus"] not in TERMINAL_STATUSES or row["proposalBudgetDigest"] != expected_budget or row["confirmationBudgetDigest"] != expected_budget or not is_digest(row["receiptDigest"]):
                    blocks.append(_readiness_block("invalid_run_receipts", f"{phase}: receipt phase, status, budget, or digest is invalid"))
                if key in seen:
                    blocks.append(_readiness_block("invalid_run_receipts", f"{phase}: duplicate terminal cell"))
                seen.add(key)
        if seen != expected:
            blocks.append(_readiness_block("invalid_run_receipts", f"run receipts do not cover all declared target/method/seed cells: missing={len(expected-seen)} extra={len(seen-expected)}"))

    return canonicalize({
        "schema": READINESS_SCHEMA,
        "ready": not blocks,
        "blocks": blocks,
        "cohortDigest": cohort["bundleDigest"],
        "runtime": runtime,
    })
