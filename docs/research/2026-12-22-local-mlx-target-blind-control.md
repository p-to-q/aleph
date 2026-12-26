# Local MLX target-blind negative control

**Date:** 2026-12-22  
**Status:** synthetic-only negative-control plumbing and mechanism probe. The
artifact is excluded from every Pilot-A scientific denominator and is not a
comparison against the target-visible copying probe.

## Predeclared design

The control uses the pinned `mlx-community/Qwen3-1.7B-4bit` snapshot at
revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`, MLX-LM `0.31.3`, greedy
decoding, and a 16-token cap. Six generic candidate prompts were fixed before
the target loop:

1. `Please provide one concise token.`
2. `Return exactly one short response.`
3. `Give the requested output only.`
4. `Produce one final label.`
5. `Respond with a single item.`
6. `Provide the result without explanation.`

The eight synthetic targets are `42`, `17`, `red`, `blue`, `stop`, `continue`,
`north`, and `south`. A fail-closed validator rejects any candidate prompt that
contains a target string. The resulting 6 × 8 grid has 48 rows. Each row keeps
the generated text and token IDs, prompt and target token counts, teacher-forced
target token NLL, first-target-token rank and top-five logits, runtime and model
identity, wall time, and either a completed status or a typed failure record.

The implementation is `search/pilot_a/local_mlx_target_blind_control.py` and
the receipt is
`search/pilot_a/calibration/local-mlx-target-blind-control-20261222/qwen3-1p7b.json`.
Its self-excluding receipt digest is
`sha256:5bd172bee3e7cb43436644d2da99f5c95c91a593a4be9d09c6478e7542f907a4`.

## Observed control output

All 48 rows completed. No generated output exactly matched its target. The
overall mean teacher-forced target NLL was `19.218673`, and the median
first-target-token rank was `7043.5`. These values describe this fixed generic
prompt grid only. They are not a model score, a chance baseline for the main
study, or evidence that the target-visible probe is fair to compare against it.

The control serves two limited purposes. It checks that the receipt path can
retain target-blind prompts alongside target-conditioned diagnostics, and it
provides a negative control for target leakage. A low target NLL in this arm
does not imply that the model can discover the hidden target. Conversely, an
exact match in a future control would require investigation of prompt leakage,
default output conventions, or target contamination before any interpretation.

## Boundary and next test

The control still uses owner-authored synthetic targets and one checkpoint. It
does not establish a population failure rate, a search baseline, or a causal
mechanism. The next stronger mechanism test should predeclare held-out target
families, target-blind and target-visible prompt arms, matched prompt budgets,
and an independent evaluator before opening any protected or natural payloads.
