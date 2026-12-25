# Pilot-A protected-cohort protocol for the next stage

**Status:** executable design gate, not a registered cohort or result. No protected
payload is included in this document. A run must stop before target access until
legal, contamination, lineage, evaluator, and analysis declarations are complete.
This protocol adds no result to the current synthetic calibration artifacts.

## Evidence states

Keep these states distinct in filenames, manifests, reports, and claims.

| State | Admissible evidence | Allowed conclusion |
| --- | --- | --- |
| Proposal | candidate-generation calls on development material, with target visibility and full cost ledger | adapter/search behavior and candidate archive only |
| Calibration | synthetic or owner-authored controls, explicit calibration split, known predicate, replayable receipt | implementation, evaluator, and sensitivity calibration only |
| Scientific result | legally cleared and contamination-screened protected cohort, frozen lineage map and estimands, complete receipts, fresh confirmation, valid analysis | only the preregistered endpoint and scope supported by the result |

A `scientificUse=true` field is necessary but not sufficient. Synthetic records,
including the current Qwen receipt, cannot populate the protected scientific
denominator or establish a scientific effect.

## Cohort construction and grouping

The sampling unit for inference is the independent generator/source lineage.
Each lineage contains one or more tetrads. A tetrad contains the four existing
`sourceKind` records (`canonical`, `paraphrase`, `new-composition`, and `decoy`)
and is assigned to one construct stratum and one split. Targets, source kinds,
seeds, and repeated model calls remain nested observations. They never increase
the independent-family count.

Keep the four existing construct categories as prespecified strata. Define
independent lineage IDs from actual source/template provenance before sampling.
Two tetrads that share a generating source, template, source task, or other
predeclared dependence link must share one lineage ID. The family map must be
frozen, digest-bound, and independently reviewed before target outcomes are
opened. If the independence relation cannot be defended, merge the linked
records into one cluster or stop. Never infer lineage from the current `family`
field, `tetradId`, target text similarity, or post-outcome clustering.

Sample and split whole lineages, not individual targets. Balance lineages across
construct strata and `development`, `confirmation`, and `held_out` splits where
feasible, then report achieved counts by both lineage and tetrad. Do not promise
64 tetrads or 16 confirmation targets as a powered design. The minimum count is
not set until a family-clustered simulation uses the selected primary endpoint,
plausible effect, within-lineage dependence, and frozen failure rule. Protected
payloads remain private; public artifacts contain digests and non-sensitive
metadata only.

Before freeze, each protected target needs verified rights and payload digest,
accepted contamination-screen receipt with scope and timestamp, source and
revision locator, evaluator code/protocol identity, construct stratum, split,
tetrad identity, generator-lineage identity, copy/access policy, and a link to
the frozen cohort and selection plan. Freeze the exact eligible target set,
lineage grouping, split assignments, evaluators, and exclusions in one
manifest. A missing receipt blocks the target and invalidates a complete-cohort
claim.

## Estimands to freeze before target access

### Primary endpoint

Use a paired, failure-inclusive binary endpoint for one named search method
against one named comparator under one fixed criterion and matched budget. For
each frozen target block and method, define `confirmed_success=1` only when the
frozen candidate passes the declared evaluator on the prespecified fresh
confirmation draws. A terminal method failure, timeout, unsupported result,
missing output, invalid output, or failure to pass the criterion scores `0` for
this endpoint. Keep its original terminal status as a separate field. Do not
silently remove or reinterpret a failed block.

For each lineage, first take the median paired difference
`confirmed_success(search) - confirmed_success(comparator)` over its frozen
tetrad/target/seed blocks. The primary point estimand is the median of these
lineage-level aggregates, matching the current estimator's aggregation order.
Report the paired lineage-level values, the median, the exact sign interval,
and the number of positive, negative, and zero lineage differences. This endpoint estimates
failure-inclusive confirmed success on this declared cohort. It does not by
itself establish shorter prompts or general task usefulness.

**Implementation gate:** the legacy `paired_estimator` remains complete-case
and unchanged. The separate `binary_endpoint_estimator/0.2.0` preserves
terminal status and assigns zero only to an explicit non-completed terminal
status after the canonical evaluator sidecar has been validated and bound to
the archive. A missing row or receipt, or corrupt or malformed evidence, is an
integrity/coverage defect and never becomes an observed zero.

The binary estimator currently emits no lineage effects or interval and stays
`inconclusive`. It may emit an estimate only when every target-to-lineage
assignment is bound by a versioned frozen lineage receipt with exact target
coverage and provenance, and that receipt is verified through an
independently verifiable issuer credential or signature under a declared
issuer-independence trust rule. Structural checks and self-digested
attestation envelopes alone do not verify issuer independence and remain
inconclusive. The repository does not yet define or implement that receipt,
trust rule, or signature verifier, and this protocol note does not assert that
such a receipt or any scientific result exists. Preserve failure-as-zero
semantics separately from missing/corrupt-evidence handling when closing this
gate. Do not retrofit failure scores into the existing estimator or change its
semantics without a new schema/version and tests.

