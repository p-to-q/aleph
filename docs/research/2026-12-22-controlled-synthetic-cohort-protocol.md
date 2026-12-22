# Controlled Synthetic Cohort Protocol

## Scope and separation

This is a separate, post-snapshot controlled experiment track for program-generated, owner-authored tasks. Its schema is `aleph-pilot-a-controlled-synthetic-cohort/0.1.0`. It does not modify Stage-2 protected-target rules. Stage-2 continues to reject `syntheticOnly=true`, and this protocol does not convert synthetic data into protected natural targets.

The only permitted top-level claim scope is `generator-defined-distribution-only`. The generator code and template digests, model revision/tokenizer/runtime digests, post-snapshot seed commitment, independent evaluator and predicate digests, phase assignments, vector budget, method list, and complete terminal denominator are bound in the cohort manifest.

Each family has templates in both `discovery` and `fresh_confirmation`. A template digest cannot cross phases. The model snapshot must be frozen before the generation seed is created. Candidate selection is frozen before confirmation begins. Confirmation uses a separately identified evaluator instance. The validator requires one terminal status for every declared target × method × phase-specific run seed cell. `completed`, `failed`, `unavailable`, and `unsupported` all remain in the denominator.

The `independentFromGenerator` field is an attestation encoded in the artifact. Its digest binding does not prove that the evaluator was authored or operated independently. A real controlled experiment still needs a documented separation-of-duties process and verification that the evaluator does not call the generator's construction logic.

## Falsifiable estimands

Primary estimand: within each generated target and model snapshot, the paired difference in fresh-confirmation success probability between target-first search and the target-blind control, under the exact same declared vector budget. Report the target-level paired distribution and the predeclared interval. A result at or below zero falsifies the claim that target-first search improves confirmation success on this generator distribution.

Secondary estimands:

1. The difference in minimum prompt-token length among candidates meeting the fixed confirmation-reliability threshold, with failures retained as explicit terminal outcomes.
2. The method-by-family interaction in confirmation success. A null or reversed interaction falsifies any claim that the method benefit is stable across the four declared families.
3. The discovery-to-confirmation change in method rank. A large reversal falsifies discovery-only ranking as a reliable selection criterion.
4. For randomized surface interventions, the paired effect of raw versus readable rendering on confirmation success and token length, holding the latent generated predicate fixed. This supports a causal statement only if the rendering assignment is randomized before model execution and evaluator predicates are invariant to the render assignment.

All estimands are conditional on the pinned model snapshot, generator version, template pool, seed protocol, evaluator, and budget. A single local model provides no cross-model generalization estimate. A single generator version provides no estimate for natural prompt distributions.

## Claims this protocol cannot support

- performance or target coverage on naturally occurring tasks
- natural-language readability or human usefulness without a separately blinded, validated human study
- legal clearance, license compliance, or contamination absence for external corpora
- global shortest prompts or model-independent complexity
- broad cross-model transfer from one snapshot
- causal attribution to readability, model internals, or search policy without the corresponding randomized intervention
- superiority over literature baselines that were not run with matched access and vector budgets

This track is a controlled pilot. Its positive or negative results may inform method mechanics and protocol design. It cannot be pooled with the protected natural-target denominator or described as the natural-target benchmark result.

## Current executable gate

The checked-in cohort schema is a declaration layer. It contains target and template digests, but it does not contain generated target payloads, executable evaluator predicates, checkpoint receipts for each post-snapshot or post-selection run seed, or immutable proposal/confirmation run receipts. The `audit_controlled_study_readiness` gate therefore remains blocked until separate inputs provide all four artifacts. Its `ready` value must not be inferred from `validate_synthetic_cohort` or from the smoke-only `synthetic-calibration-v0.json` fixture.

The scientific readiness gate reports model-runtime evidence separately from cohort/evidence readiness. The adjacent pinned preflight environment at `/Users/dujiayi/code/aleph/search/.venv` is available and has passed `search/preflight.py` with `mlx_lm`, `mlx`, and the cached `mlx-community/Qwen3-1.7B-4bit` snapshot at revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`; the current anglerfish worktree has no local `search/.venv`, which caused the earlier path-specific blocked report. This runtime evidence does not open the scientific gate because generated target payloads, executable independent predicates, checkpoint receipts, and immutable proposal/confirmation receipts remain absent. No controlled synthetic scientific pilot is reported from this state. If the gate later opens, the inference scope remains limited to the pinned generator-defined distribution and model snapshot.
