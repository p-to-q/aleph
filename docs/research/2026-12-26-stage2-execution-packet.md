# Stage-2 protected-cohort execution packet

**Status:** conditional execution packet. This note freezes the evidence boundary and
execution sequence for a future legally cleared protected cohort. It does not authorize
payload access, model execution, or a scientific claim. The packet is not executable until
the explicit freeze blockers below are closed and the operator commands are implemented and
reviewed.

## Why this packet exists

The Stage-2 cohort and provenance protocol defines cohort records, legal and contamination
evidence, split roles, baselines, and the freeze sequence. The protected-cohort protocol adds
the failure-inclusive endpoint, lineage-level inference gate, confirmation receipt needs,
and human-panel boundaries. The Pilot A scaling plan gives the three-stage scope. PR #189
adds schemas and a binary endpoint, but the endpoint remains inconclusive without an
independently verifiable lineage attestation. These sources do not yet form one runnable
packet: they leave the per-cell numeric resource caps and seed schedule unset, and the PR
contains no supported Stage-2 execution/replay command surface. This note records that gap
without turning synthetic calibration into a protected result.

## Evidence boundary

Keep three evidence classes in separate namespaces and reports.

- **Synthetic or owner-authored calibration** may test parser behavior, evaluator behavior,
  receipt accounting, model plumbing, and finite-oracle logic. It never contributes rows to
  the protected scientific denominator or licenses a scientific-performance claim.
- **Stage-1 development evidence** may test a declared local adapter and its failure and
  usage accounting. It is a development receipt, not Stage-2 discovery, confirmation, or
  held-out evidence.
- **Stage-2 scientific evidence** begins only after the protected cohort, source evidence,
  family lineage, split, estimand, budget, and selection freeze are independently reviewed
  and digest-bound. No PR #189 synthetic or calibration artifact is promoted into this class.

Use separate paths and artifact IDs for each class. Keep any protected payload and raw
sensitive output in the authorized private store. Public records contain only approved
metadata and digests.

## Required inputs before freeze

One frozen packet must bind all of the following.

1. **Cohort and rights:** Stage-2 bundle and target-set digests; each target's source locator,
   retrieval time, source revision, license and verified rights status, payload digest,
   copy/access policy, accepted contamination-screen receipt, screen scope and time, and
   evaluator code/protocol identity. A digest binds bytes but does not authenticate the
   rights or contamination issuer. Record the independent source-evidence review separately.
2. **Family lineage:** a versioned, independently reviewed map from every tetrad/target to
   its actual source/template lineage, with exact target coverage, provenance evidence,
   frozen digest, and an issuer credential verified under a declared trust rule. The four
   construct labels in `Stage2TargetRecord.family` are strata and cannot stand in for
   independent generator families. If dependence cannot be distinguished, merge the linked
   records into one lineage or stop.
3. **Split map:** assign whole independent lineages to development, confirmation, or held-out
   before outcomes are opened. Keep all targets in a lineage in one split. Preserve the
   existing 32/16/16 tetrad allocation (development/confirmation/held-out) only as a
   provisional construct-stratum layout, not as a powered cohort size or independent-family
   count. Recompute target counts after lineage-blocked assignment. Freeze the nonempty
   split counts and digests. Select the final number of lineages only after power simulation
   for the implemented primary estimator and declared family-level failure model.
4. **Seed map:** freeze distinct development and confirmation seed lists per model/method
   and bind them to cells before execution. Confirmation seeds must be disjoint from
   development. Bind an explicit `seed_unavailable` declaration when a service or runtime
   does not honor seeds. Every retry is a separate charged attempt and may not silently
   replace an indeterminate attempt.
5. **Methods and baseline vector:** freeze the primary search method, comparator set, model
   and checkpoint identities, tokenizer/chat template, decoder settings, renderer, evaluator,
   target visibility, retry policy, and the exact per-target/per-method/per-phase cap vector.
   Preserve the vector dimensions `proposalCalls`, `proposalInputTokens`,
   `proposalOutputTokens`, `evaluatorCalls`, `evaluatorInputTokens`,
   `evaluatorOutputTokens`, `confirmationCalls`, `confirmationInputTokens`,
   `confirmationOutputTokens`, `wallSeconds`, `retries`, and `billedCostWhenAvailable`.
   Also bind any applicable sample-count and human-minute caps. Discovery and confirmation
   reservations are separate. Do not transfer unused work between methods, targets, lineages,
   or phases. A missing cap is `unknown` and blocks matched-budget claims. Numeric cap values
   and exact seed lists are intentionally not invented here. They remain a hard pre-freeze
   decision because no Stage-2 values are registered in the reviewed notes.
6. **Analysis and freeze:** preregister one primary contrast and endpoint, family-level
   aggregation, interval and multiplicity policy, practical margin, power simulation,
   missingness rules, secondary endpoints, and stop criteria. Bind candidate-selection rule,
   candidate set, evaluator, thresholds, analysis code, and budget group in a selection-freeze
   digest before any confirmation payload or evaluator question is exposed.

## Execution sequence

1. **Offline preparation.** Validate the metadata-only Stage-2 bundle and family-map structure
   without opening payloads or loading a model. Independently review source evidence and issuer
   identity. Reject missing, unverified, or conflicting target receipts.
2. **Freeze.** Seal cohort, lineage map, split assignment, target grid, expected terminal rows,
   method and baseline definitions, numeric resource vector, seed map, evaluator, analysis
   plan, and exclusions. Publish only permitted digests and metadata. No post-freeze target,
   split, evaluator, family, or exclusion edits are allowed.
