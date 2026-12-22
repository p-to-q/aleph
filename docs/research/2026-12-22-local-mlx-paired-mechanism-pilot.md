# Local MLX paired mechanism pilot

This note records a synthetic-only, three-arm mechanism/plumbing pilot for the pinned Qwen3-1.7B-4bit MLX runtime. It is excluded from every scientific denominator and does not establish a benchmark, model ranking, optimizer advantage, causal mechanism, or population reliability claim.

## Design

The fixed paired grid contains 8 synthetic targets (`42`, `17`, `red`, `blue`, `stop`, `continue`, `north`, `south`) and 6 prefixes (``, `reply`, `answer`, `output`, `respond with`, `emit the token`). Every target-prefix cell has three rows at temperature zero and a 16-token cap.

- `target-visible` uses `prefix + target` and is an explicit copying/reconstruction diagnostic.
- `target-blind-prefix` uses `prefix + a single token`.
- `target-blind-neutral` uses six fixed generic prompts.

The two blind arms pass a fail-closed lexical leakage validator against all declared targets. Rows retain generated text and token IDs, teacher-forced target NLL and first-token rank, exact-match output, typed failure state, wall time, generation termination reason, generation/teacher-forced pass counts, and an evaluator receipt. The independent normalized UTF-8 exact evaluator implementation and predicate digests are bound at artifact level and each row binds its evaluator receipt to a stable target ID.

## Execution receipt

Artifact: `search/pilot_a/calibration/local-mlx-paired-mechanism-20261222/qwen3-1p7b.json`

- Receipt digest: `sha256:8f8be65ff863a81e236a36cd597da9f8f9636567ac586068cbc58377e682f51c`
- Raw file SHA-256: `sha256:3c5170f8bf9d9533d8321ca3e28604d8f7846fd8942cdf74816c8392262c4bcd`
- 144 rows, 48 per arm, all completed, with 0 exact matches.
- Runtime is pinned MLX `0.31.2`, `mlx-lm` `0.31.3`, Qwen3-1.7B-4bit revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`.
- Generation termination is retained per row. `length` means the 16-token cap was reached and `stop` means an end-of-sequence stop was observed.

The receipt is a bounded mechanism artifact. Its generated outputs and conditional diagnostics are not evidence that target-visible copying is useful for protected targets, and target-blind behavior is not interpreted as a reliability estimate.
