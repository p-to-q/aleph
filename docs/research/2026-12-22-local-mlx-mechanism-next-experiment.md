# Local MLX mechanism next experiment

**Date:** 2026-12-22  
**Status:** the preregistration is preserved at commit `abca7d345fe5ed43293a1ddb79f453ad8a9a4029`. This context update records that the paired synthetic pre-experiment ran on 2026-12-23 and established no scientific result.

At the time of this preregistration, the six-model probe was target-visible because each prompt was
rendered as `prefix + target`. A separate target-blind Qwen control served as a leakage negative
control. This note specified the paired target-visible and target-blind design that was later
executed. The corrected outcomes and receipt identities are archived in
[`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md).

## Question and separation of readouts

The question is whether changing a prefix shifts target-token diagnostics when the candidate prompt
cannot contain the target, and whether that shift is reflected in generated exact-match behavior.

Two evidence layers stay separate.

- **Black-box behavior:** generated text, stop/failure state, exact evaluator result, output-token
  count, and wall time. This is the behavioral readout.
- **White-box diagnostics:** teacher-forced target NLL, per-token NLL, first-target-token rank, and
  retained top-k logits. These are conditional diagnostics used to form mechanism hypotheses.

A white-box shift does not become a behavioral success, and a behavioral difference does not identify
an internal mechanism without an intervention or a model-exposed causal trace.

## Paired design

Use one pinned local checkpoint first, then replicate the frozen design on the remaining checkpoints
only if the first run passes its integrity gates. The inferential unit for any later comparison is a
checkpoint × target-family block, not a prompt row.

For each target and prefix, retain three arms with the same decoding cap and evaluator.

1. **Target-visible arm** uses the existing `prefix + target` prompt. It measures copying or
   reconstruction under target exposure.
2. **Target-blind prefix arm** uses the same prefix token sequence followed by a fixed neutral suffix,
   such as `a single token`, with a lexical leakage validator. The target is withheld from the
   candidate prompt.
3. **Target-blind neutral arm** uses a fixed generic instruction set without the experimental prefix.
   It is a negative control for default output conventions.

The target-blind arms must be frozen before the target loop. Prompt lengths, rendered bytes, tokenizer
revision, and target visibility are recorded per row. A prompt containing any target string, target
family alias, or evaluator hint fails the run rather than being silently excluded.

## Prespecified exploratory estimands

For each checkpoint, target family, target, and prefix, report paired differences separately.

- `DeltaNll_blind_visible` is target-blind prefix-arm mean target NLL minus target-visible-arm mean
  target NLL. It is a conditional token diagnostic, not a success probability.
- `DeltaRank_blind_visible` is the corresponding first-token rank difference.
- `DeltaMatch_blind_visible` is the exact-evaluator indicator difference from sampled generation.
- `BlindExactRate` and `VisibleExactRate` are reported only as descriptive cell rates with every
  failure and no-response state retained.

Do not pool these estimands across models or target families in the exploratory run. A later summary
may use family-clustered paired intervals only after source/template-family IDs and an independent
family map exist. No p-value, leaderboard, or model ranking is prespecified for this calibration.

## Matched budget and access tiers

The generated behavior arm is black-box accounting. The teacher-forced logit pass is a separate
logits-access diagnostic and must be recorded as an additional access tier. It must not be described
as free evaluator work or merged into a black-box call count.

Per row, retain at least:

```text
proposalCalls, evaluatorCalls, proposalInputTokens, proposalOutputTokens,
confirmationCalls, confirmationInputTokens, confirmationOutputTokens,
logitForwardTokenEquivalents, generatedOutputTokens, wallSeconds,
retries, failures, stopReason
```

The visible and blind arms use the same model snapshot, tokenizer, decoding cap, evaluator, and
resource vector. If prompt token lengths differ, report the difference and do not call the arms
budget-equal without a declared token-equivalent adjustment.

## Integrity and negative controls

- recompute the target-blind prompt lexical validator independently from the generator
- bind the exact normalized-UTF8 evaluator implementation and predicate digest to every row
- retain raw generated text and normalized text used for evaluation
- include a permuted-target negative control and a prompt-leakage audit
- replay canonical and raw digests without loading MLX
- reject duplicate coordinates, missing rows, changed target maps, or a holdout row with discovery
  access

A future held-out family must be excluded from prompt selection and mechanism tuning. If there are
fewer than two independent target/template families, the result remains a plumbing or mechanism
calibration and cannot support family-level inference.

## Stop rules and boundary

Stop and mark the run invalid if any prompt contains a target, if the evaluator or target map changes
after the first row, if the declared budget is not met, or if a retry cannot be represented as a
terminal receipt. Keep all failures in the denominator. If the target-blind arm produces an exact
match, investigate leakage and default-output conventions before interpreting it.

This design is synthetic-only and does not enter the Pilot-A scientific denominator. It is intended
to decide whether a larger local mechanism study is worth running. Protected payloads, frontier API
runs, benchmark claims, optimizer comparisons, and population reliability require separate contracts
and fresh confirmation.
