# Full Moon local-model preflight and Qwen finite calibration

**Date:** 2026-12-22
**Status:** synthetic-only calibration and runtime evidence. No scientific denominator, benchmark score, cross-model claim, or population claim is created here.

## Immutable artifacts

The three checked-in JSON artifacts are copied byte-for-byte from the owner-provided `/tmp` outputs. Their artifact identities remain the fields recorded inside the files.

- `search/pilot_a/calibration/aleph-fullmoon-preflight-20261222-v2.json`
  - schema `aleph-fullmoon-model-preflight/0.2.0`
  - artifact digest `sha256:5a694f3a55ac5a0ebf4711c78fb2bbbc8e58edd11d730ec99d01da52817ebf76`
  - Python 3.13.2 on macOS arm64, `mlx-lm 0.31.3`
  - five locally present MLX checkpoints loaded and completed one bounded generation: Qwen3-4B-4bit, DeepSeek-R1-Distill-Qwen-1.5B-4bit, DeepSeek-R1-Distill-Qwen-1.5B-8bit, Llama-3.2-3B-Instruct-4bit, and Llama-3.2-1B-Instruct-4bit.

- `search/pilot_a/calibration/aleph-qwen3-1p7b-finite-calibration-20261222.json`
  - artifact digest `sha256:641e24ade3e3ee5aa2201920c49263841b743b2180531a2ba603774593f9f901`
  - 48 failure-inclusive rows over four synthetic families, `matched=0/48`
  - pinned model path `/Users/dujiayi/.cache/huggingface/hub/models--mlx-community--Qwen3-1.7B-4bit/snapshots/3b1b1768f8f8cf8351c712464f906e86c2b8269e`

- `search/pilot_a/calibration/aleph-qwen3-4b-finite-calibration-20261222.json`
  - artifact digest `sha256:4b72ef0d7dffd96e8bda4c847297ad0e98db2c5f9dcc588fdf918986be53dd98`
  - 48 failure-inclusive rows over the same four synthetic families, `matched=1/48`
  - local model path `/Users/dujiayi/Library/Containers/me.mainfra.fullmoon/Data/Documents/huggingface/models/mlx-community/Qwen3-4B-4bit`

Both finite-calibration artifacts declare `scientificUse=false` and `syntheticOnly=true`. They use the same finite grammar, exact-normalized UTF-8 evaluator, pinned Qwen3 chat template, temperature 0, and eight-token output cap. The 1.7B and 4B rows are protocol calibration only. The 0/48 versus 1/48 difference cannot support a model ranking, a compression result, or a generalization claim.

## Interface correction

The first preflight attempt passed a temporary path argument to an interface that accepts the model specification through its configured invocation. That produced an interface-usage failure before model evidence was collected. The corrected run used the supported invocation and recorded successful load and bounded generation for all five locally present checkpoints. This is an execution correction, not a model result.

## Evidence boundary

The preflight establishes local file presence and loadability under the recorded MLX-LM runtime. It does not establish model provenance beyond the supplied local paths and file hashes, legal suitability of any target payload, evaluator validity, contamination status, or scientific readiness. The finite grammar bundle is synthetic and remains excluded from the natural scientific cohort and all benchmark denominators.
