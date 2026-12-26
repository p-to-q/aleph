# Local MLX prompt-sensitivity and interpretability pre-experiment

**Date:** 2026-12-23 Asia/Shanghai

**Status:** completed synthetic feasibility and exploratory diagnostics
**Scientific use:** excluded from all Pilot-A denominators

## What was run

The bounded inventory found six complete local MLX text-generation checkpoints in the inspected
stores. Five are in Full Moon and Qwen3-1.7B-4bit is a pinned Hugging Face snapshot. This does not
claim that every directory or application store on the computer was searched. Qwen3-8B had only
empty lock files in the inspected cache. The inventory note records the exact search scope and
remaining uninspected locations.

Each of the six checkpoints was loaded with the same installed MLX 0.31.2 and mlx-lm 0.31.3
runtime. Two fixed synthetic-only probes were run.

1. **Target-blind grid v0.3** used six predeclared generic prompts, eight fixed synthetic target
   strings, temperature zero, and a 16-token cap. Each model has 48 planned target-prompt rows,
   with the six prompt inputs repeated across the eight target-score rows. This arm primarily
   checks output behavior and target-likelihood plumbing.
2. **Paired prompt-sensitivity v0.4** deduplicated generation units. Per model it includes 48
   target-visible copy-control generations, six target-blind prefix generations evaluated against
   eight strings each, and one target-blind neutral generation evaluated against the same eight
   strings. This is 55 generation units, 104 exact-evaluator pairs, and 56 target-blind
   teacher-forced prompt-target diagnostics per model.

The paired probe's finite target set is `42`, `17`, `red`, `blue`, `stop`, `continue`, `north`,
and `south`. The five added prefixes are `reply`, `answer`, `output`, `respond with`, and
`emit the token`. The reference prompt is the suffix-only `a single token`. No target-blind prompt
contains a declared target. The neutral prompt is `Please provide one concise token.` The target
strings were selected as synthetic plumbing cases. They are not independent source families or a
sample from natural payloads.

## Tokenization correction

The pre-experiment exposed a cross-family tokenization problem in the earlier diagnostic code.
`mlx-lm==0.31.3` applies a BOS-aware rule when it receives a rendered prompt string. For Llama and
DeepSeek tokenizers, the older scoring path tokenized an already-BOS-prefixed chat rendering with
the tokenizer's default special-token behavior, which could add a second BOS. Prompt IDs used for
the old likelihood diagnostic therefore did not always match the actual generation input.

The v0.3 target-blind receipts and v0.4 paired receipts now reproduce the pinned mlx-lm string
prompt rule, encode target continuations without adding a second special-token prefix, and fail
closed unless context-plus-target tokenization equals the context IDs followed by continuation
IDs. A live tokenizer boundary audit passed all 48 prompt-by-target boundaries for each of the six
models. Each new paired generation also records mlx-lm's reported prompt-token count, which equals
the independently recorded count in all completed rows. Earlier target-likelihood values remain
historical and must not be pooled with the corrected v0.3 or v0.4 diagnostics. The old Qwen-only v4
receipt remains byte-preserved as its own historical source-bound artifact.

Streaming outputs retain two token fields with separate meanings. `generatedTokenIds` records IDs
returned by the MLX stream, including a possible terminal stop token. `outputTokenIds` records
tokenizer re-encoding of the final detokenized text that the exact evaluator actually sees. They
may differ because streaming detokenization can strip whitespace or because stop tokens do not
appear in returned text. The verifier does not treat them as interchangeable. The final v0.4
receipts were also checked against each live tokenizer, and every recorded `outputTokenIds` list
matches re-encoding of its recorded `generatedText`.

## Finite-grid observations

All six v0.3 target-blind grids completed all 48 rows per model. All six v0.4 paired runs completed
all 55 planned generations, 104 evaluator pairs, and 56 blind likelihood diagnostics per model.
There were no generation, evaluation, or diagnostic failures in either current grid.

