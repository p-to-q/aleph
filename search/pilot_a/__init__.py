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
from .statistics import (
    CELL_SCHEMA,
    POLICY_SCHEMA,
    STATISTICS_SCHEMA,
    CandidateResult,
    CellResult,
    ConfirmationCell,
    ConfirmationError,
    ConfirmationPolicy,
    ConfirmationReceipt,
    evaluate_confirmation,
    receipt_from_canonical,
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
    "CELL_SCHEMA",
    "POLICY_SCHEMA",
    "STATISTICS_SCHEMA",
    "CandidateResult",
    "CellResult",
    "ConfirmationCell",
    "ConfirmationError",
    "ConfirmationPolicy",
    "ConfirmationReceipt",
    "evaluate_confirmation",
    "receipt_from_canonical",
]

from .paired import (
    METHOD_RECORD_SCHEMA,
    PAIRED_ARCHIVE_SCHEMA,
    RUN_STATUSES,
    MethodFacade,
    MethodRunRecord,
    PairedArchive,
    PairedArchiveError,
    method_record_from_canonical,
    paired_archive_from_canonical,
)
from .human_panel import (
    ASSIGNMENT_SCHEMA,
    DIMENSIONS,
    HumanPanelArtifact,
    HumanPanelError,
    ITEM_SCHEMA,
    PANEL_SCHEMA,
    PanelItem,
    PanelRating,
    RATING_SCHEMA,
    RaterAssignment,
    AssignmentItem,
    panel_from_canonical,
)

__all__ += [
    "METHOD_RECORD_SCHEMA",
    "PAIRED_ARCHIVE_SCHEMA",
    "RUN_STATUSES",
    "MethodFacade",
    "MethodRunRecord",
    "PairedArchive",
    "PairedArchiveError",
    "method_record_from_canonical",
    "paired_archive_from_canonical",
    "ASSIGNMENT_SCHEMA",
    "DIMENSIONS",
    "HumanPanelArtifact",
    "HumanPanelError",
    "ITEM_SCHEMA",
    "PANEL_SCHEMA",
    "PanelItem",
    "PanelRating",
    "RATING_SCHEMA",
    "RaterAssignment",
    "AssignmentItem",
    "panel_from_canonical",
]