3. **Development discovery.** Expose development payloads only to declared methods. Run each
   method/seed/cell within its reservation. Archive every proposal, observation, resource
   settlement, and terminal state. Candidate search and repair are permitted only here.
4. **Selection freeze.** Seal the complete development archive and ledger. Freeze one selected
   candidate/rule per declared unit and bind a selection-freeze digest. Do not inspect
   confirmation or held-out payloads to select, repair, or replace candidates.
5. **Fresh confirmation.** Evaluate only frozen candidates with disjoint fresh seeds, a fresh
   evaluator process/instance, and no proposal, mutation, or replacement. Bind evaluator and
   model revisions, fresh-instance identity, timestamps, seed receipt, candidate-freeze digest,
   and complete terminal coverage.
6. **Held-out.** Seal the full confirmation archive and receipts before opening held-out
   lineages. Open held-out once for the registered transport/replication analysis. It cannot
   change candidate, threshold, rubric, endpoint, or method selection.
7. **Analysis and report.** Replay the packet and complete expected grid before computing the
   preregistered endpoint. Report Stage-1/calibration separately. Publish no promoted claim
   until source evidence, lineage independence, power, confirmation, and replay gates pass.

## Denominator and terminal outcomes

Seal the expected grid over lineage × target/tetrad × method × model × criterion × phase ×
seed before dispatch. Require exactly one terminal row for every cell, including completed,
failed, blocked, indeterminate, timed out, invalid output, unscorable, cancelled, unavailable,
and unsupported states where applicable. Keep reason codes and resource usage for all rows.

For the versioned failure-inclusive binary endpoint, a present, validated terminal row whose
status is explicitly not a completed evaluator pass scores zero. A completed evaluator pass
scores one. Preserve the terminal status alongside the score. A missing expected row,
missing/corrupt receipt, ambiguous retry, or unbound evaluator evidence is an integrity or
coverage defect, never an observed zero. Under the current PR #189 boundary, do not emit
lineage effects, intervals, or a scientific estimate unless exact target-to-lineage coverage
and independent issuer verification pass. Otherwise report `inconclusive`.

Report discovery and confirmation outcomes separately. Keep prompt length conditional on
confirmed success with joint-success coverage beside it. Keep quality, resource use, transfer,
and human judgments as separate endpoints. Include all failed work in resource totals.

## Exact command boundary and replay

PR #189's Stage-2 bundle and family-map modules expose validation contracts but no supported
Stage-2 run/replay CLI. Do not invent a command or treat a Python test run as an execution
receipt. Before protected execution, an engineering change must provide reviewed commands
that accept the frozen manifest and private-store reference, emit append-only receipts, and
support offline verification without loading a model or contacting a provider. Its usage and
output schema must be frozen in this packet revision before dispatch.

The PR-head repository validation command recorded for the implementation is:

```sh
python3 -m unittest discover -s search/pilot_a -p 'test*.py'
```

It checks implementation tests only. It does not execute Stage 2 or verify a protected run.
For documentation-only changes, run:

```sh
git diff --check
```

The eventual offline verifier must independently check, at minimum:

- canonical and raw digests for the cohort, source evidence, family attestation, split,
  method/budget/seed declarations, candidate freeze, execution receipts, and analysis;
- rights and contamination receipt schema and status, with issuer trust checked independently;
- exact target and lineage coverage, no lineage spanning splits, nonempty split counts, and
  expected-versus-observed terminal grid equality;
- disjoint discovery/confirmation seed identities and confirmation freshness;
- per-cell reservation, usage, retry, and settlement against every budget dimension;
- evaluator/model/tokenizer/runtime/source identities and candidate-freeze bindings;
- no proposal or candidate repair in confirmation and no held-out access before confirmation
  sealing;
- replayed metric and endpoint values from bound raw observations, retaining failures and
  unknowns without favorable imputation.

A successful replay establishes artifact consistency under the verifier. It does not
independently prove that source claims are true, that the issuer is trustworthy, or that the
cohort represents a broader population.

## Stop rules

Stop before protected target access if rights, contamination, evaluator, or independent lineage
receipts are missing, unverifiable, or contradictory. Stop before discovery if the powered
family count, split map, numeric resource vector, exact seed map, expected grid, command surface,
or analysis preregistration is incomplete. Stop a comparison on budget mismatch, unreceipted
retry, missing/corrupt row, changed evaluator/target identity, or confirmation leakage. Stop
confirmation on stale/reused identity or any search/repair action. Stop promotion and report
`inconclusive` when lineage attestation, complete coverage, fresh confirmation, power, or
independent replay fails. Never repair a post-freeze failure by dropping a row, changing the
cohort, or replacing the candidate.

## Remaining freeze blockers

This packet is a documentation handoff, not an execution authorization. The numeric budget
caps and seed values, powered independent-lineage count, independent issuer trust mechanism,
confirmation manifest/receipt, and Stage-2 run/replay CLI remain unresolved. The current PR
materials also do not authenticate rights or contamination issuers by self-digests alone. Each
blocker must be resolved in a versioned packet update before the corresponding gate is called
frozen. Synthetic and calibration evidence stays outside the scientific denominator throughout.

## Source notes

- [Stage-2 cohort and provenance protocol](2026-12-22-stage2-cohort-and-provenance-protocol.md)
- [Pilot A protected-cohort protocol](2026-12-22-pilot-a-protected-cohort-protocol.md)
- [Pilot A power and cohort-size audit](2026-12-22-pilot-a-power-cohort-audit.md)
- [Pilot A scaling plan](2026-12-25-pilot-a-scaling-plan.md)
- [PR #189](https://github.com/p-to-q/aleph/pull/189)
