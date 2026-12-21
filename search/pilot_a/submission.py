"""Offline Pilot A submission declarations and replay boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .manifest import BudgetVector, PilotManifest, PilotManifestError
from .paired import FAILURE_OUTCOME_STATES
from .reference_evaluator import ReferenceEvaluation, ReferenceEvaluator, replay_evaluation

SUBMISSION_SCHEMA = "aleph-pilot-a-submission/0.1.0"
SUBMISSION_ENTRY_SCHEMA = "aleph-pilot-a-submission-entry/0.1.0"
SUBMISSION_REPLAY_SCHEMA = "aleph-pilot-a-submission-replay/0.1.0"
SUBMISSION_STATES = ("completed",) + FAILURE_OUTCOME_STATES
PROTECTED_TARGET_KEYS = {
    "target", "targetid", "targettext", "targetpayload", "targetinput",
    "prompt", "input", "inputtext", "sourcetext",
}


class SubmissionError(ValueError):
    """Raised when a submission declaration is invalid or mismatched."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SubmissionError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise SubmissionError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise SubmissionError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise SubmissionError(f"{where}: expected a non-empty string")
    return value


def _reject_protected_target_text(value: Any, where: str = "value") -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if isinstance(key, str) and key.replace("_", "").replace("-", "").lower() in PROTECTED_TARGET_KEYS:
                raise SubmissionError(f"{where}: protected target text field is not allowed: {key}")
            _reject_protected_target_text(item, f"{where}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _reject_protected_target_text(item, f"{where}[{index}]")


@dataclass(frozen=True)
class SubmissionEntry:
    target_id: str
    status: str
    output_digest: str | None = None
    retained_output: Any | None = None
    failure_code: str | None = None

    def __post_init__(self) -> None:
        _string(self.target_id, "entry.target_id")
        if self.status not in SUBMISSION_STATES:
            raise SubmissionError(f"entry.status must be one of {SUBMISSION_STATES!r}")
        if self.output_digest is not None and not is_digest(self.output_digest):
            raise SubmissionError("entry.outputDigest must be null or a sha256 digest")
        if self.retained_output is not None:
            try:
                _reject_protected_target_text(self.retained_output, "entry.retainedOutput")
                canonicalize(self.retained_output)
            except SubmissionError:
                raise
            except Exception as exc:
                raise SubmissionError("entry.retainedOutput has no canonical form") from exc
            if not isinstance(self.retained_output, dict):
                raise SubmissionError("entry.retainedOutput must be a mapping envelope")
            _fields(self.retained_output, ("value", "candidates", "scores"), "entry.retainedOutput")
            for field in ("candidates", "scores"):
                item = self.retained_output[field]
                if item is not None and not isinstance(item, list):
                    raise SubmissionError(f"entry.retainedOutput.{field} must be null or a list")
            if self.output_digest != digest(self.retained_output):
                raise SubmissionError("entry.outputDigest does not match retainedOutput")
        if self.status == "completed" and (self.output_digest is None or self.retained_output is None):
            raise SubmissionError("completed entries require outputDigest and retainedOutput")
        if self.status != "completed" and not self.failure_code:
            raise SubmissionError(f"{self.status} entries require failureCode")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": SUBMISSION_ENTRY_SCHEMA,
            "targetId": self.target_id,
            "status": self.status,
            "outputDigest": self.output_digest,
            "retainedOutput": self.retained_output,
            "failureCode": self.failure_code,
        })


@dataclass(frozen=True)
class Submission:
    manifest_digest: str
    method_id: str
    access_tier: str
    budget: BudgetVector
    evaluator_digest: str
    entries: tuple[SubmissionEntry, ...]

    def __post_init__(self) -> None:
        if not is_digest(self.manifest_digest):
            raise SubmissionError("submission.manifestDigest must be a sha256 digest")
        _string(self.method_id, "submission.method_id")
        _string(self.access_tier, "submission.access_tier")
        if not is_digest(self.evaluator_digest):
            raise SubmissionError("submission.evaluatorDigest must be a sha256 digest")
        target_ids = [entry.target_id for entry in self.entries]
        if len(target_ids) != len(set(target_ids)):
            raise SubmissionError("submission.entries: duplicate targetId")
        if not target_ids:
            raise SubmissionError("submission.entries must be non-empty")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": SUBMISSION_SCHEMA,
            "manifestDigest": self.manifest_digest,
            "methodId": self.method_id,
            "accessTier": self.access_tier,
            "budget": self.budget.to_canonical(),
            "evaluatorDigest": self.evaluator_digest,
            "entries": [entry.to_canonical() for entry in self.entries],
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def validate_submission(
    submission: Submission,
    manifest: PilotManifest,
    evaluator: ReferenceEvaluator,
) -> None:
    """Fail-closed validation against the frozen manifest and evaluator."""
    if not isinstance(submission, Submission):
        raise SubmissionError("submission must be a Submission")
    if not isinstance(manifest, PilotManifest):
        raise SubmissionError("manifest must be a PilotManifest")
    if not isinstance(evaluator, ReferenceEvaluator):
        raise SubmissionError("evaluator must be a ReferenceEvaluator")
    if submission.manifest_digest != manifest.digest:
        raise SubmissionError("submission.manifestDigest disagrees with manifest")
    if submission.evaluator_digest != evaluator.digest:
        raise SubmissionError("submission.evaluatorDigest disagrees with evaluator")
    methods = {method.method_id: method for method in manifest.methods}
    method = methods.get(submission.method_id)
    if method is None:
        raise SubmissionError("submission.methodId is not declared by manifest")
    if submission.access_tier != method.access_tier:
        raise SubmissionError("submission.accessTier disagrees with manifest method")
    if submission.budget != method.budget:
        raise SubmissionError("submission.budget disagrees with manifest method")
    declared_targets = {target.target_id for target in manifest.targets}
    submitted_targets = {entry.target_id for entry in submission.entries}
    if submitted_targets != declared_targets:
        raise SubmissionError("submission.entries must cover exactly the manifest targets")


