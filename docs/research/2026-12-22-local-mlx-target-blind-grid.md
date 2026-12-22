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

## Llama 3.2 1B receipt refresh

On the subsequent local snapshot labeled 2026-12-23, the Llama-3.2-1B-Instruct-4bit
target-blind grid was run again with the same six generic prompts, eight synthetic
targets, row order, `maxTokens=16`, and declared target-blind design. The prior
2026-12-22 receipt is retained byte-for-byte. The refresh is a separate receipt,
not a replacement or a seventh checkpoint.

| Receipt | Rows | Runtime completion | Exact generated-text match to target | Prompt target leak check |
|---|---:|---:|---:|---|
| Historical 2026-12-22 | 48 | 48 completed, 0 runtime failures | 0 matches, 48 non-matches | 48/48 declared target-blind, 0 target strings in candidate prompts |
| Refresh 2026-12-23 | 48 | 48 completed, 0 runtime failures | 0 matches, 48 non-matches | 48/48 declared target-blind, 0 target strings in candidate prompts |

The comparisons are descriptive. Both receipts bind the same model name, model
weight byte count (695,283,921), and model-file SHA-256
`sha256:35e396644bca888eec399f9c0f843ec7fa78b8f8c5e06841661be62b4edf96dd`.
However, their `runtime.snapshotFilesDigest` values differ. The old value is
`sha256:e106dc3b08ac5269b8844e284d22e1f98a3fb068b0b6b49153232c7d69f2919c`
and the refresh value is
`sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7`.
Both report `modelRevision` and `tokenizerRevision` as `local-path-unpinned`.
The weight identity matches, while the complete snapshot identity does not.
The present receipts do not identify which snapshot file or files account for
that digest difference.

Rows align by the unchanged `(target, candidatePrompt)` keys. Generated text
and output token IDs differ in 8/48 rows, all eight rows using the prompt
“Please provide one concise token.” The other 40 generated texts and token-ID
sequences match. Target-token IDs, target-token strings, prompt-token counts,
maximum-token setting, and runtime status match in all 48 aligned rows. The
target NLL arrays, mean target NLL, first-token rank, first-token top-five
diagnostics, and per-row wall times differ in all 48 rows. Average mean target
NLL changes from 15.305139 to 15.291184, average first-token rank from
108,051.83 to 107,297.67, and average wall time from 0.522065 to 0.311329
seconds. These differences remain unexplained. The snapshot mismatch means the
pair must not be described as an exact same-snapshot repeatability test, and
the diagnostic shifts have no causal interpretation.

Receipt hashes were independently recomputed with the repository canonicalizer.
The old receipt has raw SHA-256
`sha256:a014b781442e677c3ac2afe94da0f67caa76b79a1e7cde649a55d0cc0536b223`
and canonical receipt digest
`sha256:132059f5bc47687e0ba372a124fe64a3f86503500910a9e81b31250be1e52688`.
The refresh receipt has raw SHA-256
`sha256:2456815ad87a0ba51d6eea3bfbee82cfdf402db9e95a1954208a7f58f2c5cee9`
and canonical receipt digest
`sha256:f7efd2710d8870450346875a0df0039a0c7cc5211d75295d18a81092a6965bd2`.
The supplied single-model aggregate grid is preserved as `grid-source.json`.
Because its output pointer names a temporary `/tmp` location, a portable
`grid.json` copy uses a repository-relative receipt path and has its aggregate
digest recomputed. The copied grid binds the same receipt digest.

The historical six-model `grid.json` has raw-file SHA-256
`sha256:af92c236b263b166304b50095886d780f20076be15697c8fe2247aab65048fb9` and
recomputed canonical aggregate digest
`sha256:9d6ae9f28f8ae8318d00bc33be4d23cf23cc22b4e147c474a6a0e484e55fce18`.
The supplied refresh aggregate has raw SHA-256
`sha256:c03b2b201e700f3562d65cdb03ec6e7d91b55474c284e1215597a770119ab468` and
canonical digest
`sha256:e8ef21c398e3d1c5545c3d2604880654d4396d3bf5c0ab04d72475139b67d697`.
The portable normalized aggregate has raw SHA-256
`sha256:311e92f013da43d60e49b1d41d9152fc82a0d474efab1c7f603aa3d7874eb296`
and recomputed canonical digest
`sha256:86d30b43d50d367ac4a0abf9faef04accc3558b2431bfb03db29c48ff683ba4d`.
The row-comparison JSON has raw SHA-256
`sha256:6949c01352d9446d10612f4b527d4754e446ac21859a3c0bd4cc779b7209a7fa`
and canonical digest
`sha256:7b91bb828d27f73e38f971908e9c069314acacf7df0fb353d2854a4d2066ebc7`.

The receipt and comparison artifacts are under
`search/pilot_a/calibration/local-mlx-target-blind-grid-refresh-20261223/receipts/`.
`old-new-comparison.json` retains aligned per-row outputs and diagnostic values.
This remains a synthetic target-blind negative control. The two zero-match
counts are properties of these fixed prompts and targets only. They are not
reliability estimates, model comparisons, or scientific Pilot-A observations.
