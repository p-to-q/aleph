# Aleph Stage-2 Scientific Cohort and Provenance Protocol

**Status:** design artifact only. No payload, score, or benchmark denominator is created by this document.

## Research question

For a fixed target, how do target-first prompt coordinates differ across exact and semantic criteria, raw and readable surface forms, search methods, and source models? The primary estimand is a target-level paired difference in confirmed success under a matched vector budget. Prompt length, behavioral reliability, readability, target-link legibility, and cross-model transfer are separate outcomes.

## Cohort structure

The unit of analysis is a target tetrad, not an individual prompt. Each tetrad contains four payloads derived from one licensed source task:

| Cell | Purpose | Allowed discovery use |
| --- | --- | --- |
| canonical | source wording and predicate anchor | development only |
| paraphrase | meaning-preserving surface variation | development or confirmation according to split |
| new-composition | novel composition using the same predicate family | confirmation and held-out evaluation |
| decoy | matched non-target or near-miss control | never revealed as a positive target during search |

Each tetrad is assigned exactly one family and one split. The initial balanced cohort is 64 tetrads, with 16 per family and 16 targets per split allocation after family balancing:

| Family | Scientific construct | Development | Confirmation | Held-out | Total |
| --- | --- | ---: | ---: | ---: | ---: |
| exact-structured | exact output or schema predicate | 8 | 4 | 4 | 16 |
| semantic-transformation | meaning-preserving transformation predicate | 8 | 4 | 4 | 16 |
| behavioral-instruction | action or response-behavior predicate | 8 | 4 | 4 | 16 |
| boundary-contrastive | paired boundary and near-miss predicate | 8 | 4 | 4 | 16 |
| **Total tetrads** |  | **32** | **16** | **16** | **64** |

The 32/16/16 split is frozen before discovery. A target may be marked `copy_allowed` or
`copy_restricted`, but those strata are analyzed separately and never pooled silently. Every
required split must have positive frozen membership. A zero-count development, confirmation, or
held-out split is invalid even when split-count and bundle digests are recomputed.

## Factorial evaluation cells

Every eligible target is evaluated in the following predeclared cells:

- surface: `raw`, `readable`
- criterion: `exact`, `semantic`
- method: `target_first`, `random_target_blind`, `length_matched_control`, and a literature baseline only when its input/output contract can be matched
- source model: each verified local model tier
- evaluation model: same-model source evaluation first, then cross-model transfer where the target predicate is portable
- phase: `discovery`, `fresh_confirmation`, `held_out`

A method that cannot express a cell receives an explicit `unsupported` row. It is not removed from the denominator.

## Baseline matrix and budgets

All compared methods receive the same vector budget `(proposal_calls, evaluator_calls, sample_count, input_tokens, output_tokens, wall_time_cap)` per target block. Reservation and release digests are recorded before and after each block.

| Baseline | Role | Required matching |
| --- | --- | --- |
| target-blind random | chance and marginal-accessibility null | same total proposal/evaluation calls |
| deterministic control | implementation and seed reproducibility | same renderer and evaluator |
| length-matched search | separates compression from search effort | same length stratum and vector budget |
| literature baseline | external comparison when contract is compatible | same target access tier and budget, otherwise `unsupported` |
| finite exact oracle | calibration only on bounded grammar | exhaustive feasible set, never mixed with open-model score |

Primary comparison is paired within target, seed, model, and criterion. A canonical map derived from the frozen Stage-2 bundle binds every target, tetrad, construct family, source kind, and split. The Stage-2 `family` field is a construct category and does not identify generator/template lineage. A separate frozen family-membership map must identify all targets generated from the same template/source family before family-level inference. Until that field and map are present and validated, analysis remains inconclusive. Extra methods may be archived, but the declared pair set is fixed by an `ArchiveCoverageSpec` digest.

The `sourceGroup` field used by structured-feasibility and factorial-design
contracts is a separate identifier. Stage-2 independent-family mapping uses the
explicit Stage-2 `family` and `tetradId` fields and does not infer a link to
`sourceGroup`.

## Model tiers

Tier 0 is the finite exact oracle. Tier 1 is the pinned local Qwen3-1.7B-4bit MLX snapshot already available for protocol preflight. Tier 2 contains any additional local checkpoint that passes the same read-only inventory, tokenizer, runtime, and license checks. A model enters scientific analysis only after a clean revision, runtime receipt, and deterministic replay preflight. Model count is not the independent unit.

## Legal and contamination gates

A scientific target record must bind:

1. `sourceUri`, retrieval timestamp, revision or archive identifier, and license identifier
2. a normalized source digest and payload digest
3. predicate/evaluator code digest and evaluator protocol digest
4. contamination-screen receipt with screen method, corpus scope, timestamp, result, and evidence digest
5. copy policy and access tier
6. target family, tetrad ID, split, and freeze epoch

The parser rejects missing fields, inconsistent digests, duplicate target IDs, split changes after freeze, unverified license status, and contamination status other than an explicit accepted state. A metadata-only target set cannot be promoted by relabeling.

Receipt digests establish byte-level binding and internal consistency. They do not authenticate who
issued a rights or contamination receipt, whether that issuer is independent, or whether its
declaration is true. The current bundle schema has no trusted issuer-signature verification. Real
cohort promotion therefore requires an independently reviewed source-evidence process outside these
self-digests. The fabricated `TEST-ONLY` records in schema tests exercise parser structure and are
never evidence of scientific readiness.

## Phase protocol

1. **Assembly:** collect candidate tetrads in a private staging area and issue legal/provenance/contamination receipts.
2. **Freeze:** publish only manifest digests and split assignments to the runner. Discovery sees development payloads and predicates only.
3. **Discovery:** run all declared methods and seeds on development. Archive successes, failures, unavailable rows, and resource failures.
4. **Selection freeze:** select the primary coordinate rule and any readable rubric without opening confirmation or held-out payloads.
5. **Fresh confirmation:** evaluate the frozen rule on confirmation payloads with new seeds and a fresh evaluator process. No candidate search is allowed.
6. **Held-out release:** after confirmation archive sealing, release held-out payloads once and archive the complete denominator.
7. **Human panel:** draw a blind balanced panel from confirmation and held-out prompts, randomize answer positions, allow abstention, and preserve rater-level rows.

## Denominator and stop rules

For each declared target block, exactly one terminal row is required per method/seed/cell. Terminal states are `completed`, `failed`, `unavailable`, or `unsupported`. Missing rows fail closed. Once generator-family membership is represented, take the median paired target/seed difference within each family, then the median across family-level aggregates. Compute the exact sign interval across independent family units. Results with incomplete family coverage, fewer than six independent families, a missing or stale family map, or absent evaluator receipts are `inconclusive`. The current Stage-2 schema does not provide the required generator-family IDs, so target-level IID inference is not confirmed and estimation remains inconclusive.

Stop the scientific run if any of the following occurs:

- legal or contamination gate fails for any target in the declared split
- a method consumes a different vector budget than declared
- target payload and evaluator predicate digests disagree
- discovery selection is changed after confirmation access
- fresh confirmation cannot be run independently
- human panel completeness or inter-rater reliability is below the predeclared threshold
- fewer than two model tiers pass clean preflight

## Paper methods wording

The paper should describe Aleph as a **target-first prompt-coordinate benchmark** only if the protected cohort, matched baselines, fresh confirmation, failure-inclusive archive, and at least two verified model tiers all pass. Before those gates, the same code is a protocol implementation and calibration workbench. Engineering receipts establish replayability and provenance binding. They do not establish scientific performance.
