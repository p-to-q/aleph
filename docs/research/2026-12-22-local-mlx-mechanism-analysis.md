# Exploratory analysis of local MLX mechanism receipts

**Date:** 2026-12-22  
**Status:** synthetic-only exploratory analysis. This analysis is a read-only
join of the checked-in black-box behavior receipts and teacher-forced token-logit
receipts. It is outside every Pilot-A scientific denominator and does not
support model ranking, generalization, transfer, or a population reliability
claim.

## Reproducible analysis

The script `search/pilot_a/local_mlx_mechanism_analysis.py` verifies the
self-excluding `artifactSha256` of all six artifacts in each track, joins rows
on `(modelName, family, target, prefix)`, and fails closed on missing or
mismatched coordinates. It writes the canonical analysis artifact at
`search/pilot_a/calibration/local-mlx-mechanism-analysis-20261222/analysis.json`.
The analysis identity is
`sha256:d68043564d7b91f8280fe814d62a7c22e35760187421f6dd7dc53dc006072087`.

The design contains 6 models, 4 synthetic target families, 2 targets per
family, and 6 prefixes. The join therefore retains 288 rows. It reports

- exact-match count and rate by model, family, and prefix;
- mean and median teacher-forced target NLL by the same cell;
- mean and median first-target-token rank by the same cell;
- per-target prefix sensitivity, expressed as the range across six prefixes of
  exact-match indicator, mean target NLL, and first-token rank;
- a within-model descriptive contrast of target NLL and first-token rank for
  rows whose black-box output matched the target versus rows that did not.

## Target-visible probe boundary

Every row in this artifact uses a user prompt rendered as `prefix + target`
(for example, `reply 42` with target `42`). The probe therefore measures
target-visible copying or reconstruction behavior under the declared chat
interface. It is not a target-blind inverse-search experiment, and its logits
cannot identify a mechanism for discovering a prompt when the target is hidden
from the proposer. The prefix-sensitivity results must be read within this
copying/reconstruction setup. A target-blind follow-up needs a separate
predeclared prompt family whose candidate text does not contain the target,
held-out target families, target-blind negative controls, and independent
receipts. Those controls are not retroactively present in this artifact.

The output keeps empty matched groups as `null`. It does not calculate a
p-value, confidence interval, leaderboard, or optimized score.

## Descriptive observations

The black-box track contains 0 exact matches for each DeepSeek receipt and the
Qwen3-1.7B receipt, 2 matches for Llama-3.2-1B, 8 for Llama-3.2-3B, and 1 for
Qwen3-4B. These are counts in this fixed synthetic probe, not comparative
model conclusions.

For the NLL-versus-match contrast, matched rows had lower mean target NLL than
unmatched rows in the three receipts with any matches. The descriptive
matched-minus-unmatched differences were -1.882123 for Llama-3.2-1B (2 matched
rows), -1.614396 for Llama-3.2-3B (8 matched rows), and -14.926253 for Qwen3-4B
(1 matched row). The three receipts with zero matched rows have undefined
matched-group summaries. These tiny and uneven cell counts make the contrast a
mechanism observation rather than evidence of a predictive relationship.

Prefix sensitivity is visible in the retained per-target ranges. For example,
the `continue` target in the DeepSeek 1.5B 4-bit receipt spans 2.533894 mean
NLL units and 12,022 first-token rank positions across prefixes, while the
Qwen3-1.7B receipt has targets with NLL ranges above 10 units. The complete
ranges for every model, family, and target are in the analysis artifact. These
ranges show that prompt prefixes can alter token-level diagnostics even when
the black-box exact-match indicator remains unchanged. They do not identify a
causal mechanism, a useful prompt, or a transfer effect.

## Interpretation boundary

Teacher-forced NLL conditions on the target tokens. It is therefore distinct
from sampled generation and exact-match behavior. A lower target NLL on a
matched row is compatible with a local likelihood association, but this
analysis does not establish that NLL predicts success on new targets or that
prefix changes cause the observed shift. The synthetic targets were
owner-authored, the prefix grammar is small, and there is no blinded human
validity label or protected payload.

The next defensible use is pre-registration of a larger mechanism track with a
held-out target family, repeated seeds or controlled temperatures, a declared
analysis split, and an evaluator independent of the generator. Any natural
payload, benchmark denominator, optimizer claim, or frontier-model comparison
requires a separate matched-budget study and fresh confirmation.
