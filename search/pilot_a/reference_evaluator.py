"""Offline reference-evaluator contracts for Pilot A golden vectors."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Any, Callable, Mapping, Sequence

from search.engine.canonical import canonicalize, digest, is_digest

REFERENCE_EVALUATOR_SCHEMA = "aleph-pilot-a-reference-evaluator/0.1.0"
REFERENCE_RESULT_SCHEMA = "aleph-pilot-a-reference-result/0.1.0"
REFERENCE_REPLAY_SCHEMA = "aleph-pilot-a-reference-replay/0.1.0"
REFERENCE_MODES = ("exact", "semantic")
REFERENCE_STATES = ("matched", "mismatched", "malformed", "empty", "duplicate", "tie", "unscorable")
FAIL_CLOSED_STATES = ("malformed", "empty", "duplicate", "tie", "unscorable")


class ReferenceEvaluatorError(ValueError):
    """Raised when a reference-evaluator contract is invalid."""


Predicate = Callable[[Any], bool]


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise ReferenceEvaluatorError(f"{where} must be a non-empty string")
    return value


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ReferenceEvaluatorError(f"{where} must be a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise ReferenceEvaluatorError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ReferenceEvaluatorError(f"{where}: missing field(s): {', '.join(missing)}")


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip()) or value == [] or value == {}


@dataclass(frozen=True)
class ReferenceEvaluator:
    """A digest-based exact evaluator or an explicitly injected predicate."""

    evaluator_id: str
    mode: str
    expected_digest: str | None = None
    predicate_ref: str | None = None
    predicate: Predicate | None = None

    def __post_init__(self) -> None:
        _string(self.evaluator_id, "evaluator_id")
        if self.mode not in REFERENCE_MODES:
            raise ReferenceEvaluatorError(f"mode must be one of {REFERENCE_MODES!r}")
        if self.mode == "exact":
            if not is_digest(self.expected_digest):
                raise ReferenceEvaluatorError("exact evaluators require a sha256 expected_digest")
            if self.predicate is not None or self.predicate_ref is not None:
                raise ReferenceEvaluatorError("exact evaluators must not carry a predicate")
        else:
            if not isinstance(self.predicate_ref, str) or not self.predicate_ref:
                raise ReferenceEvaluatorError("semantic evaluators require an opaque predicate_ref")
            if self.expected_digest is not None:
                raise ReferenceEvaluatorError("semantic evaluators must not carry expected_digest")

    @classmethod
    def exact(cls, evaluator_id: str, expected_output: Any) -> "ReferenceEvaluator":
        try:
            expected_digest = digest(expected_output)
        except Exception as exc:
            raise ReferenceEvaluatorError("expected output has no canonical form") from exc
        return cls(evaluator_id=evaluator_id, mode="exact", expected_digest=expected_digest)

    @classmethod
    def semantic(cls, evaluator_id: str, predicate_ref: str, predicate: Predicate) -> "ReferenceEvaluator":
        if not callable(predicate):
            raise ReferenceEvaluatorError("semantic evaluators require an injected callable predicate")
        return cls(evaluator_id=evaluator_id, mode="semantic", predicate_ref=predicate_ref, predicate=predicate)

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": REFERENCE_EVALUATOR_SCHEMA,
            "evaluatorId": self.evaluator_id,
            "mode": self.mode,
            "expectedDigest": self.expected_digest,
            "predicateRef": self.predicate_ref,
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())

    def evaluate(
        self,
        case_id: str,
        output: Any,
        *,
        candidate_outputs: Sequence[Any] | None = None,
        candidate_scores: Sequence[float] | None = None,
    ) -> "ReferenceEvaluation":
        case_id = _string(case_id, "case_id")
        try:
            value = canonicalize(output)
            candidates = None if candidate_outputs is None else [canonicalize(item) for item in candidate_outputs]
            scores = None if candidate_scores is None else [canonicalize(item) for item in candidate_scores]
        except Exception:
            return ReferenceEvaluation(case_id, self, "malformed", "noncanonical_output", None)
        retained = {"value": value, "candidates": candidates, "scores": scores}
        if _is_empty(value):
            return ReferenceEvaluation(case_id, self, "empty", "empty_output", retained)
        if candidates is not None:
            if not candidates:
                return ReferenceEvaluation(case_id, self, "empty", "empty_candidates", retained)
            candidate_digests = [digest(item) for item in candidates]
            if len(candidate_digests) != len(set(candidate_digests)):
                return ReferenceEvaluation(case_id, self, "duplicate", "duplicate_candidates", retained)
            if scores is not None:
                valid_scores = (
                    len(scores) == len(candidates)
                    and all(isinstance(item, (int, float)) and not isinstance(item, bool) and isfinite(float(item)) for item in scores)
                )
                if not valid_scores:
                    return ReferenceEvaluation(case_id, self, "malformed", "invalid_candidate_scores", retained)
                best = max(float(item) for item in scores)
                if sum(float(item) == best for item in scores) > 1:
                    return ReferenceEvaluation(case_id, self, "tie", "tied_candidate_scores", retained)
        if self.mode == "exact":
            status = "matched" if digest(value) == self.expected_digest else "mismatched"
            return ReferenceEvaluation(case_id, self, status, None if status == "matched" else "exact_mismatch", retained)
        if not callable(self.predicate):
            return ReferenceEvaluation(case_id, self, "unscorable", "missing_predicate_adapter", retained)
        try:
            verdict = self.predicate(value)  # type: ignore[misc]
        except Exception:
            return ReferenceEvaluation(case_id, self, "unscorable", "predicate_error", retained)
        if not isinstance(verdict, bool):
            return ReferenceEvaluation(case_id, self, "unscorable", "predicate_non_boolean", retained)
        return ReferenceEvaluation(case_id, self, "matched" if verdict else "mismatched", None if verdict else "semantic_mismatch", retained)


@dataclass(frozen=True)
class ReferenceEvaluation:
    case_id: str
    evaluator: ReferenceEvaluator
    status: str
    failure_code: str | None
    retained_output: Any | None

    def __post_init__(self) -> None:
        _string(self.case_id, "case_id")
        if self.status not in REFERENCE_STATES:
            raise ReferenceEvaluatorError(f"status must be one of {REFERENCE_STATES!r}")
        if self.status in FAIL_CLOSED_STATES and not self.failure_code:
            raise ReferenceEvaluatorError(f"{self.status} results require failure_code")
        if self.status == "matched" and self.failure_code is not None:
            raise ReferenceEvaluatorError("matched results must not carry failure_code")
        if self.retained_output is not None:
            try:
                canonicalize(self.retained_output)
            except Exception as exc:
                raise ReferenceEvaluatorError("retained_output has no canonical form") from exc
            if not isinstance(self.retained_output, dict):
                raise ReferenceEvaluatorError("retained_output must be a mapping envelope")
            _fields(self.retained_output, ("value", "candidates", "scores"), "retained_output")

    @property
    def output_digest(self) -> str | None:
        return None if self.retained_output is None else digest(self.retained_output)

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": REFERENCE_RESULT_SCHEMA,
            "caseId": self.case_id,
            "evaluator": self.evaluator.to_canonical(),
            "status": self.status,
            "outputDigest": self.output_digest,
            "retainedOutput": self.retained_output,
            "failureCode": self.failure_code,
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def replay_evaluation(result: ReferenceEvaluation, *, predicates: Mapping[str, Predicate] | None = None) -> ReferenceEvaluation:
    """Recompute a retained result without model calls or target payloads."""
    if result.retained_output is None:
        return result
    retained = _mapping(result.retained_output, "retainedOutput")
    _fields(retained, ("value", "candidates", "scores"), "retainedOutput")
    predicate = result.evaluator.predicate
    if result.evaluator.mode == "semantic" and predicate is None:
        predicate = (predicates or {}).get(result.evaluator.predicate_ref or "")
    if result.evaluator.mode == "semantic" and not callable(predicate):
        return ReferenceEvaluation(result.case_id, result.evaluator, "unscorable", "missing_predicate_adapter", result.retained_output)
    evaluator = ReferenceEvaluator(
        evaluator_id=result.evaluator.evaluator_id,
        mode=result.evaluator.mode,
        expected_digest=result.evaluator.expected_digest,
        predicate_ref=result.evaluator.predicate_ref,
        predicate=predicate,
    )
    candidates = retained["candidates"]
    scores = retained["scores"]
    if candidates is not None and not isinstance(candidates, list):
        return ReferenceEvaluation(result.case_id, evaluator, "malformed", "retained_candidates_not_list", result.retained_output)
    if scores is not None and not isinstance(scores, list):
        return ReferenceEvaluation(result.case_id, evaluator, "malformed", "retained_scores_not_list", result.retained_output)
    return evaluator.evaluate(result.case_id, retained["value"], candidate_outputs=candidates, candidate_scores=scores)


def reference_evaluator_from_canonical(value: Any, *, predicates: Mapping[str, Predicate] | None = None) -> ReferenceEvaluator:
    mapping = _mapping(value, "evaluator")
    _fields(mapping, ("schema", "evaluatorId", "mode", "expectedDigest", "predicateRef"), "evaluator")
    if mapping["schema"] != REFERENCE_EVALUATOR_SCHEMA:
        raise ReferenceEvaluatorError(f"evaluator.schema: expected {REFERENCE_EVALUATOR_SCHEMA!r}")
    mode = _string(mapping["mode"], "evaluator.mode")
    predicate_ref = mapping["predicateRef"]
    predicate = None
    if mode == "semantic":
        predicate_ref = _string(predicate_ref, "evaluator.predicateRef")
        predicate = (predicates or {}).get(predicate_ref)
    expected_digest = mapping["expectedDigest"]
    if expected_digest is not None and not is_digest(expected_digest):
        raise ReferenceEvaluatorError("evaluator.expectedDigest must be null or a sha256 digest")
    evaluator = ReferenceEvaluator(
        evaluator_id=_string(mapping["evaluatorId"], "evaluator.evaluatorId"),
        mode=mode,
        expected_digest=expected_digest,
        predicate_ref=predicate_ref,
        predicate=predicate,
    )
    if canonicalize(mapping) != evaluator.to_canonical():
        raise ReferenceEvaluatorError("evaluator is not in canonical form")
    return evaluator


def reference_evaluation_from_canonical(value: Any, *, predicates: Mapping[str, Predicate] | None = None) -> ReferenceEvaluation:
    mapping = _mapping(value, "result")
    _fields(mapping, ("schema", "caseId", "evaluator", "status", "outputDigest", "retainedOutput", "failureCode"), "result")
    if mapping["schema"] != REFERENCE_RESULT_SCHEMA:
        raise ReferenceEvaluatorError(f"result.schema: expected {REFERENCE_RESULT_SCHEMA!r}")
    retained = mapping["retainedOutput"]
    output_digest = mapping["outputDigest"]
    if output_digest is not None and not is_digest(output_digest):
        raise ReferenceEvaluatorError("result.outputDigest must be null or a sha256 digest")
    if retained is not None and output_digest != digest(retained):
        raise ReferenceEvaluatorError("result.outputDigest does not match retainedOutput")
    if retained is not None:
        retained_mapping = _mapping(retained, "result.retainedOutput")
        _fields(retained_mapping, ("value", "candidates", "scores"), "result.retainedOutput")
    result = ReferenceEvaluation(
        case_id=_string(mapping["caseId"], "result.caseId"),
        evaluator=reference_evaluator_from_canonical(mapping["evaluator"], predicates=predicates),
        status=_string(mapping["status"], "result.status"),
        failure_code=mapping["failureCode"],
        retained_output=retained,
    )
    if canonicalize(mapping) != result.to_canonical():
        raise ReferenceEvaluatorError("result is not in canonical form")
    return result


def replay_evaluations(results: Sequence[ReferenceEvaluation], *, predicates: Mapping[str, Predicate] | None = None) -> dict[str, Any]:
    replayed = [replay_evaluation(result, predicates=predicates) for result in results]
    counts = {status: 0 for status in REFERENCE_STATES}
    for result in replayed:
        counts[result.status] += 1
    return canonicalize({
        "schema": REFERENCE_REPLAY_SCHEMA,
        "records": len(replayed),
        "byStatus": counts,
        "results": [result.to_canonical() for result in replayed],
    })


__all__ = [
    "FAIL_CLOSED_STATES", "REFERENCE_EVALUATOR_SCHEMA", "REFERENCE_MODES",
    "REFERENCE_REPLAY_SCHEMA", "REFERENCE_RESULT_SCHEMA", "REFERENCE_STATES",
    "ReferenceEvaluation", "ReferenceEvaluator", "ReferenceEvaluatorError",
    "reference_evaluation_from_canonical", "reference_evaluator_from_canonical",
    "replay_evaluation", "replay_evaluations",
]
