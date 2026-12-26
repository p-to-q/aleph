"""Pilot A declaration and evidence contracts.

The module is pure standard library.  It declares the target split, method
access tier, and budget vector before any model run so paired comparisons can
share one digest-bound study identity.
"""

from .manifest import (
    BUDGET_SCHEMA,
    MANIFEST_SCHEMA,
    MANIFEST_SCHEMA_V2,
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
    "MANIFEST_SCHEMA_V2",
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
from .baselines import (
    BASELINE_KINDS,
    BASELINE_SCHEMA,
    BaselineAdapter,
    BaselineError,
    BaselineFacade,
    BaselineReceipt,
    BaselineRequest,
    BudgetUsage,
    FAILURE_CODES,
    RECEIPT_SCHEMA,
    REQUEST_SCHEMA,
    RUN_STATUSES as BASELINE_RUN_STATUSES,
    USAGE_SCHEMA,
    baseline_receipt_from_canonical,
    baseline_request_from_canonical,
    budget_usage_from_canonical,
)
from .deterministic_baselines import (
    DETERMINISTIC_RUN_SCHEMA,
    DeterministicBaselineAdapter,
    DeterministicBaselineRun,
    FixtureAdapter,
    ExplicitReconstructionAdapter,
    GenericInstructionAdapter,
    RandomControlAdapter,
    deterministic_baseline_adapters,
)
from .target_set import (
    DEFAULT_FAMILY_COUNTS,
    DEFAULT_FAMILY_SPLIT_COUNTS,
    DEFAULT_SPLIT_COUNTS,
    PilotTargetSet,
    TARGET_FAMILIES,
    TARGET_FAMILY_SOURCE_KINDS,
    TARGET_SET_SCHEMA,
    TARGET_SET_VERSION,
    TargetSetError,
    build_target_set,
    canonical_target_set,
    target_set_from_canonical,
    validate_target_set,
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
    "BASELINE_KINDS",
    "BASELINE_SCHEMA",
    "BaselineAdapter",
    "BaselineError",
    "BaselineFacade",
    "BaselineReceipt",
    "BaselineRequest",
    "BudgetUsage",
    "FAILURE_CODES",
    "RECEIPT_SCHEMA",
    "REQUEST_SCHEMA",
    "BASELINE_RUN_STATUSES",
    "USAGE_SCHEMA",
    "baseline_receipt_from_canonical",
    "baseline_request_from_canonical",
    "budget_usage_from_canonical",
    "DETERMINISTIC_RUN_SCHEMA",
    "DeterministicBaselineAdapter",
    "DeterministicBaselineRun",
    "FixtureAdapter",
    "ExplicitReconstructionAdapter",
    "GenericInstructionAdapter",
    "RandomControlAdapter",
    "deterministic_baseline_adapters",
    "DEFAULT_FAMILY_COUNTS",
    "DEFAULT_FAMILY_SPLIT_COUNTS",
    "DEFAULT_SPLIT_COUNTS",
    "PilotTargetSet",
    "TARGET_FAMILIES",
    "TARGET_FAMILY_SOURCE_KINDS",
    "TARGET_SET_SCHEMA",
    "TARGET_SET_VERSION",
    "TargetSetError",
    "build_target_set",
    "canonical_target_set",
    "target_set_from_canonical",
    "validate_target_set",
]

from .synthetic_controlled import (
    CLAIM_SCOPE as SYNTHETIC_CLAIM_SCOPE,
    SYNTHETIC_COHORT_SCHEMA,
    SYNTHETIC_DENOMINATOR_SCHEMA,
    SyntheticCohortError,
    seal_synthetic_cohort,
    seal_terminal_denominator,
    validate_synthetic_cohort,
    validate_terminal_denominator,
    READINESS_SCHEMA,
    READINESS_BLOCKERS,
    audit_controlled_study_readiness,
)

__all__ += [
    "SYNTHETIC_CLAIM_SCOPE",
    "SYNTHETIC_COHORT_SCHEMA",
    "SYNTHETIC_DENOMINATOR_SCHEMA",
    "SyntheticCohortError",
    "seal_synthetic_cohort",
    "seal_terminal_denominator",
    "validate_synthetic_cohort",
    "validate_terminal_denominator",
    "READINESS_SCHEMA",
    "READINESS_BLOCKERS",
    "audit_controlled_study_readiness",
]

from .scientific_promotion_gate import (
    BLOCK_REASON_CODES,
    PROMOTION_GATE_SCHEMA,
    PROMOTION_RESULT_SCHEMA,
    PromotionBlock,
    PromotionGateInput,
    ScientificPromotionGateError,
    ScientificPromotionResult,
    check_scientific_promotion_gate,
)

__all__ += [
    "BLOCK_REASON_CODES",
    "PROMOTION_GATE_SCHEMA",
    "PROMOTION_RESULT_SCHEMA",
    "PromotionBlock",
    "PromotionGateInput",
    "ScientificPromotionGateError",
    "ScientificPromotionResult",
    "check_scientific_promotion_gate",
]

from .archive_coverage import (
    ARCHIVE_COVERAGE_SCHEMA,
    ARCHIVE_COVERAGE_RESULT_SCHEMA,
    ArchiveCoverageError,
    ArchiveCoverageSpec,
    ArchiveCoverageResult,
    archive_coverage_from_canonical,
    check_archive_coverage,
    validate_archive_coverage,
)

__all__ += [
    "ARCHIVE_COVERAGE_SCHEMA",
    "ARCHIVE_COVERAGE_RESULT_SCHEMA",
    "ArchiveCoverageError",
    "ArchiveCoverageSpec",
    "ArchiveCoverageResult",
    "archive_coverage_from_canonical",
    "check_archive_coverage",
    "validate_archive_coverage",
]

from .binary_endpoint_estimator import (
    BINARY_ENDPOINT_SCHEMA,
    BINARY_FAMILY_MAP_SCHEMA,
    BINARY_LINEAGE_ATTESTATION_SCHEMA,
    BINARY_UNCERTAINTY_METHOD,
    BinaryEndpointError,
    BinaryEndpointFamilyMember,
    BinaryEndpointFamilyMap,
    binary_family_map_digest,
    BinaryEndpointPair,
    BinaryEndpointEstimate,
    estimate_binary_endpoint,
    validate_binary_lineage_attestation,
)

__all__ += [
    "BINARY_ENDPOINT_SCHEMA",
    "BINARY_FAMILY_MAP_SCHEMA",
    "BINARY_LINEAGE_ATTESTATION_SCHEMA",
    "BINARY_UNCERTAINTY_METHOD",
    "BinaryEndpointError",
    "BinaryEndpointFamilyMember",
    "BinaryEndpointFamilyMap",
    "binary_family_map_digest",
    "BinaryEndpointPair",
    "BinaryEndpointEstimate",
    "estimate_binary_endpoint",
    "validate_binary_lineage_attestation",
]

from .protected_store import (
    ACCESS_STATUSES,
    PHASES,
    STORE_SPLITS,
    PHASE_RELEASE_SCHEMA,
    PRIVATE_STORE_SCHEMA,
    SELECTION_FREEZE_SCHEMA,
    STORE_ACCESS_SCHEMA,
    ProtectedStoreError,
    PrivateStoreManifest,
    SelectionFreeze,
    StoreAccessReceipt,
    PhaseRelease,
    private_store_from_canonical,
    selection_freeze_from_canonical,
    store_access_from_canonical,
    phase_release_from_canonical,
    validate_phase_access,
)

__all__ += [
    "ACCESS_STATUSES", "PHASES", "STORE_SPLITS", "PHASE_RELEASE_SCHEMA",
    "PRIVATE_STORE_SCHEMA", "SELECTION_FREEZE_SCHEMA", "STORE_ACCESS_SCHEMA",
    "ProtectedStoreError", "PrivateStoreManifest", "SelectionFreeze",
    "StoreAccessReceipt", "PhaseRelease", "private_store_from_canonical",
    "selection_freeze_from_canonical", "store_access_from_canonical",
    "phase_release_from_canonical", "validate_phase_access",
]

from .archive_writer import (
    ARCHIVE_WRITER_SCHEMA,
    ArchiveWriterError,
    ScientificArchiveWriter,
)

__all__ += [
    "ARCHIVE_WRITER_SCHEMA",
    "ArchiveWriterError",
    "ScientificArchiveWriter",
]

from .block_analysis_bindings import (
    BlockAnalysisBindingError,
    validate_archive_aware_block_analysis,
)

__all__ += [
    "BlockAnalysisBindingError",
    "validate_archive_aware_block_analysis",
]

from .stage2_bundle import (
    STAGE2_BUNDLE_SCHEMA,
    STAGE2_TARGET_SCHEMA,
    STAGE2_RIGHTS_SCHEMA,
    STAGE2_CONTAMINATION_SCHEMA,
    STAGE2_FREEZE_SCHEMA,
    STAGE2_DENOMINATOR_SCHEMA,
    STAGE2_FAMILIES,
    STAGE2_SOURCE_KINDS,
    STAGE2_TERMINAL_STATUSES,
    Stage2BundleError,
    Stage2RightsReceipt,
    Stage2ContaminationReceipt,
    Stage2TargetRecord,
    Stage2SplitFreeze,
    Stage2BundleManifest,
    stage2_bundle_from_canonical,
    canonical_stage2_bundle,
    DenominatorValidation,
    validate_failure_inclusive_denominator,
    assert_failure_inclusive_denominator,
)

__all__ += [
    "STAGE2_BUNDLE_SCHEMA", "STAGE2_TARGET_SCHEMA", "STAGE2_RIGHTS_SCHEMA",
    "STAGE2_CONTAMINATION_SCHEMA", "STAGE2_FREEZE_SCHEMA", "STAGE2_DENOMINATOR_SCHEMA",
    "STAGE2_FAMILIES", "STAGE2_SOURCE_KINDS", "STAGE2_TERMINAL_STATUSES",
    "Stage2BundleError", "Stage2RightsReceipt", "Stage2ContaminationReceipt",
    "Stage2TargetRecord", "Stage2SplitFreeze", "Stage2BundleManifest",
    "stage2_bundle_from_canonical", "canonical_stage2_bundle", "DenominatorValidation",
    "validate_failure_inclusive_denominator", "assert_failure_inclusive_denominator",
]

from .controlled_synthetic_generator import (
    STUDY_SCHEMA as CONTROLLED_SYNTHETIC_STUDY_SCHEMA,
    STUDY_ID as CONTROLLED_SYNTHETIC_STUDY_ID,
    generate_study,
    enumerate_prompt_grammar,
    exhaustive_optimum,
    power_sensitivity_plan,
)
from .controlled_synthetic_evaluator import (
    EVALUATOR_SCHEMA as CONTROLLED_SYNTHETIC_EVALUATOR_SCHEMA,
    evaluate_exact,
    evaluate_receipt,
)
from .controlled_synthetic_runner import (
    RUN_SCHEMA as CONTROLLED_SYNTHETIC_RUN_SCHEMA,
    RECEIPT_SCHEMA as CONTROLLED_SYNTHETIC_RECEIPT_SCHEMA,
    build_evaluator_receipt,
    build_seed_receipts,
    run_controlled_study,
    verify_run_replay,
)

__all__ += [
    "CONTROLLED_SYNTHETIC_STUDY_SCHEMA", "CONTROLLED_SYNTHETIC_STUDY_ID",
    "generate_study", "enumerate_prompt_grammar", "exhaustive_optimum", "power_sensitivity_plan",
    "CONTROLLED_SYNTHETIC_EVALUATOR_SCHEMA", "evaluate_exact", "evaluate_receipt",
    "CONTROLLED_SYNTHETIC_RUN_SCHEMA", "CONTROLLED_SYNTHETIC_RECEIPT_SCHEMA",
    "build_evaluator_receipt", "build_seed_receipts", "run_controlled_study", "verify_run_replay",
]

from .stage2_family_map import (
    FAMILY_MAP_SCHEMA,
    Stage2FamilyMapError,
    FamilyMapMember,
    Stage2FamilyMap,
    build_stage2_family_map,
    validate_stage2_family_map,
)

__all__ += [
    "FAMILY_MAP_SCHEMA", "Stage2FamilyMapError", "FamilyMapMember",
    "Stage2FamilyMap", "build_stage2_family_map", "validate_stage2_family_map",
]