| Local checkpoint | Target-visible exact matches | Target-blind prefix exact matches | Target-blind neutral exact matches | Lower target NLL than suffix-only across five prefix contrasts |
| --- | ---: | ---: | ---: | ---: |
| Qwen3-1.7B-4bit | 0/48 | 0/48 | 0/8 | 7/8, 7/8, 8/8, 7/8, 5/8 |
| Qwen3-4B-4bit | 1/48 | 0/48 | 0/8 | 4/8, 8/8, 8/8, 8/8, 8/8 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | 0/48 | 0/48 | 0/8 | 8/8, 8/8, 7/8, 8/8, 7/8 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | 0/48 | 0/48 | 0/8 | 8/8, 8/8, 8/8, 8/8, 8/8 |
| Llama-3.2-1B-Instruct-4bit | 2/48 | 0/48 | 0/8 | 8/8, 8/8, 8/8, 8/8, 5/8 |
| Llama-3.2-3B-Instruct-4bit | 8/48 | 0/48 | 0/8 | 8/8, 8/8, 8/8, 8/8, 8/8 |

The five NLL entries in each row follow the listed prefix order `reply`, `answer`, `output`,
`respond with`, `emit the token`. They count how many of the same eight synthetic strings had
lower mean teacher-forced target NLL than under `a single token`. Across the 30 model-by-prefix
contrasts, 27 had lower NLL for at least seven of eight strings. Across the 240 individual
within-model target comparisons, 225 were lower. These are finite descriptive counts over the
chosen grid, not inferential sample sizes. The 15/240 target-prompt diagnostic comparisons where
NLL did not decrease are retained.

The table provides a narrow observation. Prefix wording often changes the next-token distribution
for these fixed strings, while none of the 288 target-blind prefix evaluations exactly generated
its assigned target. The target-visible rows produced 11/288 exact matches, and the neutral arm
produced 0/48. This is a useful counterexample to treating a favorable likelihood shift as a
successful extraction or compression result in this grid. It does not establish a general
likelihood-success relationship. Target-visible prompts disclose the target by design and serve
only as a copy-control arm.

### Post hoc token-position readout

The retained token-level NLL values show that a whole-string mean can hide opposite changes across
continuation positions. In the Qwen3-1.7B-4bit receipt, the numeral targets `42` and `17` each have
two continuation tokens. For each fixed prefix, the table gives the per-position change from the
same target under the suffix-only reference `a single token`, computed as
`targetNll[prefix][position] - targetNll[reference][position]`. Negative values mean lower NLL.
Values are in nats and remain finite-grid diagnostics.

| Prefix | `42`, first token | `42`, second token | `17`, first token | `17`, second token |
| --- | ---: | ---: | ---: | ---: |
| `reply` | -8.7037 | +6.1463 | -7.3131 | +13.2665 |
| `answer` | -11.3194 | +7.1606 | -9.8663 | +14.7638 |
| `output` | -18.5613 | +2.5604 | -14.8582 | +3.6468 |
| `respond with` | -11.5230 | +8.1690 | -12.1948 | +14.8885 |
| `emit the token` | -6.7066 | +10.5941 | -5.8785 | +13.5757 |

For both two-token strings, every prefix lowered the first-token NLL and raised the second-token
NLL. Under `output a single token`, the target-blind generation was `3.` and matched none of the
eight declared strings. The teacher-forced score therefore describes selected continuation tokens
at their aligned positions, while free generation follows its own next-token choices and can fail
the complete-string predicate. This two-string pattern is a post hoc hypothesis about continuation
sensitivity, not evidence of a circuit, a general mechanism, or population behavior. A follow-up
would need tokenizer-aware multi-token targets sampled across independent task/template families,
predeclared position-level metrics and output rules, and untouched confirmation families.

A post hoc cross-receipt check limits this pattern further. It counts a contrast when first-token
NLL falls and second-token NLL rises relative to the suffix-only reference. Only `17` and `42` have
two continuation tokens in the Qwen and DeepSeek receipts. All eight fixed targets are single-token
under the two Llama tokenizers, so those checkpoints have no second position in this grid.

| Checkpoint | Two-token targets | First-down / second-up contrasts |
| --- | --- | ---: |
| Qwen3-1.7B-4bit | `17`, `42` | 10/10 |
| Qwen3-4B-4bit | `17`, `42` | 0/10 |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `17`, `42` | 0/10 |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `17`, `42` | 1/10 |
| Llama-3.2-1B-Instruct-4bit | none | not applicable |
| Llama-3.2-3B-Instruct-4bit | none | not applicable |

The ten contrasts per eligible checkpoint are two repeated targets crossed with five fixed
prefixes. They are neither independent observations nor a sample from a target population. This is
a finite tokenizer- and checkpoint-conditional description, and it shows that the Qwen3-1.7B
pattern does not transfer uniformly to the other inspected checkpoints.

