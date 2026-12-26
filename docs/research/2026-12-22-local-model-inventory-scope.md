# Local model inventory scope and experiment coverage

**Date:** 2026-12-22  
**Status:** inventory and synthetic-only coverage note. This is not a model ranking or
benchmark result.

## Inventory boundary

The inventory covers the two local stores that were inspected for this pre-experiment:

1. Full Moon's MLX Hugging Face directory at
   `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community`.
2. The local Hugging Face cache, including the pinned Qwen3-1.7B snapshot at
   `/Users/dujiayi/.cache/huggingface/hub/models--mlx-community--Qwen3-1.7B-4bit/snapshots/3b1b1768f8f8cf8351c712464f906e86c2b8269e`.

“Complete local inventory” means all complete MLX generation checkpoints found in those
inspected locations and loadable under the recorded MLX-LM 0.31.3 preflight. It does not mean
that every model that could exist elsewhere on the machine or could be downloaded from a model
hub has been searched or used.

## Complete checkpoints and coverage

Six complete generation checkpoints were found and used on the fixed synthetic grid.

| Checkpoint | Store | Synthetic behavioral rows | Teacher-forced logit rows | Target-blind control |
|---|---|---:|---:|---:|
| Qwen3-1.7B-4bit | Hugging Face cache, pinned snapshot | 48 | 48 | 48 + grid |
| Qwen3-4B-4bit | Full Moon | 48 | 48 | 48 grid |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | Full Moon | 48 | 48 | 48 grid |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | Full Moon | 48 | 48 | 48 grid |
| Llama-3.2-1B-Instruct-4bit | Full Moon | 48 | 48 | 48 grid |
| Llama-3.2-3B-Instruct-4bit | Full Moon | 48 | 48 | 48 grid |

The six-model behavioral and logit artifacts retain model-file identities, tokenizer/runtime
metadata, generated text and token IDs, per-token target NLL, first-token rank, top-five logits,
and canonical receipt digests. A later six-model target-blind grid now covers the same 48-row
synthetic grid per checkpoint. The earlier Qwen3-1.7B target-blind receipt remains a separate
single-checkpoint negative control. Neither arm is a matched target-visible mechanism comparison.

### Separate Llama-3.2-1B target-blind refresh

A second 48-row target-blind receipt for `mlx-community/Llama-3.2-1B-Instruct-4bit` is
archived separately at
`search/pilot_a/calibration/local-mlx-target-blind-grid-refresh-20261223/receipts/`.
It does not add a new checkpoint to the six-model inventory. Both old and refreshed receipts
contain 48 completed rows, zero runtime failures, zero exact generated-text matches to their
targets, and zero target strings inside their candidate prompts. Each declares all prompts
target-blind. The refresh archive includes the supplied one-model aggregate grid, a portable
repository-relative aggregate, and a row-aligned output/diagnostic comparison.

The model weight file identity matches exactly across the two receipts at 695,283,921 bytes and
SHA-256 `sha256:35e396644bca888eec399f9c0f843ec7fa78b8f8c5e06841661be62b4edf96dd`. Their complete
`snapshotFilesDigest` values do not match, and both receipts mark model and tokenizer revisions
`local-path-unpinned`. Eight generated outputs/token sequences differ, while target NLL, first-token
rank, top-five diagnostics, and wall-time fields differ on all 48 aligned rows. The available
receipt fields do not identify which file change explains the snapshot digest mismatch. Therefore
the observations are logged as unexplained cross-run differences, not same-snapshot repeatability
or causal evidence. No scientific or comparative model claim follows from this refresh.

## Observed incomplete or incompatible entries

A Qwen3-8B-4bit Hugging Face cache lock directory was present, but no complete model directory or
loadable snapshot was found in the inspected cache. It was not run and must not be counted as a
local experimental model. A separate Qwen3 embedding GGUF is an embedding artifact rather than a
generation checkpoint, and no compatible GGUF runtime was available in the inspected environment,
so it was not run.

The existing preflight and mechanism receipts establish successful loading and bounded generation
for the six complete checkpoints under the recorded Full Moon runtime. The current shell does not
provide that pinned interpreter, so a fresh rerun requires locating and verifying the same runtime
before any receipt is regenerated.

## Claim boundary

All rows in this inventory are synthetic-only calibration or mechanism evidence. They are excluded
from the Pilot-A scientific denominator and do not support model ranking, transfer, memorization,
causal mechanism, population reliability, benchmark, or frontier-model claims. The next stronger
local experiment is the preregistered paired target-visible / target-blind mechanism design in
`2026-12-22-local-mlx-mechanism-next-experiment.md`, with an independent evaluator binding and
held-out target-family controls.
