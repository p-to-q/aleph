# MiniCPM5 local MLX logit calibration

**Date:** 2026-12-26
**Status:** synthetic-only mechanism calibration. This artifact is retained for reproducibility and hypothesis generation. It is outside every Pilot-A scientific denominator and does not support model ranking, transfer, or population claims.

## Artifact

`search/pilot_a/calibration/local-mlx-logit-20261226/minicpm5-2b.json`

The artifact contains 48 owner-authored synthetic rows over six prefixes and eight targets. It records teacher-forced target-token negative log likelihoods, first-token ranks and top-five candidates under the model tokenizer chat template. The run used the pinned local MLX snapshot `mlx-community/MiniCPM5-2B-chat-mlx-4bit` at snapshot `813f0481cfbef1e95f529c52fa6300788022247b`, based on `openbmb/MiniCPM5-2B` revision `d51d4c66ed6602a87bb6db31e61f0517e04cac22`, and model-file SHA-256 `c207798696a4a454e7ac211b25227625466c693335941cee8904fb922f295cc1`. The model file is 1,416,035,216 bytes. Hub metadata lists Apache-2.0 for both repositories. At both pinned revisions, every local tracked snapshot file matched its Hub Git blob OID or LFS SHA-256. The artifact records `mlx-lm` 0.31.3 and MLX 0.31.2 in the selected interpreter.

The canonical artifact digest is `sha256:a470a410cb7265d68d499ecd6c69f9860cd59036f90be79e42721c67a8914b87`. The checked-in JSON raw-byte SHA-256 is `b5851a0066e80a71a59b69cab66751dabe783d17f9ae7f629ceb9ea13017b50f`. It is distinct from the self-excluding artifact digest.

The exact Hub revisions and file metadata were read through the public Hugging Face model API with `blobs=true`; no model payload was fetched during this verification. The local weight bytes match the API LFS SHA-256, and the local README, chat template, config, conversion metadata, generation config, safetensors index, tokenizer, and tokenizer config match the listed Git blob IDs.

## Observed calibration summary

The run has 48 rows. The first target token is top-1 in 9 rows, the mean of row-level mean target NLL is 5.038999, and the median first-token rank is 10. A second execution under the same pinned snapshot and interpreter exactly reproduced the design, model identity, runtime, summary, and all 48 rows. The top-level artifact digest differs between executions because the `createdAt` field is included in the self-excluding payload. These values describe this synthetic teacher-forced grid only.

## Boundary

This is a local mechanism diagnostic. It does not measure sampled exact-match behavior, optimizer quality, natural-task performance, generalization, causal circuitry, or cross-model transfer. The model snapshot and artifact identity are fixed for replay, but no independent scientific cohort, protected payload, human evaluation, or budget-matched benchmark is supplied by this calibration.