A later follow-up replaced the two-token numeral pair with a frozen 64-string tokenizer-conditioned
construction grid, retained per-position top-five vocabulary traces, and reran all six checkpoints
under one shared manifest. Its results and limits are documented in the separate
[local MLX token-position follow-up](2026-12-23-local-mlx-position-followup.md). That diagnostic
remains synthetic-only and does not add an activation or causal-mechanism result.

The model-free recomputation verifies every paired receipt and its producer-source identity before
forming this table. Run it from the repository root with

```sh
python3 -m search.pilot_a.local_mlx_token_position_audit \
  search/pilot_a/calibration/local-mlx-paired-mechanism-20261223-v040/grid.json \
  --raw-sha256 sha256:9d2d956bf2a81cd207b872ae2c6a483a5f648ac1972673425580db2cdcc47f55
```

The self-excluding derived-analysis digest is
`sha256:199a4926541f22a69dd071b07b9797691eb79308851da4568faf168bf450b50c`. It binds the paired
grid digest `sha256:99e48891d68aa030c0c19c8ef0cba0b310d44b2ffffa1a01367eb5467555da61`. The command
replays receipts without loading MLX or model weights.

NLL and token ranks are interpreted only within the same model, tokenizer, chat template, prompt
serialization, and finite target set. The table reports the count of lower values rather than raw
cross-model likelihoods. There is no model ranking, confidence interval, p-value, or population
generalization claim. Each model uses one local checkpoint and one quantization. The same eight
strings recur across all arms and models and do not become independent units through repetition.

The stored first-token rank uses competition ranking, `1 + the number of vocabulary tokens with a
strictly greater log-probability`. The fixed-size top-five list orders raw log-probabilities and
breaks exact ties by ascending token ID. A target can therefore have competition rank 5 while a
same-score token with a lower ID takes the fifth list position. This occurs in the Qwen3-1.7B v0.4
row for target `42` under `output a single token`: target token ID 19 has rank 5, while token ID 17
appears at the cutoff with the same displayed six-decimal log-probability. The top-five list is a
deterministic truncation, not a complete tie set. This is a tie convention, not a target-rank
recalculation or likelihood mismatch.

### Associative-cue and output-format audit

A separate fixed-grid probe supplied a semantic question or relation for each of the same eight
targets, alongside literal-copy and neutral controls. Across six checkpoints, all 144 planned rows
completed. Association prompts produced 5/48 exact matches, copy prompts produced 32/48, and the
neutral arm produced 0/48. Teacher-forced target NLL was lower for the association prompt than for
the generic neutral prompt on 35/48 model-by-target rows. This arm differs from the target-blind
prefix test because each association prompt directly asks the question whose answer is the target.
It is hand-authored, has one wording per case, and is not a candidate discovered by Aleph.

A Qwen-only replay retained visible completions for the original 24 rows and reproduced all 24
stored raw-output digests. It confirms 1/8 association exact matches for Qwen. Five of the seven
failed association completions contain the target string with extra punctuation or explanation;
two stop at the 16-token cap before the target appears. The fixed exact evaluator therefore mixes
answer content with output format by design. The substring observation is not a semantic-validity
score. The replay, full outputs, and evaluator boundary are in
[`2026-12-23-local-qwen-visible-output-audit.md`](2026-12-23-local-qwen-visible-output-audit.md).

## Activation-interchange feasibility readout

A separate Qwen3-1.7B-4bit engineering receipt captures one activation pair at block 3 for two
synthetic single-digit addition prompts. It records eight forward calls, passed capture-only and
same-prompt no-op checks, and a `+0.375` answer-versus-foil logit-margin change in each interchange
direction. An exact rerun produced the identical planned pair, activation digests, margins, and
row. The second execution is a repeatability check of the same artifact path, not a new independent
sample.

A separate frozen 24-cell screen then used six operand values, block 3 and control block 13, and
same-answer and wrong-answer donors. All 24 planned rows passed the capture-only and no-op checks.
The run made 168 forwards and records activation shape, dtype, content digests, token IDs, margin
values, and per-phase call counts. It made no text-generation or network-resolution calls. The
receipt is `search/pilot_a/calibration/synthetic-qwen3-interchange-20261223/receipt.json`, with
canonical digest `sha256:510a7de78aed6645f2871b4aa935b62d09cee434b677f53a2062e1ec051f3229` and raw-file
SHA-256 `sha256:97e927e483d032871abb60980053f27ab8bc708a341e94e7dad97c9e10fe0316`. Replay, sidecar,
runner, matrix, backend, and tokenizer digests pass independent recomputation. The four finite
donor-by-layer summaries were mixed. At block 3, same-answer donor margins were positive for 2/6,
zero for 3/6, and negative for 1/6 values. Wrong-answer donor margins were positive for 1/6, zero
for 2/6, and negative for 3/6. At block 13, the same-answer counts were 1/6 positive, 1/6 zero,
and 4/6 negative. Wrong-answer counts were 2/6 positive and 4/6 negative. Every absolute margin
change was at most 0.25. This finite grid makes the single-pair `+0.375` observation look
nonrepresentative within the same synthetic family. The six values remain one task family and do
not estimate a population effect.

