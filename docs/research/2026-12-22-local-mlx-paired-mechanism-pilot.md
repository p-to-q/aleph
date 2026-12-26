# Historical Qwen3-1.7B paired MLX prompt-sensitivity pilot

This note preserves the earlier single-model Qwen3-1.7B-4bit receipt sequence. Those artifacts are synthetic-only and excluded from every scientific denominator. The source-bound six-checkpoint rerun and tokenization correction are documented in [`2026-12-23-local-mlx-interpretability-preexperiment.md`](2026-12-23-local-mlx-interpretability-preexperiment.md). The earlier 0.3.0 Qwen receipt remains valid for its historical producer source, but it is not a substitute for the corrected all-model 0.4.0 receipts.

## Design and units

The target set contains eight synthetic strings (`42`, `17`, `red`, `blue`, `stop`, `continue`, `north`, `south`). The six fixed prefix conditions are empty, `reply`, `answer`, `output`, `respond with`, and `emit the token`. All generation uses temperature zero and a 16-token maximum.

The artifact separates unique prompt-generation units from target-evaluation pairs.

- The target-visible arm has 48 unique prompts, one for each prefix and target. It is an explicit copy-control behavior readout. Teacher-forced NLL and rank are not computed for this arm.
- The target-blind prefix arm has six unique prompts formed by each prefix plus the same suffix, `a single token`. The empty-prefix condition is the suffix-only baseline. Each generated output is evaluated against all eight targets, yielding 48 target-evaluation pairs.
- The target-blind generic arm has one fixed prompt, `Please provide one concise token.` Its single generation is evaluated against all eight targets, yielding eight target-evaluation pairs. This is a descriptive generic baseline and does not identify the causal effect of removing a prefix.

The run therefore contains 55 unique generation units and 104 target-evaluation pairs. Target-evaluation pairs reuse a generation within each target-blind prompt and are not independent generation replicates. Teacher-forced target NLL and first-token rank are recorded only for the 56 blind prompt-target pairs. Before scoring, the runner checks that tokenizing the rendered context concatenated with the target exactly equals context token IDs followed by target token IDs. Unsupported tokenization boundaries remain typed diagnostic failures. Context IDs, target IDs and start position, raw context digest, rendered-context digest, and chat-template identity are retained.

Blind prompts are checked against every declared target before generation. Generation rows retain the prompt token count, generated text and token IDs, termination reason, wall time, and typed failure information. Each target-evaluation pair binds an independent exact-evaluator receipt. MLX adapter generation calls and teacher-forced calls are counted separately. Token-level model forward counts are unknown because the generation library may perform multiple forwards per stream.

## Latest source-bound Qwen execution receipt

Artifact: `search/pilot_a/calibration/local-mlx-paired-mechanism-20261222/qwen3-1p7b-v4.json`

