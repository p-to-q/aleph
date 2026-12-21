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
