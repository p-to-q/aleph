# Pilot A declaration contract

`search.pilot_a.manifest` freezes the cross-method study identity before a
run. It intentionally separates three things that are easy to blur.

- `TargetSpec` records split, source stratum, and a contamination-screen receipt
  without embedding target text in the public declaration.
- `MethodSpec` records access tier, baseline role, code/config identity, and a
  multidimensional `BudgetVector`. Budget fields remain separate and are never
  collapsed into one scalar.
- `PilotManifest.digest` binds the declaration with the repository's canonical
  NFC/JCS-compatible SHA-256 form.

The parser is fail-closed. Unknown fields, missing fields, duplicate IDs,
invalid digests, invalid split/role values, and a missing development,
confirmation, or held-out split are rejected before any search begins.

`search.pilot_a.target_set` provides the frozen metadata-only Pilot A target
set. Its default layout has 40 targets, with 16 development, 8 confirmation,
and 16 held-out targets. Four target families are balanced across the splits
exact reconstruction, structured constraint, behavior/specification, and
boundary/negative control. The public artifact contains only target IDs,
digests, source kinds, split/family metadata, and contamination-screen
receipts. It never stores target text. The checked-in artifact is
`search/pilot_a/target_sets/pilot-a-targets-v0.json`. The constructor-derived
artifact marks contamination as `unassessed` with a null evidence digest. A
`screened_clean` status remains parseable for legacy artifacts, but it is
scientific evidence only when an independent scan receipt is available and
bound.

This is a declaration contract only. It does not certify a result, compare
methods, or imply that the target text is uncontaminated. Those claims require
the archive, confirmation, human-panel, and analysis contracts.

## Simultaneous confirmation

`search.pilot_a.statistics` evaluates a pre-registered candidate-by-constraint
matrix. Every cell carries the same exact sample count and a digest of the
fresh evidence. The family-wise error budget is split by Bonferroni over all
matrix cells, and a conservative Hoeffding interval gives each cell a lower and
upper pass-rate bound.

Candidate outcomes are `confirmed` only when every declared constraint has a
lower bound at or above the threshold. A candidate is `rejected` when any
constraint has an upper bound below the threshold. Incomplete cells and bounds
that straddle the threshold remain `indeterminate`. Missing, duplicate, or
unknown matrix cells are errors, and receipt parsing recomputes all derived
fields before accepting the canonical receipt.

## Human panel artifact

`search.pilot_a.human_panel` freezes the inputs to a human construct-validity
analysis without exposing target or candidate text. Surface items are
target-blind, decoy pairs are balanced, rater IDs are SHA-256 pseudonyms, and
each rater receives an explicit randomized display position. Ratings preserve
ordinal scores or an explicit abstention reason. The artifact keeps the full
item-by-rater matrix needed for inter-rater reliability and declares separate
fit and held-out splits for predictive-validity analysis.

Human-panel artifacts use schema `aleph-pilot-a-human-panel/0.2.0`. The design
also commits to `positionSeedDigest` and `rubricDigest`, so position assignment
and scoring rules can be independently replayed. Version `0.1.0` artifacts are
intentionally rejected because these fields are required in the new contract.

## Baseline facade and resource ledger

`search.pilot_a.baselines` freezes five baseline families
`explicit_reconstruction`, `human_reference`, `generic_instruction`,
`random_control`, and `audited_search`. A request requires an open
`ResourceLedger` reservation and records its pre-call ledger digest. A terminal
receipt records the post-call digest, multidimensional usage, and an explicit
completed, failed, indeterminate, or blocked status. Usage is checked against
the declared `BudgetVector` without collapsing access tiers into one scalar.
Unsupported, blocked, and indeterminate failure codes remain in the archive,
and request/receipt binding is validated by digest and reservation identity.

`run_development_canary` uses failure-only schema
`aleph-pilot-a-live-mlx-binding-failure/0.2.0`. A runner or materialization
failure is recorded as blocked without claiming verified usage. If an engine
bundle passes bundle and measurement replay but exceeds its frozen budget, the
reservation is settled as failed and the failure receipt retains measured
usage and the engine stream digest. This remains a development failure and
does not create a successful binding or scientific result.

The parameterized development adapter uses binding schema
`aleph-pilot-a-parameterized-live-binding/0.2.0` and target-runner result schema
`aleph-pilot-a-target-runner-result/0.2.0`. A completed adapter response must
include canonical `BudgetUsage` and an output `sampleTokenRows` array. Replay
checks that the row count equals `decoderSamples`, sums each row's input and
output token counts, and compares those totals to the bound usage. The binding
also carries the method's declared `BudgetVector`. Usage outside any declared
dimension is recorded as a failed development run with observed usage and a
failure digest, and cannot emit completed sidecars. Development bindings and
their sidecars remain explicitly outside every scientific denominator.
The pinned `Stage1MLXAdapter` emits that accounting at adapter revision
`0.2.0`, retaining `output.samples` and nested `output.usage` for Stage-1
analysis. Replay checks the nested token totals and sample count against the
top-level bound usage when the nested summary is present. Development run
summary and analysis replay also retain blocked, failed, and unsupported
bindings with their runner status and `evaluatorStatus: not_run`. The
owner-authored finite answer key remains independently checkable on these
rows, so `expectedPass` is retained while `modelPass` stays null. Aggregate
oracle reporting separates expected-answer coverage from observed model rows
and does not impute a model outcome for an unrun row. Failure-inclusive run
summaries and analysis artifacts use schemas `0.2.0`. Read-only replay still
accepts completed `0.1.0` run summaries, analyses, bindings, and sidecars.
Those legacy records predate the usage contract and cannot establish the
current multidimensional budget check.

## Archive-aware paired analysis

`search.pilot_a.paired_estimator` checks the block grid, archive records,
observation sidecars, Stage-2 split, and family map before reporting a paired
estimate. Its input metric ID must also be registered to a value carried by the
bound evaluator receipt. The current synthetic calibration sidecar supports
`synthetic-calibration/reliability-v1` and
`synthetic-calibration/prompt-length-tokens-v1`. An arbitrary caller-supplied
metric or an outcome that disagrees with its evaluator receipt is rejected,
even when the caller recomputes the block-analysis digest. New scientific
metrics need a versioned evaluator-receipt field and binding before entering
the public estimator.

`search.pilot_a.binary_endpoint_estimator` is a separate, versioned
failure-inclusive path. Version `0.2.0` accepts only the canonical
calibration-observation sidecar and reparses it against the supplied archive.
Pre-parsed Python objects are rejected because their row values and receipt
digests can be altered without replaying sidecar validation. The result binds
`observationArtifactDigest` as well as the archive and coverage digests.

Binary endpoint inference currently remains inconclusive. The existing Stage-2
family map freezes target, tetrad, and construct-family membership, and does
not establish independent lineage identities. A caller-created label map or
self-digested synthetic attestation cannot establish issuer independence.
Before the estimator can report a lineage-level interval, the protocol needs a
versioned frozen attestation with exact target coverage and an independently
verifiable issuer credential or signature. Its signed payload must bind the
frozen lineage assignments, Stage-2 bundle and target-set digests, split,
target coverage, and provenance/evidence digest. The verifier must check issuer
independence under a repository-defined trust rule. The repository has no such
receipt format, issuer registry, or signature verifier, so the gate exposes no
lineage effects or interval even for a structurally valid synthetic
attestation. Synthetic fixtures test this boundary only and provide no
scientific independence evidence. The legacy `paired_estimator` contract and
receipts are unchanged.
