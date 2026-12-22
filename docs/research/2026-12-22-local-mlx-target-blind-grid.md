# Local MLX target-blind grid

## Role

This run is a mechanism and runtime control. It is not a Pilot-A benchmark
result, a model ranking, or a scientific denominator. Every receipt declares
`scientificUse=false`, `syntheticOnly=true`, and
`countsTowardScientificDenominator=false`.

## Frozen design

- Six locally readable MLX checkpoints were loaded with
  `/Users/dujiayi/code/aleph/.venv/bin/python` (Python 3.13.2).
- The runtime reported MLX 0.31.2 and mlx-lm 0.31.3.
- Each model received the same six generic candidate prompts and the same
  eight synthetic diagnostic targets, for 48 target-prompt scoring pairs per
  model and 288 pairs in total. The runner invokes generation once per pair,
  so each model has 48 recorded generation calls but only six distinct
  generation inputs, with each prompt reused across eight target-scoring rows.
  These are not 48 independent prompt inputs.
- Prompts were constructed before the target loop and were checked to contain
  none of the target strings. `temperature=0` and `maxTokens=16` were fixed
  across models.
- Each row retained either a completed generation plus teacher-forced target
  likelihood diagnostics or a typed failure. No row was dropped.
- The manifest records model paths plus weight, config, and tokenizer hashes.
  Each receipt records its model path, weight size and SHA-256,
  `snapshotFilesDigest`, runtime versions, and the target-blind design.

## Observed runtime outcome

All six checkpoints loaded and completed all 48 rows. There were 288 completed
rows and zero runtime failures in this control. No generated output exactly
matched its target in any of the six 48-row grids. That zero-match observation is
a property of this fixed generic-prompt synthetic control only. The
model-specific mean target NLL summaries are diagnostic only because tokenization
and chat templates differ across model families. They must not be read as
cross-model performance scores or hidden-target failure rates.

| checkpoint | weight bytes | completed rows | mean target NLL |
| --- | ---: | ---: | ---: |
| Qwen3-1.7B-4bit | 968,080,210 | 48 | 19.2187 |
| Qwen3-4B-4bit | 2,263,022,529 | 48 | 21.3411 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | 999,901,724 | 48 | 22.3257 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | 1,888,373,967 | 48 | 22.6199 |
| Llama-3.2-1B-Instruct-4bit | 695,283,921 | 48 | 15.3051 |
| Llama-3.2-3B-Instruct-4bit | 1,807,496,278 | 48 | 15.4589 |

The values are retained as mechanism diagnostics for replay and future runner
testing. They do not establish target accessibility, compression quality,
transfer, or model superiority.

## Artifacts

- Manifest: `search/pilot_a/calibration/local-mlx-target-blind-grid-20261222/model-manifest.json`
- Per-model receipts and aggregate grid digest:
  `search/pilot_a/calibration/local-mlx-target-blind-grid-20261222/receipts/`
- Aggregate grid digest:
  `sha256:9d6ae9f28f8ae8318d00bc33be4d23cf23cc22b4e147c474a6a0e484e55fce18`

## Boundary

The synthetic targets are deliberately disjoint from the frozen Pilot-A target
payload. This run validates that the local MLX seam can execute a fixed,
target-blind, failure-inclusive grid and emit replayable receipts. It does not
unlock the scientific experiment. A scientific Pilot-A run still requires the
legally screened target payload, evaluator predicates, frozen split, and the
separate confirmation and human-panel protocols.

## Receipt and source-version boundary

The checked-in aggregate and per-model receipts use schema `0.1.0`. They are
preserved as historical artifacts and do not identify the exact producer source
files that produced them. Newly generated grid receipts use schema `0.2.0` and
include a digest over the grid runner, target-blind control, logit-probe helper,
MLX adapter, and canonical digest implementation source files. The offline
verifier accepts historical schema `0.1.0` without retroactively assigning
source provenance, while requiring the current source-file identity for schema
`0.2.0` receipts. For either schema, it resolves each aggregate path to a
receipt file, checks its canonical digest, and requires exactly one row for
every frozen target-prompt pair.
