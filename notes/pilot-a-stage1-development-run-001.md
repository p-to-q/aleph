# Pilot-A Stage-1 development run 001

Status is a controlled local-model calibration run. It is not a benchmark score,
cross-model result, or generalization claim.

## Frozen inputs

- Target set `pilot-a-stage1-targets-v1`, digest
  `sha256:965ae1830ad210b8c0c52cfa70979f6a0cc90dc87f032e96ee3fd2612e16450e`
- Split `development` only, 16 targets balanced across four task strata
- Model `mlx-community/Qwen3-1.7B-4bit`
- Revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`
- MLX `0.31.2`, mlx-lm `0.31.3`, Python `3.13.2`
- Seed `pilot-a-stage1-development-v1`
- Scientific denominator disabled

## Execution

The run was executed from the clean integration worktree with

```text
PYTHONPATH=. /Users/dujiayi/code/aleph/search/.venv/bin/python /private/tmp/run_stage1_development16.py
```

The append-only output root is
`/private/tmp/aleph-pilot-a-stage1-development-001/`. Every target has a
binding receipt and source, output, and evaluator sidecars. The replay parser
verified all completed target directories during the run.

## Recorded observations

- Runner rows: 16 completed, 0 blocked, 0 failed, 0 unsupported.
- Evaluator receipts: 7 pass and 9 fail. Evaluator failures remain inside
  completed rows with reliability 0 and were not dropped.
- Decoder usage totals: 1,403 input tokens, 398 output tokens, 16 samples.
- Stratum pass counts were behavior 3/4, boundary control 4/4, exact
  reconstruction 0/4, and structured constraint 0/4.

These are descriptive observations of this owner-authored controlled bundle.
They do not establish model quality, a compression advantage, a benchmark
ranking, transfer, or natural-task performance. Confirmation and held-out
splits were not run. The analysis contract now binds the private-record digest
and the distinct full-metadata digest as separate identities, so the existing
append-only receipts produce a replayable model-free development analysis at
`/private/tmp/aleph-pilot-a-stage1-development-001/stage1-development-analysis.json`.
The analysis remains explicitly non-scientific and cannot substitute for fresh
confirmation, matched baselines, or held-out evaluation.