### Secondary endpoints

Freeze these as separate named outcomes with multiplicity treatment. They must
not replace or rescue the primary endpoint.

1. **Quality conditional on completed evaluation.** The existing evaluator
   metric vector and declared criterion-specific fit, with the complete-pair
   count and coverage alongside it. Keep this descriptive if completion is
   outcome-dependent.
2. **Resource use.** Per-target and per-lineage proposal calls, evaluator calls,
   samples, input/output tokens, wall time, provider/runtime cost, and human
   minutes. Include failed work. Report unconditional totals and paired
   differences. Do not divide only by successful targets.
3. **Prompt cost among confirmed successes.** Tokenizer-pinned candidate length
   and shortest-confirmed-found status. Label it conditional on joint success
   and report joint-success coverage beside it. Do not infer global minimality.
4. **Robustness/transfer.** Fresh-seed rerun reliability and held-out model or
   criterion transfer, only when those cells, models, and budgets were frozen
   and receipts are complete.
5. **Human outcomes.** Surface readability and target-link judgement are
   separate endpoints from model criterion success. Use the blinded panel
   described below. No human-usefulness claim from model scores.

No single composite score is primary. If multiple primary comparisons are
wanted, freeze the family-wise error procedure and power the full comparison
family before confirmation.

## Matched execution and resource budget

For every target block, method, model, criterion, and phase, bind a budget-match
group digest to the same vector caps: proposal calls, evaluator calls, sample
count, input tokens, output tokens, wall-time cap, and human minutes where
applicable. Freeze tokenizer, renderer, model revision, decoding, evaluator,
copy policy, access tier, target visibility, seed schedule, retry rule, and
selection schedule. Record reserved, consumed, released, and failed resources
in the existing resource ledger.

All methods receive the same allowed target/predicate visibility and the same
per-target vector caps. Search proposal calls count against the proposer budget.
A baseline that does not propose candidates receives no hidden extra evaluator
budget. It must use the declared comparator procedure and the same evaluator
budget. Discovery and confirmation reservations are separate. Do not transfer
unused budget between methods, targets, families, or phases. A blocked or
unsupported method still gets its planned terminal row and budget settlement.
A mismatch, unreceipted retry, or incomplete ledger blocks the matched-budget
comparison.

## Denominator and terminal-state rule

Seal the complete expected grid before execution. It includes every eligible
lineage × tetrad/target × method × phase × seed × criterion cell. Exactly one
terminal row is required for each declared cell. Archive all states, including
`completed`, `failed`, `blocked`, `indeterminate`, `timed_out`, `invalid_output`,
`unscorable`, `cancelled`, `unsupported`, and unavailable/missing execution
where the schema supports them. Missing rows are not assumed successes or
removed denominators.

For the primary binary endpoint, an explicit terminal status other than a
prespecified evaluator pass scores success `0`. Preserve status and failure
reason so a sensitivity table can separate model failure, provider/runtime
failure, evaluator failure, and unsupported method. Report coverage at
target-block and lineage levels. An absent expected terminal row or missing
receipt is an integrity/coverage defect, not an observed zero. A lineage with
any such absent cell makes the primary analysis incomplete unless a versioned
rule resolves it in advance. Under the current estimator this condition yields
`inconclusive`, never complete-case promotion.

Report exclusions only for pre-freeze eligibility reasons, with receipts and
counts. Post-freeze exclusions are forbidden for the primary denominator. Any
unresolvable integrity defect invalidates the affected comparison and is
reported, not repaired by deleting inconvenient rows.

## Fresh confirmation and held-out evaluation

1. Use development lineages for proposals, calibration, and method selection.
   Seal their full archive and resource ledgers.
2. Freeze one candidate-selection rule and comparator, candidate set, renderer,
   evaluator, metric, thresholds, analysis code, and budget group. Bind this
   freeze digest before confirmation access.
3. Confirmation uses the frozen candidates with new predeclared seeds, a fresh
   evaluator process/instance, and no proposal, mutation, or candidate repair.
   Bind model and evaluator revisions, fresh-instance identity, start time,
   seed receipt, and candidate-freeze digest. Fail closed if any identity is
   reused or changed.
4. Seal the complete confirmation denominator and receipts before opening
   held-out lineages. Confirmation is the only primary inferential split.
5. Open held-out lineages once after confirmation sealing. Use them for the
   prespecified transport/replication analysis, never to change the selected
   method, threshold, rubric, or endpoint.

Current Stage-2 target/split freeze metadata provides the basic split boundary.
The separate baseline fairness contract binds phase and candidate-freeze digest.
The protected bundle does not itself declare a fresh-confirmation seed receipt,
fresh evaluator-instance identity, or a full confirmation execution receipt.
Those bindings must be supplied by a confirmation manifest/run artifact before
this gate can pass.

## Blind human panel

