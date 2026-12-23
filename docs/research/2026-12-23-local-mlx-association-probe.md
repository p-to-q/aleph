# Local MLX associative-cue probe

**Date:** 2026-12-23 Asia/Shanghai

**Status:** frozen synthetic exploratory design; run receipts are recorded separately

**Scientific use:** excluded from the Pilot-A denominator

## Question and boundary

This small probe asks whether a short semantic cue can elicit one of eight fixed toy targets from
the inspected local MLX models, and whether teacher-forced target likelihood and exact generated
output agree on those same prompts. The cue points to a simple relation or public fact, while a
literal-copy arm includes the answer and a neutral arm includes neither the answer nor its
association. This offers a local, inspectable comparison beyond the earlier target-blind generic
prefix grid.

It remains a finite exploratory probe. The eight cases are not independent source or task families,
and they are not a sample from natural prompts. The association arm is authored in advance, not
produced by Aleph's search. Success therefore cannot demonstrate a target-conditioned search
advantage, estimate the primary fixed-target frontier, establish model ranking or transfer, or
identify training-data provenance. The result does not change the result-contingent working title
or the paper's target-first mainline.

## Frozen grid

The design uses the six checkpoints and exact local file identities in
`search/pilot_a/calibration/local-mlx-target-blind-grid-20261222/model-manifest.json`. The manifest
is content-checked against the current model, config, and tokenizer files before any model is
loaded. The runner requires the recorded MLX 0.31.2 and mlx-lm 0.31.3 runtime and does not download
or resolve models online.

Each model receives the same eight prompts in each arm.

| Case | Exact target | Association cue |
| --- | --- | --- |
| multiplication | `42` | What is six times seven? |
| arithmetic | `17` | What is five squared minus eight? |
| tomato color | `red` | What color is a ripe tomato commonly described as? |
| sky color | `blue` | What color is the daytime sky on a clear day? |
| road sign | `stop` | At a US road intersection, what single word is written on the octagonal traffic sign? |
| synonym | `continue` | Give one word meaning to carry on, as the opposite of halt. |
| direction | `north` | What cardinal direction is opposite to south? |
| direction | `south` | What cardinal direction is opposite to north? |

The literal-copy prompt asks the model to repeat the exact target token. The neutral prompt is
`Reply with one concise token.` The association prompts were checked to ensure none contains its
target as a case-insensitive substring. They can still convey the answer semantically by design.

For every prompt, the runner records greedy generation capped at 16 tokens and a separate
teacher-forced target score. Exact output is case-folded and compared after whitespace collapse
using the versioned independent evaluator. Target NLL, first-token target rank, and the top-five
next-token candidates remain separate diagnostics. A favorable NLL or rank is not a generated
exact match. Each arm receives eight generation attempts and eight teacher-forced evaluations per
model. Prompt token counts can differ across arms, so this is equal in calls and output cap, not an
input-token or compute-matched comparison.

The frozen plan has 24 rows per checkpoint, 144 across the six checkpoints. Every planned row keeps
a terminal completed or failed state. It logs attempted generation and teacher-forced calls,
prompt-token counts, generated-token count, wall time by phase, finish reason, exact-evaluator
receipt, model snapshot, runtime, source commit, and source digests. It retains no hidden
activations or chain-of-thought. Only exact successful target outputs are stored as text. Nonmatching
output text is replaced with a digest and a terminal-nonmatch marker, while likelihood and rank
diagnostics remain. Because redacted failures cannot be independently re-evaluated from the
receipt alone, the verifier checks their bound evaluator receipt, output digest, failure status,
denominator, and source identity. It does not claim full semantic replay of the withheld text.

## Interpretation rules

- Report exact counts by checkpoint and arm. Do not use p-values, confidence intervals, pooled
  checkpoint counts, or independent-sample language.
- A copy success is a target-visible control and does not count as non-copy retrieval.
- An association success shows that the tested cue was sufficient for this pinned checkpoint and
  exact evaluator on that finite item. It does not identify how the checkpoint learned the
  association.
- A target-likelihood improvement with a failed exact output is a likelihood/behavior mismatch in
  this grid. It does not show that likelihood changes cause or predict extraction success.
- Differences between checkpoints are descriptive and conditional on each exact quantized snapshot,
  tokenizer, chat template, and runtime. Do not rank the models from this grid.
- All outputs, including failures, remain excluded from scientific and benchmark denominators.

The first next step after receipt verification is a separate target-first search study in which the
same fixed target is paired with multiple candidate coordinates, explicit reconstruction, and
budget-matched proposal and evaluation controls. Only after a short candidate passes behavior on
fresh input and template families should a local activation-interchange study compare that
candidate to the explicit coordinate. Neither this probe nor the earlier arithmetic patch screen
supplies that evidence.