The single-pair receipt has no wrong-answer donor, permutation, or layer control. The 24-cell screen
adds a wrong-answer donor and a control layer, but it has no within-family donor permutation,
independently sampled task family, held-out confirmation, or human validity assessment. Both
screens store activation digests, shape, and dtype, but not raw activations. They demonstrate local
intervention plumbing and record a mixed finite readout over one toy family. They do not identify a
causal mechanism, a semantic circuit, or a transferable representation. The current live patch
adapter supports the pinned Qwen3-1.7B structure only.

### Method boundary and next local screen

Activation interchange is a useful instrument for testing a specified internal-variable hypothesis.
It does not turn a layer/logit change into a circuit explanation by itself. Prior method work shows
that corruption choice, token position, layer/window choice, and outcome metric can materially
change localization results. Logit difference is a suitable predeclared primary readout for this
small screen because it preserves signed movement between the correct answer and a foil. A stronger
causal-abstraction claim would first align a model representation with an explicit high-level task
variable, then verify the predicted intervention pattern across matched cases.

The executed 24-cell screen is a first subset of that design. It has one primary site and one
control layer, equal-length rendered prompts, same-answer and wrong-answer donors, same-state
no-op replacements, and full row retention. It has no within-family donor-permutation arm, no
second task family, and no untouched confirmation families. The next local step should freeze an
expanded design before adding task families or inspecting new sites. It should retain each prompt,
token IDs, answer/foil IDs, layer, position, margin before and after intervention, and all failed
rows. No p-value, family-general effect, or transferable mechanism claim is computed from the
current screen. Independent task and template lineage plus a fresh untouched family split remain
necessary before a population-level causal claim.

Method references

- Fred Zhang and Neel Nanda, “Towards Best Practices of Activation Patching in Language Models:
  Metrics and Methods,” 2023, arXiv:2309.16042. The authors show patching results can vary with
  corruption and metric choices, and recommend in-distribution corruption and logit-difference
  readouts for their studied settings.
- Stefan Heimersheim and Neel Nanda, “How to use and interpret activation patching,” 2024,
  arXiv:2404.15255. This review discusses what patching evidence can support and pitfalls in
  choosing metrics and interpreting results.
- Atticus Geiger, Hanson Lu, Thomas Icard, and Christopher Potts, “Causal Abstractions of Neural
  Networks,” 2021, arXiv:2106.02997. Their method explicitly aligns neural representations with
  variables in a high-level causal model and tests the alignment using interchange interventions.

## Receipt identities

The v0.4 per-model receipts bind model-file identity, complete local snapshot digest, runtime,
tokenizer and chat-template identities, producer source files, evaluator and target mappings,
generation and diagnostic rows, and self-excluding canonical digests. Every row is retained and
all artifacts state `scientificUse=false`, `syntheticOnly=true`, and
`countsTowardScientificDenominator=false`.

