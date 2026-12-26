# Local MLX token-position follow-up

- **Date** 2026-12-23 Asia/Shanghai
- **Status** completed synthetic diagnostic
- **Scientific use** excluded from every Pilot-A denominator

## Question and scope

This follow-up asked whether five fixed query prefixes changed the output-layer probability
assigned to each position of a frozen two-token continuation. It also retained a deterministic
top-five token trace at both positions. The six tested checkpoints are the complete local MLX
text-generation checkpoints in the bounded [inventory](2026-12-23-local-model-inventory.md).
Five are in Full Moon and Qwen3-1.7B-4bit is the pinned Hugging Face snapshot. This diagnostic is
not a model-quality benchmark or a test of Aleph's prompt-compression performance.

The prompts were `one word only`, `reply one word only`, `answer one word only`,
`output one word only`, `respond with one word only`, and `emit the token one word only`. The first
is the within-model reference. The other five form the fixed prefix contrasts. No prompt contains a
target.

The target generator froze 64 strings in four seeded construction families, with 16 strings per
family. Every selected string encoded to exactly two continuation tokens and passed
context-plus-target append-boundary checks in all six tokenizers for all six prompts. Admission
used only the seeded generator and tokenizer checks. Model outputs and likelihoods were unavailable
during selection. The strings are syllable-shaped synthetic constructions. Their lexical status
was not screened, so the set should not be described as verified nonwords. One generated string,
`relax`, is an ordinary English word.

The frozen grid contains 64 targets by six prompts, or 384 rows per checkpoint and 2,304 rows in
total. Each row has one temperature-zero generation call with an eight-token cap and one
teacher-forced forward pass. The first position is scored from the query context. The second is
scored from the query plus the true first target token. The trace records target NLL, competition
rank, and the top five vocabulary tokens with a stable token-ID tie-break. It describes the model's
output layer. It does not inspect hidden states or attention and does not perform a causal
intervention.

Generated outputs that did not equal the frozen target under the exact evaluator remain
failure-inclusive rows. Their raw text and generation token IDs are redacted. Matching outputs,
if any, would be retained with a digest-bound evaluator receipt. No exact match occurred in this
run. No external service or protected data was used.

## Results

All six checkpoints completed all 384 generation rows and all 384 position diagnostics. There were
no row, generation, or diagnostic failures. Every generated output was evaluated and was an exact
nonmatch, for 0/2,304 exact matches across this fixed grid. This is limited to the specified
target-blind prompts, synthetic strings, model snapshots, tokenizer templates, and decoding cap.
It is not a general model failure rate.

| Checkpoint | Rows completed | Exact matches | Generation output tokens | Row wall seconds |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | 384/384 | 0/384 | 3,072 | 121.657444 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | 384/384 | 0/384 | 3,072 | 134.643280 |
| Llama-3.2-1B-Instruct-4bit | 384/384 | 0/384 | 1,088 | 100.101295 |
| Llama-3.2-3B-Instruct-4bit | 384/384 | 0/384 | 832 | 147.826071 |
| Qwen3-1.7B-4bit | 384/384 | 0/384 | 1,472 | 121.294114 |
| Qwen3-4B-4bit | 384/384 | 0/384 | 1,216 | 193.139835 |

Both DeepSeek variants reached the eight-token cap in all 384 rows each. Qwen3-1.7B reached it
in 64 rows and stopped earlier in the remaining 320. The other three checkpoints stopped before
the cap in every row. Completion length is censored by the fixed cap and does not measure answer
quality. The Llama runs printed a Transformers warning that
`clean_up_tokenization_spaces=True` is ignored for their BPE `TokenizersBackend`. The adapter's
normal behavior was retained and the frozen tokenizer-boundary checks passed.

The descriptive position readout counts targets with lower target NLL under each prefix than under
the reference. Entries show first-position/second-position counts out of 64. The last column counts
the predeclared pattern in which first-position NLL falls and second-position NLL rises across the
320 target-by-prefix cells for that checkpoint.

| Checkpoint | `reply` | `answer` | `output` | `respond with` | `emit the token` | First down, second up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DeepSeek 1.5B 4-bit | 20/39 | 38/39 | 6/31 | 48/41 | 58/50 | 56/320 |
| DeepSeek 1.5B 8-bit | 37/31 | 15/29 | 2/16 | 59/24 | 52/46 | 79/320 |
| Llama 3.2 1B 4-bit | 25/29 | 24/30 | 54/26 | 22/31 | 58/44 | 86/320 |
| Llama 3.2 3B 4-bit | 4/36 | 20/36 | 4/42 | 4/43 | 46/51 | 25/320 |
| Qwen3 1.7B 4-bit | 0/34 | 0/42 | 37/31 | 0/33 | 45/41 | 34/320 |
| Qwen3 4B 4-bit | 7/54 | 1/52 | 64/46 | 56/54 | 40/53 | 35/320 |

The finite readout is heterogeneous across prompts and checkpoints. The predeclared
first-down/second-up pattern appears in every checkpoint, but only in 25/320 to 86/320
target-by-prefix contrasts and at different frequencies. Cells reuse the same targets and prompt
templates. The four generator families are construction blocks, not sampled independent task
families. These are descriptive counts with no p-values, confidence intervals, population
estimates, or model ranking. Raw NLL magnitudes are interpreted within each model and tokenizer
only.

The retained top-five token sets also differ across fixed prefixes. They provide next-token
alternatives that an output-only black-box score does not expose. This is a narrow exploratory
white-box diagnostic. It does not explain why a distribution changed, identify a circuit, or
establish a mechanism for prompt compression.

## Reproducibility and receipt identities

