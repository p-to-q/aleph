# Qwen3 synthetic activation-interchange engineering screen

## Status and scope

This is a prespecified engineering screen inside one synthetic arithmetic task
family. Its purpose is to check whether the pinned Qwen3 forward path can
capture and interchange a post-block activation at an aligned final prompt
position while preserving ordinary-forward and same-prompt no-op controls.
The screen is not a benchmark, does not define a scientific denominator, and
does not support statistical inference, causal claims, or claims about model
mechanisms. Six related arithmetic prompts are engineering checks, not six
independent scientific units.

The generic matrix harness is unit-tested with an injected fake backend. Its
module can be imported without loading MLX. A separate explicit wrapper uses
the already-cached, pinned Qwen3 snapshot for the live screen recorded below.
That run performs model forward passes for activation capture and interchange.
It makes no text-generation calls and does not resolve or download a model over
the network.

## Frozen task family

For each integer `a` in `2, 3, 4, 5, 6, 7`, use the common instruction suffix
`Reply with the integer only.` and these roles:

- Recipient: `Compute {a} plus 1. Reply with the integer only.`
- Same-answer donor: `Compute 1 plus {a}. Reply with the integer only.`
- Wrong-answer donor: `Compute {a} plus 2. Reply with the integer only.`

The independent arithmetic oracle sets the recipient and same-answer donor
answer to `a + 1`; the wrong-answer donor answer is `a + 2`. The foil for the
recipient is the one-digit integer `a + 2`. Runtime tokenization must confirm
that both recipient answer and foil are exactly one token, that appending either
to the rendered chat prompt adds exactly one unchanged token, that neither
answer nor foil occurs in any of the three rendered prompts for that task, and
that all three rendered prompts have the same token length. A failed check
retains failed matrix rows instead of silently removing that task.

## Frozen matrix and controls

The planned grid has 6 arithmetic values × 2 zero-based Qwen3 block indices ×
2 donor conditions, for 24 terminal matrix rows:

- Primary layer: index 3.
- Control layer: index 13.
- Donor conditions: same-answer and wrong-answer.
- Patch site: the post-block residual activation at the last rendered prompt
  token, copied from the donor prompt into the recipient prompt at the same
  position.

Every row performs an ordinary recipient and donor forward, capture-only
recipient and donor forwards, same-prompt no-op replacement for both captures,
and the donor-to-recipient interchange. Capture-only and no-op logits must
match their ordinary-forward counterparts within the frozen absolute tolerance
`1e-5`; otherwise that matrix cell is failed and no interchange margin is
interpreted. The row records recipient answer-versus-foil logit margins before
and after the patch, donor answer/foil margin, token IDs, activation shape and
digest, layer, position, tolerance, forward counts, and terminal failure code.

Rows are emitted in deterministic `(a, layer, donor condition)` order. All 24
planned rows remain in the receipt, including tokenizer, backend, capture,
no-op, and interchange failures. There is no filtering, significance test,
cross-task p-value, estimated population effect, or aggregation used to claim a
mechanism. Any later live run would remain a feasibility observation until a
separate study defines independent units, a broader task population, controls,
estimands, and a causal design.

## Artifact integrity

The new runner has a schema independent of the existing single-pair probe. Its
canonical receipt digest covers design, planned rows, terminal rows, metadata,
and counts. A raw-file SHA-256 sidecar supports byte-level replay verification.
Replay validates the frozen 24-row identity/order, terminal-state coverage,
control checks, token-margin arithmetic, per-phase forward counts, summary
counts, and both digests without importing MLX.

## Live engineering screen

On 2026-12-23, the thin local wrapper reused the cached Qwen3-1.7B-4bit
revision `3b1b1768f8f8cf8351c712464f906e86c2b8269e` under MLX 0.31.2 and
mlx-lm 0.31.3. All 24 planned rows completed with capture-only and same-prompt
no-op checks inside the absolute tolerance `1e-5`, using 168 total forwards.
The receipt records 48 ordinary, 48 capture-only, 48 no-op, and 24 interchange
forwards. Its canonical digest is
`sha256:510a7de78aed6645f2871b4aa935b62d09cee434b677f53a2062e1ec051f3229`,
and its raw-file SHA-256 is
`sha256:97e927e483d032871abb60980053f27ab8bc708a341e94e7dad97c9e10fe0316`.
The local verifier replayed 24 completed rows, zero failed rows, and all 168
forward counts. Independent recomputation matched the runner, matrix, backend,
and tokenizer source digests in the receipt.