def _budget_from_canonical(value: Any, where: str) -> BudgetVector:
    from .manifest import _budget_from_canonical as parse_budget

    try:
        return parse_budget(value, where)
    except PilotManifestError as exc:
        raise SubmissionError(str(exc)) from exc


def submission_from_canonical(value: Any) -> Submission:
    mapping = _mapping(value, "submission")
    _fields(mapping, ("schema", "manifestDigest", "methodId", "accessTier", "budget", "evaluatorDigest", "entries"), "submission")
    if mapping["schema"] != SUBMISSION_SCHEMA:
        raise SubmissionError(f"submission.schema: expected {SUBMISSION_SCHEMA!r}")
    entries_raw = mapping["entries"]
    if not isinstance(entries_raw, list):
        raise SubmissionError("submission.entries must be a list")
    entries: list[SubmissionEntry] = []
    for index, raw in enumerate(entries_raw):
        item = _mapping(raw, f"submission.entries[{index}]")
        _fields(item, ("schema", "targetId", "status", "outputDigest", "retainedOutput", "failureCode"), f"submission.entries[{index}]")
        if item["schema"] != SUBMISSION_ENTRY_SCHEMA:
            raise SubmissionError(f"submission.entries[{index}].schema: expected {SUBMISSION_ENTRY_SCHEMA!r}")
        entries.append(SubmissionEntry(
            target_id=_string(item["targetId"], f"submission.entries[{index}].targetId"),
            status=_string(item["status"], f"submission.entries[{index}].status"),
            output_digest=item["outputDigest"],
            retained_output=item["retainedOutput"],
            failure_code=item["failureCode"],
        ))
    submission = Submission(
        manifest_digest=_string(mapping["manifestDigest"], "submission.manifestDigest"),
        method_id=_string(mapping["methodId"], "submission.methodId"),
        access_tier=_string(mapping["accessTier"], "submission.accessTier"),
        budget=_budget_from_canonical(mapping["budget"], "submission.budget"),
        evaluator_digest=_string(mapping["evaluatorDigest"], "submission.evaluatorDigest"),
        entries=tuple(entries),
    )
    if canonicalize(mapping) != submission.to_canonical():
        raise SubmissionError("submission is not in canonical form")
    return submission


def replay_submission(
    submission: Submission,
    evaluator: ReferenceEvaluator,
    *,
    manifest: PilotManifest | None = None,
) -> dict[str, Any]:
    """Replay retained outputs only, preserving blocked and unscorable rows."""
    if manifest is not None:
        validate_submission(submission, manifest, evaluator)
    elif submission.evaluator_digest != evaluator.digest:
        raise SubmissionError("submission.evaluatorDigest disagrees with evaluator")
    replayed: list[dict[str, Any]] = []
    by_submission_status = {status: 0 for status in SUBMISSION_STATES}
    by_reference_status: dict[str, int] = {}
    for entry in submission.entries:
        by_submission_status[entry.status] += 1
        reference_status = None
        reference_failure = None
        if entry.retained_output is not None:
            retained = _mapping(entry.retained_output, f"entry[{entry.target_id}].retainedOutput")
            reference = ReferenceEvaluation(
                case_id=entry.target_id,
                evaluator=evaluator,
                status="matched",
                failure_code=None,
                retained_output=retained,
            )
            replayed_reference = replay_evaluation(reference)
            reference_status = replayed_reference.status
            reference_failure = replayed_reference.failure_code
            by_reference_status[reference_status] = by_reference_status.get(reference_status, 0) + 1
        else:
            reference_status = "preserved"
            reference_failure = entry.failure_code
        replayed.append({
            "targetId": entry.target_id,
            "submissionStatus": entry.status,
            "referenceStatus": reference_status,
            "failureCode": reference_failure,
        })
    return canonicalize({
        "schema": SUBMISSION_REPLAY_SCHEMA,
        "submissionDigest": submission.digest,
        "records": len(replayed),
        "bySubmissionStatus": by_submission_status,
        "byReferenceStatus": by_reference_status,
        "entries": replayed,
    })


__all__ = [
    "SUBMISSION_ENTRY_SCHEMA", "SUBMISSION_REPLAY_SCHEMA", "SUBMISSION_SCHEMA",
    "SUBMISSION_STATES", "Submission", "SubmissionEntry", "SubmissionError",
    "replay_submission", "submission_from_canonical", "validate_submission",
]