The runs used Python 3.13.2, MLX 0.31.2, and MLX-LM 0.31.3. Each model receipt binds a portable
model locator, complete snapshot digest, weight-file identity, source identity, evaluator, target
manifest, per-row accounting, and raw-file sidecar. The portable locators avoid machine-specific
absolute paths. Full Moon variants are identified as `local-path-unpinned`; their exact files are
still bound by the snapshot and weight digests. The producer source used for this run is commit
`b2f7641167a12477a1e1f81c67f85604d6398bac`.

| Checkpoint | Snapshot digest | Receipt digest | Raw receipt SHA-256 |
| --- | --- | --- | --- |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `sha256:7d89cf5653235fa6efcdb9af0d59abdb48974b6196f153cfc0b6153399dae851` | `sha256:a32baf7cf93d34d973de2651e676de01d1e8c9649b5a1fff700ebf935e52f2e6` | `sha256:0fa4f959153f0981fa08023855e763ea5159593177000c637a122e75a5195a9e` |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `sha256:99786f5c102130a43298492af822006823015c59fd2058ae30ef5c7550e73034` | `sha256:6dcdeccf0f862e2f66b1e21718ef9ab255650a87dd9920eaf8bfa65e31ae5f8d` | `sha256:5375399cede9ecb4d0a515dca28e61a23afcd5df3ec33f68239fa19c4fe0610d` |
| Llama-3.2-1B-Instruct-4bit | `sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7` | `sha256:238b819b0fb335db80b756669d89d892241f141abb10cff3a06176ecb458e41e` | `sha256:bce0c7e73f52b909400c73f70ee0994bb562d6fa0c97f69ba6592ffffda3767e` |
| Llama-3.2-3B-Instruct-4bit | `sha256:32cd6e9ecdf24f11051c694186f4e19f25bc21e5db8820b4758b40ce9a6755e4` | `sha256:3f47e7b66e7942b719ec9003e6b83f2f7e619dbdbaf89758a6f0088f01106c36` | `sha256:5c352897f03ccbf8deae09ec231ae0d3cabb87ad33818d4ac257aaf04757ebbd` |
| Qwen3-1.7B-4bit | `sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61` | `sha256:bfc8b8998183bd92648c42ea6ef82d491a4e1b0fc444cdd5900c19a5e36539e1` | `sha256:b4a6a92c8e59a271b1a17d961c18bbad9665c2b1d09121142f06d567089102ed` |
| Qwen3-4B-4bit | `sha256:02e9223bb02124e83481eade5d5908d777519d1a158a5ead40a0922b273ecdea` | `sha256:1a48608441da0cd9fd8ea773cf79fcd5c8697e989a8c04081ccd6b2c5aa32ac9` | `sha256:ca5ee116d3c31aaca70ba01f3c90f48b0777674abd789db89af6b4140e298226` |

The manifest canonical digest is
`sha256:c58b3b31bfdff2495ce0148370b733be4aca0607996595421d862fb028990746`, with raw-file
SHA-256 `sha256:588bd712d0174163eba8f8bea40c1338a8a9d802080005adbcb62404a4ba865c`. The analysis
canonical digest is
`sha256:f1674fbf8039e35e7a9572978c894af42c183e9f5391fb73b559e7eb88c32307`, with raw-file
SHA-256 `sha256:01546e4ae979a591f517c25594e0378f1f4eb15ee166b3936e80690d01dcaea8`.

Across the six receipts there were 2,304 generation calls and 2,304 teacher-forced calls.
Generation inputs total 49,920 tokens, generated outputs total 10,752 tokens, and teacher-forced
inputs total 54,528 tokens. These totals combine model-specific tokenizers and are accounting
figures, not cross-model efficiency comparisons. Summed row wall time was 818.662039 seconds.
The separately recorded tokenizer verification and model-load-inclusive elapsed time was
871.039119 seconds.

Recreate the analysis from the repository root with the pinned local interpreter. Use a fresh
output path because artifact writes are intentionally write-once.

```sh
python=search/.venv/bin/python
run=search/pilot_a/calibration/local-mlx-position-followup-20261223-v020
outdir="$(mktemp -d)"
"$python" -m search.pilot_a.local_mlx_position_followup analyze \
  --manifest "$run/manifest.json" \
  --receipt "$run/qwen3-1p7b.json" \
  --receipt "$run/deepseek-r1-distill-qwen-1p5b-4bit.json" \
  --receipt "$run/deepseek-r1-distill-qwen-1p5b-8bit.json" \
  --receipt "$run/llama-3p2-1b-4bit.json" \
  --receipt "$run/llama-3p2-3b-4bit.json" \
  --receipt "$run/qwen3-4b.json" \
  --verify-tokenizer-map \
  --output "$outdir/analysis.json"
```

Tokenizer-map verification reloads the tokenizers and checks deterministic target regeneration.
It does not reload model weights or generate outputs. The manifest and receipts contain no
machine-specific absolute paths. The stored analysis was independently replayed under Python
3.14.7 without the MLX runtime and matched the final analysis file byte-for-byte.

## Boundary relative to existing local work

This position diagnostic is separate from the six-checkpoint v0.3 target-blind grid, the v0.4
paired prompt-sensitivity probe, and the Qwen-only activation-interchange engineering screens in
the existing [local interpretability pre-experiment](2026-12-23-local-mlx-interpretability-preexperiment.md).
It adds no independent task families, confirmation families, natural payloads,
human-validity panel, or causal intervention. It does not enter the controlled-synthetic
finite-oracle result or Pilot-A scientific denominator. No frontier API or paid call was involved.

An initial local receipt series stored absolute local model paths. Those files were archived
outside the repository and excluded from publication. The producer was changed to use portable
model locators, then the manifest and all six checkpoint runs were recreated under the corrected
source. Only the portable-locator receipt set above is part of this record.