Use the existing `HumanPanelArtifact` as the storage contract, with the panel
manifest, candidate/target-set digests, blinded item digests, randomized
positions, pseudonymous rater IDs, rubric digest, assignments, ratings, and
abstentions frozen and replayable. Raters must not see method, model, search
status, prompt length metadata, split identity, or target during surface
readability tasks. For target-link tasks, show the allowed target/reference
material under a separately declared protocol and keep it distinct from the
surface task. Balance real and decoy items by stratum, randomize left/right and
item order, allow abstention, and report every assigned rating.

The current artifact supports target-blind and balanced-decoy flags, per-rater
position randomization, rubric and assignment digests, abstention, and a minimum
rater count per item. It does not itself certify blind delivery, rater training,
inter-rater reliability computation, or a powered panel size. Before collection,
freeze those procedures, panel endpoint, disagreement handling, and rater-level
analysis. A structurally valid panel artifact alone is not a human-validity
result.

## Minimum interpretable analysis

A report is interpretable only when it includes all of the following.

- Frozen cohort manifest, legal/screen receipts, family map and digest, target
  and family counts by stratum/split, and eligibility/exclusion ledger.
- Named primary contrast, endpoint definition, effect scale, direction, alpha,
  interval procedure, multiplicity policy, planned family-clustered power
  analysis, and independent-unit attestation.
- Complete expected and observed terminal grid, paired coverage, failure/status
  counts by method/phase/stratum/family, and a reason-coded missingness table.
- Per-cell resource cap and actual ledger, matched-budget verification, model,
  tokenizer, renderer, evaluator, decoding, and seed identities.
- Development selection receipt, candidate freeze, fresh-confirmation receipt,
  and sealed held-out receipt where applicable.
- Family-level paired primary values and exact sign interval. Also report the
  interval width as observed. Do not substitute a normal-approximate binomial
  width for the registered exact family-level sign interval.
- Secondary outcomes under their declared multiplicity/descriptive status,
  with conditional denominators and coverage shown.
- Human panel protocol and reliability/validity analysis for any human claim.
- Replay and digest checks, code revision, deviations, and all blocked or
  inconclusive gates.

If there are fewer than six independent, nonzero lineage differences, a
two-sided exact sign test at alpha 0.05 cannot reject the symmetric null. Six
is only a mathematical minimum, not a powered design. The previous 72-family
illustration applies only to an explicitly hypothetical binary independent
pair model and is not a recommendation for this protected protocol. Do not
select a cohort size until the actual family-level primary estimator and
failure rule are implemented and simulated under declared sensitivity ranges.
The calculation and its assumptions are documented in the
[power and cohort-size audit](2026-12-22-pilot-a-power-cohort-audit.md).

## PR #189 field audit and blockers

The current PR head includes the following useful contracts: Stage-2 target
rights and contamination receipts, target/tetrad/construct/split/source-kind
identity, evaluator code/protocol digests, split and selection freeze digests,
resource-vector budgets and ledgers, baseline fairness/budget matching, paired
archive coverage, a family-map object, a human-panel artifact, and a separate
versioned binary endpoint whose lineage inference remains disabled without a
verifiable independent-lineage attestation.

| Required item | Current PR state | Required next action |
| --- | --- | --- |
| Protected payload and executable evaluator receipts | Documented blocker; checked-in new Qwen execution is synthetic calibration | Obtain legally cleared private materials and real evaluator replay before scientific execution |
| Independent generator/source lineage | Missing; `Stage2TargetRecord.family` is one of four construct strata and `Stage2FamilyMap.has_independent_family_ids` returns false | Add a separately named `generatorFamilyId`/lineage receipt to frozen protected metadata and bind it into the family map |
| Primary/secondary estimands and failure mapping | No frozen primary/secondary registry; the existing paired estimator remains complete-case. A separate binary endpoint v0.2 assigns zero only to explicit non-completed terminal statuses, rejects missing/corrupt receipts, and remains inconclusive without independently verifiable lineage | Freeze the primary endpoint and estimand with the protected cohort, then implement and verify the lineage trust gate before interval estimation, or keep results inconclusive |
| Complete phase-level execution grid | Archive coverage exists but its scientific use depends on supplied manifest and expected cells | Bind target × method × seed × phase × criterion expected grid before dispatch and seal terminal rows |
| Confirmation freshness | Candidate freeze is represented in baseline fairness; Stage-2 bundle lacks confirmation seed, fresh evaluator-instance, and execution receipt identities | Add digest-bound confirmation manifest and receipt with new seeds, instance/revision, timestamps, no-search assertion, and terminal coverage |
| Blind panel | Artifact structure exists, including target-blind/decoy flags and assignment/rating receipts | Pre-register delivery, rater training, reliability estimator, panel power, and independent verification that labels were concealed |
| Powered independent cohort | No true generator-family counts or defensible family-level failure rate; current 72 example is illustrative only | Define lineages and run power simulation against the implemented primary family estimator before cohort freeze |

Until these blockers close, the only defensible output is a protocol, calibration,
proposal, or inconclusive execution report. No protected-science performance,
optimizer-advantage, human-validity, population-reliability, or cross-model claim
is authorized by the current PR artifacts.