- Schema: `aleph-local-mlx-paired-mechanism/0.3.0`
- Self-excluding receipt digest: `sha256:f981e0d101cab286b75c92874cdb7e16e3846f74e155a2552be35a1e31c5c033`
- Raw-file SHA-256: `sha256:02981e1237800759d3b321394917842199d66b90f74dca3865310f64de3d6220`
- Model weight SHA-256: `sha256:0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f`
- 55 generation units and 104 target-evaluation pairs completed with no generation or evaluation failures.
- All 56 blind teacher-forced diagnostics completed. All 104 exact-match evaluations were false.
- The target-visible arm stopped at the token cap for 47 of 48 prompts. The target-blind prefix arm stopped at EOS for five prompts and at the cap for the suffix-only prompt. The generic prompt stopped at EOS.
- Runtime pins were MLX `0.31.2`, `mlx-lm` `0.31.3`, and Qwen3-1.7B-4bit revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e`.
- Producer identity is `sha256:5856bf63240c413cf131fab74672d94b43f8fd2664ab2d24c8371025166471b0`, binding the paired runner, target/logit probe, controlled evaluator, MLX adapter, and canonical digest implementation. `--check-source` recomputes that source identity without loading MLX.
- V4 is a fresh replay of v3. All 104 evaluation rows and every generation field other than wall time are identical; all 55 generation wall-time values differ. The paired v3 receipt has no producer-source field, so it remains historical self-integrity evidence rather than the source-bound run.

## Local likelihood observation

For each target-blind prefix, the same eight synthetic target strings are scored under
teacher-forcing. The suffix-only prompt `a single token` is the paired reference. Mean NLL averages
the eight per-target mean token NLLs. Median rank is the median first-target-token rank. The two
`better` columns count strings with lower NLL or lower rank than the suffix-only reference.

| Target-blind condition | Mean target NLL | Median first-token rank | Lower NLL vs suffix-only | Lower rank vs suffix-only | Target token in top five |
|---|---:|---:|---:|---:|---:|
| Suffix only | 22.2137 | 103,490.5 | reference | reference | 0/8 |
| `reply` + suffix | 16.6954 | 17,582.5 | 7/8 | 8/8 | 0/8 |
| `answer` + suffix | 16.3337 | 8,178.0 | 7/8 | 8/8 | 0/8 |
| `output` + suffix | 15.9488 | 3,185.5 | 8/8 | 8/8 | 1/8 |
| `respond with` + suffix | 17.1999 | 7,180.0 | 7/8 | 8/8 | 0/8 |
| `emit the token` + suffix | 21.5896 | 32,699.5 | 5/8 | 8/8 | 0/8 |
| Generic neutral prompt | 18.6614 | 6,693.0 | not a prefix contrast | not a prefix contrast | 0/8 |

Within this finite grid, each added prefix moves the first target token to a better rank for all
eight strings relative to the suffix-only condition. Four prefixes lower mean target NLL for at
least seven of eight strings. The `output` prefix has the lowest observed mean NLL and the only
target token appearing in a top-five list. Yet no generated output exactly matches any of the 104
target-evaluation pairs, and the visible copy-control outputs also fail the exact predicate. These
are descriptions of this model's response to these prompt strings. They do not demonstrate
reverse-search capability, useful prompt compression, a general relation between NLL and success,
or an internal causal mechanism. The eight strings do not constitute independent source families.

“Design-valid execution” means that the fixed generation and pair plans, evaluator receipts,
tokenization-boundary checks, failure-inclusive states, and self-excluding digest replayed
successfully. The verifier checks receipt integrity and internal bindings. It cannot independently
regenerate MLX logits from the receipt alone. The output and NLL/rank fields remain synthetic-only
exploratory observations. No activations, attention patterns, or circuit-level interventions were
measured.

Recheck the receipt from the repository root with the standard-library verifier:

```sh
python3 -m search.pilot_a.verify_local_mlx_paired_receipt \
  search/pilot_a/calibration/local-mlx-paired-mechanism-20261222/qwen3-1p7b-v4.json \
  --raw-sha256 sha256:02981e1237800759d3b321394917842199d66b90f74dca3865310f64de3d6220 \
  --check-source
```

The fresh Qwen-only run used the pinned interpreter and local snapshot. The verifier does not load
the model or recompute model scores. The later six-checkpoint pre-experiment binds a corrected
BOS-aware prompt-tokenization rule and separately records sampled generation IDs and
re-tokenized detokenized text IDs.

The paired target checks do not increase the number of generation units, and local model
diagnostics should not be compared numerically across different tokenizers or model families.

## Earlier corrected v2 receipt

Artifact: `search/pilot_a/calibration/local-mlx-paired-mechanism-20261222/qwen3-1p7b-v2.json`

- Self-excluding receipt digest: `sha256:c8db0f1bb45c268f9810105e3ab52531d30f82cb3f4e2ec4fce0704ca0ff3d9a`
- Raw-file SHA-256: `sha256:e6fb1827280044c233864c65907f6a6739791bf29728750bb068882ee95f026a`
- V2 and v3 use schema 0.2.0, which does not bind producer-source identity. Their raw bytes and
  internal receipt/evaluator/row bindings still pass the offline verifier. They have the same 55
  generation units, 104 evaluation pairs, and outputs as v4, except for generation wall time.
  Neither is confirmatory or scientific evidence.

## Superseded first artifact

The earlier `qwen3-1p7b.json` receipt is retained unchanged as historical evidence. It used 144 repeated generation calls for cells that represented only 60 unique prompts and computed visible-arm NLL/rank after placing the target in both context and continuation. Its receipt digest remains valid for byte integrity, but its NLL/rank values and row counts are invalid for interpretation under the corrected design. It must not be combined with or substituted for the v2, v3, or v4 receipts.