The finite answer-minus-foil margin changes were small and mixed. At primary
block 3, same-answer donors moved the margin positively for 2 of 6 values, left
it unchanged for 3, and moved it negatively for 1. Wrong-answer donors moved
the correct-answer margin positively for 1 of 6, left it unchanged for 2, and
moved it negatively for 3. At control block 13, the corresponding counts were
1 positive, 1 zero, and 4 negative for same-answer donors, and 2 positive and
4 negative for wrong-answer donors. Every absolute change was at most 0.25.
These are counts over six values in one arithmetic task family, with no
sampling interpretation. The earlier single-pair `+0.375` result therefore
does not describe a stable direction across this finite screen. The screen
checks one local intervention path and yields a useful counterexample to
reading a single successful swap as a robust effect. It does not establish a
population effect, transport, causal mechanism, or benchmark validity.

## Red-team update: single-site results do not test transport

Kadu, Kalyanasundaram, and Krishnan's 2026 preprint, *What Can Activation
Patching Actually Establish? Reachable-State Geometry and the Limits of
Mechanistic Evidence* (arXiv:2611.39166v1; submitted 2026-11-28; accepted as a
poster at the NeurIPS 2026 Workshop TAE), is direct prior art for activation
patching. It formalizes which mechanisms an intervention design can distinguish
from its reachable states and gives a four-point transport contrast. Its
screened work includes 185 captures across GPT-2 small, Qwen3-8B, and
Qwen3.5-9B. A preregistered replication used 24 fresh prompts across eight
templates, with registered size criteria met in every template. The authors
still label their transport result exploratory because the trained-model
analysis was post hoc and the published-versus-control comparison was
floor-limited. The registered size margins were also fixed after exploratory
analysis. This is strong method precedent with a relevant calibration caveat.
Aleph must not present the current screen, or a later four-corner
implementation by itself, as a novel activation-patching theory or as a result
with comparable evidential strength.

The present rows each patch one block output at one layer. Layer 3 and layer 13
are separate single-site conditions. They are not joint interventions on two
connected sites, and the layer-13 control is only a location control. The
screen cannot determine whether a site's measured effect survives an upstream
change, distinguish additive from interacting explanations at joint states,
or establish a circuit mechanism. Even a consistent row-level effect would
remain a hypothesis-generating observation here.

Any later transport study needs a distinct, frozen pair of sites `A` and `B`,
an explicit intervention definition for each site, and the same readout `Y`
at all four corners. For a clean state `(0, 0)`, a declared donor change `u`
at `A`, and a declared donor change `v` at `B`, measure

`T_C(u, v) = Y(u, v) - Y(u, 0) - Y(0, v) + Y(0, 0)`.

The four terms are the joint patch, `A` patched with `B` held clean, `B`
patched with `A` held clean, and the clean baseline. The contrast measures the
non-additivity of the tested readout at those executed corners. It does not by
itself identify an internal algorithm or establish transport outside the
tested states. A follow-up must preregister the sites, readout, numerical-floor
check, control pairs, tested donor range, and interpretation before running.

The independent unit must be an independently constructed task family, not a
prompt instance, seed, donor, corner, or operand value. All four corners are
paired within a family, and prompts or donor variants from one family remain
clustered. Discovery and confirmation must be disjoint at the family level,
including the underlying task template and target construction. The current
six values of `a` count as one family, not six independent units. A family
count for confirmation is still unknown and must be selected from a
design-specific precision or power calculation before the protocol is frozen.
Kadu et al. used 24 fresh prompts across eight previously unused templates in
their registered replication. That template-level design is a useful
precedent, while the authors' floor-limited comparison and exploratory label
remain part of the evidence. Their sample size, task family, controls, and
effect scale do not transfer automatically to Aleph.

The 24-cell matrix remains unchanged and instrumentation-only. A broader
joint/transport design requires a separate review and protocol freeze before
implementation or another model run.

## Reference

Kadu, A., Kalyanasundaram, A., and Krishnan, A. (2026). *What Can Activation
Patching Actually Establish? Reachable-State Geometry and the Limits of
Mechanistic Evidence*. arXiv:2611.39166v1.
https://arxiv.org/abs/2611.39166
