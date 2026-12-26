# Qwen3-4B finite-grammar replay

## Evidence boundary

This is a read-only, synthetic-only replay of the checked-in finite-grammar calibration
artifact. It is calibration and runtime-consistency evidence only. It is excluded from
the protected scientific denominator and must not be used to rank models or claim
cross-model superiority.

## Artifact identities

- Replay receipt: `/tmp/aleph-qwen3-4b-finite-replay-20261222.json`
- Replay receipt SHA-256: `sha256:114866a4d07b0bf10c436df75be55ede111aa3c47c1ed04576f9de35b06fe0f5`
- Source artifact: `search/pilot_a/calibration/aleph-qwen3-4b-finite-calibration-20261222.json`
- Source artifact SHA-256: `sha256:415f756444623fe6d98563855e6ec5a0a17275204856ab836f22671f18b65e27`
- Source artifact digest: `sha256:4b72ef0d7dffd96e8bda4c847297ad0e98db2c5f9dcc588fdf918986be53dd98`
- Replay schema: `aleph-qwen3-4b-finite-calibration-replay/0.1.0`
- Source commit recorded in the calibration artifact: `3ae755dd74725c19fb8abc0b70515dc7bb5916c4`

## Runtime and comparison

The replay used `mlx-community/Qwen3-4B-4bit` from the pinned Full Moon model
path, `mlx_lm=0.31.3`, temperature `0`, and `maxTokens=8`. The temporary replay
receipt does not record a separate MLX package version. It contains 48 rows and
one exact-match row. The summed row wall time was `35.119478` seconds. A direct
comparison with the checked-in calibration rows produced `diff_count=0` for the
recorded output, match, and token fields.

The matching row is a calibration observation under the exact-normalized-UTF8
predicate. It does not establish a benchmark score, optimizer result, model
ranking, natural-task generalization, or population reliability.
