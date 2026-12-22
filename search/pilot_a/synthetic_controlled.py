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