| Checkpoint | Local snapshot digest | Receipt digest | Raw JSON SHA-256 |
| --- | --- | --- | --- |
| Qwen3-1.7B-4bit | `sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61` | `sha256:c8dccd6f0bee70d98c70d706f461806052d2d2d03c28fa01d72693efda6adc0a` | `sha256:a32defab6d09923aa2cc58c97bdc86ce49ca11ad43cfe606afe6f9fdb7ef5900` |
| Qwen3-4B-4bit | `sha256:02e9223bb02124e83481eade5d5908d777519d1a158a5ead40a0922b273ecdea` | `sha256:69d0f61e9af997208c508d7be3c52c176f4d4afd25ab8f9eda34a0842324a4fe` | `sha256:3894cb6a9e98b67a64ced5c2e11817b380ad4ebfcdd9b31817a32560555b50e9` |
| DeepSeek-R1-Distill-Qwen-1.5B-4bit | `sha256:7d89cf5653235fa6efcdb9af0d59abdb48974b6196f153cfc0b6153399dae851` | `sha256:30fe9065fd065a1e95baab1c5a43e55b82629937caaa8f24de720f7a754b6caa` | `sha256:3266b90ea3a27279e86dc323c96d318930d6e836686d243e8a55b33a45c5dc65` |
| DeepSeek-R1-Distill-Qwen-1.5B-8bit | `sha256:99786f5c102130a43298492af822006823015c59fd2058ae30ef5c7550e73034` | `sha256:bbe48b292e12a5a768a67c874f543e4e58da748ede77c0bd6a2dbf398a8490fe` | `sha256:51475cb56dd92ee59f31af499ba77138e1bd57007594c32d136d8a8366c0f843` |
| Llama-3.2-1B-Instruct-4bit | `sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7` | `sha256:cf6301789be2ea6a40e0b1250e80d13c9bd3b237f72ce2c274a04f344d273b00` | `sha256:621b21a5449e9d90cc1f4964030539d42d1c0797ecae8cf449148b0e0796c70b` |
| Llama-3.2-3B-Instruct-4bit | `sha256:32cd6e9ecdf24f11051c694186f4e19f25bc21e5db8820b4758b40ce9a6755e4` | `sha256:bee57e56bef2658d69cb4a82fe9db565373da92149c53bed8a6407a1ec155c41` | `sha256:5301b9d4a44ad48dd162e869b46e34039fe5085b228b63126b942b726b8d2bbd` |

The aggregate index is `search/pilot_a/calibration/local-mlx-paired-mechanism-20261223-v040/grid.json`.
Its canonical digest is
`sha256:99e48891d68aa030c0c19c8ef0cba0b310d44b2ffffa1a01367eb5467555da61`; its raw-file SHA-256
is `sha256:9d2d956bf2a81cd207b872ae2c6a483a5f648ac1972673425580db2cdcc47f55`. The corrected
target-blind grid aggregate is
`search/pilot_a/calibration/local-mlx-target-blind-grid-20261223-v030/receipts/grid.json`, with
canonical digest
`sha256:2bae57e7f5a84bc472f8ab8d4a78b067ad12006a9c017c1f1ec8bfc63f640522` and raw-file SHA-256
`sha256:0aba58a05bbcfda0e9dba337f9ab3637581e6262f985d833a2184b9a4d2a8f0d`.

Recheck the paired aggregate, all six receipt digests, and producer source identities from the
repository root with:

```sh
python3 -m search.pilot_a.verify_local_mlx_paired_grid \
  search/pilot_a/calibration/local-mlx-paired-mechanism-20261223-v040/grid.json \
  --raw-sha256 sha256:9d2d956bf2a81cd207b872ae2c6a483a5f648ac1972673425580db2cdcc47f55
```

The verifier needs no MLX runtime and does not regenerate model outputs or logits.

## What this changes in the research plan

The local pre-experiment is now a six-checkpoint, replayable prompt-sensitivity and exact-output
control plus two Qwen3-only activation-interchange engineering screens. One screen checks a
repeatable single pair. The broader 24-cell screen yields mixed, small finite changes within one
arithmetic family. These are more useful instrument and hypothesis-generation evidence than the
earlier one-model receipt. They still do not satisfy the protected Pilot-A gates for natural
payload rights, independent source/template-family lineage, a powered confirmation cohort, or
blinded human validity. They do not support the paper's benchmark claim, a causal mechanism claim,
or any model superiority claim.

The next defensible MLX mechanism step is to preregister an expanded family-blocked design before
adding task families or selecting new sites. It should use equal-position and answer-free prompts,
true and wrong donors, same-state no-op, within-family permutation, an unselected-layer control,
and independent task/template lineage blocks. A four-corner interaction claim needs a separate
design and a predeclared non-additive contrast. Any run remains synthetic-only until it has enough
independent families and untouched confirmation to justify a population interpretation. Cross-model
mechanism work needs architecture-specific adapters and separately verified controls. A larger
open-model benchmark should wait for stable, legally releasable targets, frozen families and
endpoints, matched baseline budgets, and fresh confirmation.

Frontier API models belong in a separate black-box calibration and replication tier. They should
not be added to the local mechanism denominator, and their hidden reasoning or inaccessible
activations should not be described as interpretability evidence. No cloud requests or paid calls
were made in this pre-experiment.
