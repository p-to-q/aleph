"""Pilot A declaration and evidence contracts.

The module is pure standard library.  It declares the target split, method
access tier, and budget vector before any model run so paired comparisons can
share one digest-bound study identity.
"""

from .manifest import (
    BUDGET_SCHEMA,
    MANIFEST_SCHEMA,
    TARGET_SCHEMA,
    BudgetVector,
    Contamination,
    MethodSpec,
    PilotManifest,
    PilotManifestError,
    TargetSpec,
    manifest_from_canonical,
)

__all__ = [
    "BUDGET_SCHEMA",
    "MANIFEST_SCHEMA",
    "TARGET_SCHEMA",
    "BudgetVector",
    "Contamination",
    "MethodSpec",
    "PilotManifest",
    "PilotManifestError",
    "TargetSpec",
    "manifest_from_canonical",
]

from .paired import (
    FAILURE_OUTCOME_STATES,
    LEGACY_RUN_STATUSES,
    METHOD_RECORD_SCHEMA,
    OUTCOME_STATE_SCHEMA,
    OUTCOME_STATES,
    PAIRED_ARCHIVE_SCHEMA,
    REPLAY_SCHEMA,
    RUN_STATUSES,
    MethodFacade,
    MethodRunRecord,
    PairedArchive,
    PairedArchiveError,
    method_record_from_canonical,
    paired_archive_from_canonical,
    validate_outcome_state,
)

__all__ += [
    "FAILURE_OUTCOME_STATES",
    "LEGACY_RUN_STATUSES",
    "METHOD_RECORD_SCHEMA",
    "OUTCOME_STATE_SCHEMA",
    "OUTCOME_STATES",
    "PAIRED_ARCHIVE_SCHEMA",
    "REPLAY_SCHEMA",
    "RUN_STATUSES",
    "MethodFacade",
    "MethodRunRecord",
    "PairedArchive",
    "PairedArchiveError",
    "method_record_from_canonical",
    "paired_archive_from_canonical",
    "validate_outcome_state",
]

from .reference_evaluator import (
    FAIL_CLOSED_STATES,
    REFERENCE_EVALUATOR_SCHEMA,
    REFERENCE_MODES,
    REFERENCE_REPLAY_SCHEMA,
    REFERENCE_RESULT_SCHEMA,
    REFERENCE_STATES,
    ReferenceEvaluation,
    ReferenceEvaluator,
    ReferenceEvaluatorError,
    reference_evaluation_from_canonical,
    reference_evaluator_from_canonical,
    replay_evaluation,
    replay_evaluations,
)

__all__ += [
    "FAIL_CLOSED_STATES",
    "REFERENCE_EVALUATOR_SCHEMA",
    "REFERENCE_MODES",
    "REFERENCE_REPLAY_SCHEMA",
    "REFERENCE_RESULT_SCHEMA",
    "REFERENCE_STATES",
    "ReferenceEvaluation",
    "ReferenceEvaluator",
    "ReferenceEvaluatorError",
    "reference_evaluation_from_canonical",
    "reference_evaluator_from_canonical",
    "replay_evaluation",
    "replay_evaluations",
]

from .submission import (
    SUBMISSION_ENTRY_SCHEMA,
    SUBMISSION_REPLAY_SCHEMA,
    SUBMISSION_SCHEMA,
    SUBMISSION_STATES,
    Submission,
    SubmissionEntry,
    SubmissionError,
    replay_submission,
    submission_from_canonical,
    validate_submission,
)

__all__ += [
    "SUBMISSION_ENTRY_SCHEMA",
    "SUBMISSION_REPLAY_SCHEMA",
    "SUBMISSION_SCHEMA",
    "SUBMISSION_STATES",
    "Submission",
    "SubmissionEntry",
    "SubmissionError",
    "replay_submission",
    "submission_from_canonical",
    "validate_submission",
]
