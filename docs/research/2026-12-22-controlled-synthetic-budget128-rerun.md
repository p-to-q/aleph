# Controlled synthetic budget-128 rerun

## Artifact identity

The immutable receipt is checked in at
`search/pilot_a/controlled-synthetic/receipt-v3-live-qwen-budget128-probeOK-20261222.json`.
Its raw file SHA-256 is
`c470fe7742ca84c5bb7945511a2b98d102475fa0c8d6529d5296f0c15d804d99` and its
internal `runDigest` is
`sha256:ffe468f32423dc9424f279e16c4c19e903eb456ca8b73194ba103463cc184f08`.
The receipt has 16 terminal rows and passes `verify_run_replay`.

## What was executed

This was a local, synthetic-only feasibility rerun on
`mlx-community/Qwen3-1.7B-4bit`, revision
`3b1b1768f8f8cf8351c712464f906e86c2b8269e`, using MLX `0.31.2`, `mlx_lm`
`0.31.3`, temperature zero, and decoder `maxTokens=8`. The target-blind
proposal accounting probe is the fixed prompt `Return exactly OK.` with
`maxTokens=8`. It is an accounting probe and is not a candidate-generation
result.

Across the 16 rows, the receipt records 12 proposal calls, 56 evaluator calls,
1,510 input tokens, 499 output tokens, and 20.117108 wall-clock seconds. All
rows are `failed`, with zero `unavailable` rows. Failure-inclusive terminal
rows are retained for replay and denominator accounting. The fresh holdout
rows remain separate from discovery rows and were not used for candidate
selection.

## Interpretation boundary

This artifact is a synthetic, feasibility-only runtime check. It does not
establish an optimizer result, a benchmark score, a natural-task claim, a
cross-model claim, or a scientific superiority claim. The failed rows and the
small generated cohort must be reported as execution evidence only. The fairness-invalid rerun documented at commit `3ae755d` is superseded and must not be cited
as a scientific result.
