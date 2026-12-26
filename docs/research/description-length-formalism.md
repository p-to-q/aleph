# Description-Length Formalism

Status: research draft; formal and inference-boundary audit updated 2026-12-23. Companion to
`compression-definition.md` and `leakage-formalization.md`.

Everything below is stated for a **fixed** target `y`, model `theta`, decoding
rule `d`, metric `m`, and (where applicable) a search algorithm `A` with
budget `B`. Prompt length means candidate-coordinate tokens under the pinned
tokenizer; fixed system and chat-template tokens are reported separately unless
the study explicitly includes them in a separately named rendered-prompt
length. The object of Aleph is the pair of quantities, never one of them alone.

## 1. Two quantities, one object

Notation follows `compression-definition.md` and `docs/claim-ledger.md`.

**Definition (oracle value).**
`L*_{theta,d,m}(y; epsilon, beta)` = the minimum prompt length over the
declared coordinate domain such that `rho(p; y, epsilon) >= 1 - beta`, where
`rho(p; y, epsilon) = Pr_{Z ~ M_{theta,d}(. | p)}[m(Z, y) >= 1 - epsilon]`.
For deterministic decoding, `rho` is a zero-or-one special case. This is a
*defined minimum*, not a number any finite procedure is promised to output.

**Definition (found value).**
`L̂_{A,B,omega}(y; epsilon, beta)` = the minimum prompt length over prompts
actually observed in the run of `A` (budget `B`, random state `omega`) for
which the predeclared protected-confirmation rule supports
`rho(p; y, epsilon) >= 1 - beta`. Set `L̂ = infinity` when no observed
candidate passes. This is the repository's `L_hat`: the shortest
protected-confirmed candidate in the observed archive. "Shortest Found" in the
product is `L̂` for the actual engine; it is a report about the run and does not
by itself prove population reliability or global optimality.

**Proposition (coverage-conditional upper bound on the oracle length).** On
the simultaneous-coverage event of the declared confirmation procedure,
`L̂_{A,B,omega}(y; epsilon, beta) >= L*_{theta,d,m}(y; epsilon, beta)` because
every passing observed candidate is feasible under the population reliability
criterion. If the procedure has coverage at least `1 - alpha` under its stated
sampling assumptions, this inequality is supported with that design-conditional
confidence, not guaranteed for every realization of `omega`. Equality also
requires that the run observe a prompt attaining `L*` and that the prompt pass
confirmation on the coverage event.

**Monotonicity conditions.** `L*` is non-increasing in `epsilon` because the
population acceptance sets are nested. `L̂` is non-increasing in `epsilon` only
when the candidate set, confirmation sample, and decision rule are held fixed
and the sample-level acceptance predicate is nested. Increasing `B` makes
`L̂` non-increasing only when the larger-budget run has a superset of the
smaller-budget candidate set and preserves the same confirmation status for
shared candidates. If a larger search budget changes the algorithm, candidate
set, or confirmation allocation, monotonicity does not follow.

**Finite-search boundary.** A finite search budget does not by itself
guarantee `L̂_{A,B,omega} = L*`. In a declared finite coordinate domain with a
computable deterministic interface and evaluator, exhaustive enumeration can
find the exact optimum in principle, although its cost may be exponential. In
an unbounded domain, a stronger impossibility claim requires explicit
assumptions about the model, target family, and search procedure. The gap
`L̂ − L*` is an empirical unknown unless the domain is exhausted or a sound
certificate closes it. Reporting `L̂` without implying `L*` is the repository's
standing rule (`docs/claim-ledger.md`).

## 2. Relation to Kolmogorov complexity

Fix a prefix machine `U`; `K(x) = min{|q| : U(q) = x}`.

**Definition (model-relative description).** For deterministic decoding
(greedy `d`, fixed temperature 0), let `K_M^{tok}(y) = min { |p|_tau :
M_{theta,d}(p) = y exactly }`, where `|p|_tau` is the number of tokens under
the pinned tokenizer. Set the value to infinity if no prompt yields `y` exactly.
The code lengths in the following bounds are in bits.

**Theorem (one-sided bound, two-part code).** For every total-recursive `M`
whose program is `prog(M)` with `K(M) ≤ |prog(M)|`:
`K(y) ≤ K_M^{tok}(y) · log2(T) + |prog(M)| + O(log(K_M^{tok}(y) + 1))`, where
`T` is the tokenizer vocabulary size. Proof sketch: feed `U` a program that
embeds `prog(M)`, encodes a shortest exact prompt as token IDs, runs `M` on it,
and prints the output. A self-delimiting encoding of the prompt length costs
`O(log(K_M^{tok}(y) + 1))` bits; if the fixed interface already supplies a
self-delimiting prompt encoding, this term is constant. Hence the
model-relative quantity is an *upper bound* on universal complexity after
converting token length to bits and accounting for the model program.

The prompting-complexity paper states the corresponding token-to-bit bound as
`K(x) ≤ Ψ_f(x) · log2 T + O(1)` under its fixed prompt interface, with model,
tokenizer, and decoding rule absorbed into the constant (Cosma,
arXiv:2607.06145, section 4; see section 3 for the full comparison).

**Asymmetry (no matching lower bound).** There is no general lower bound of the
form `K_M^{tok}(y) · log2(T) ≥ K(y) - c` with a universal constant: a fixed
model can memorize `y` and return it from a short index prompt while `K(y)` is
large. For a found value with exact fit under deterministic decoding,
`L̂` supplies an observed prompt witness. On the confirmation-coverage event,
that witness is population-feasible under the declared criterion. Its
description gives the bound `K(y) ≤ L̂ · log2 T + |prog(M)| +
O(log(L̂ + 1))` when a self-delimiting length code is needed; otherwise the
length-code term is constant. The search algorithm and run budget are not
needed to encode an already observed prompt. Their discovery costs are
separate resource measurements, not part of this two-part code bound. This is
the precise sense in which Aleph's prompt length is model-relative, not a
direct estimate of `K(y)`.

**Refuted intuition (recorded, with counterexample).** "Shorter prompts
concentrate on rarer structure, so `L*` is close to `K`." Refuted: a model
that ignores all prompts except a lookup table has `K_M^{tok}` constant on
every memorized target, independent of `K`. The model prior can inject
arbitrarily much description into the channel; Aleph measures the joint object,
not `K`.

## 3. Positioning vs Prompting Complexity (arXiv:2607.06145)

Cosma's *Prompting Complexity* (2026) is the closest formal neighbor and the
mandatory comparison point. For a fixed instruction-tuned LM `f` it defines:

- **prompting complexity** `Ψ_f(t)` — the shortest *plausible* prompt
  (nucleus-sampling-filtered, human-readable text) whose deterministic
  decoding (`τ = 0`) produces `t` exactly; infinity if unreachable;
- **soft prompting complexity** `Ψ_f^{ε,d}(t)` — the shortest prompt whose
  output is within distance `ε` of `t` under a distance `d`;
- **behavioral prompting complexity** `Ψ_f(B)` — the shortest prompt whose
  output lands in a judge-defined acceptance set `B`;
- **prompting distance** `d_Ψ` — distance between texts via their shortest
  approximate prompts;
- a **prompting probability** semimeasure and a **weak coding theorem**
  (`−log_T P_f(t) − |t| ≤ −log_T m_f(t) = Ψ_f(t) − log_T Z_f(t) ≤ Ψ_f(t)`)
  linking prompt length, preimage multiplicity, and ordinary model
  probability;
- two negative/structural results: **failure of invariance** (no
  model-independent constant relates `Ψ_f` and `Ψ_g`), and a counting bound
  that highly prompt-compressible texts are exponentially rare.

Aleph's object overlaps with `Ψ_f` and `Ψ_f^{ε,d}` and deliberately differs in
five ways, which together are the positioning of this repository:

1. **Reliability.** `Ψ_f` is exact-match under deterministic decoding.
   Aleph's `L*` is defined through `rho(p; y, epsilon) ≥ 1 - beta` over
   stochastic decoding, with the deterministic case as a special case.
2. **Found value as the reportable object.** The paper notes that practical
   optimizers "can be viewed as algorithms for finding upper bounds on
   relaxed prompting complexity." Aleph makes that an explicit, replayable
   first-class object: `L̂_{A,B,omega}` with protected confirmation, plus the
   archive that supports it. `Ψ_f` is computable by enumeration in principle
   but infeasible; Aleph never claims to output it.
3. **Leakage dimension.** `Ψ_f` has no leakage constraint; a copying prompt
   is a legal witness. Aleph types the carrier role explicitly
   (`leakage-formalization.md`) and treats explicit reconstruction as a
   baseline endpoint, not a shortest prompt.
4. **Evidence infrastructure.** Aleph's quantities are pinned to append-only
   event streams, typed receipts, a six-account ledger, and an independent
   verifier (`search/engine/`, PR #109), so every reported `L̂` is replayable
   byte-identically.
5. **Product surface.** The compression path (discrete Pareto staircase from
   Shortest Found to Explicit Reconstruction) is the workbench object;
   `Ψ_f` has no path/staircase notion.

Adopted vocabulary: the paper's `c`-prompt-compressible texts
(`Ψ_f(t) ≤ |t| − c`), prompt-incompressible targets, and the preimage/selector
view of shortest prompts are used in this document where they apply.

## 4. How budget B and epsilon enter

- `epsilon` enters as the distortion level: at `epsilon = 0` (exact
  reproduction) the object is discrete and the staircase is steep; as
  `epsilon` grows, plateau structure appears (different `y` share fits).
- `B` enters only through `L̂`: it bounds the *discovery work*, not the
  defined minimum. `W_search` (engine account) is the ledger realization of
  `B`. The budget belongs to `L̂`, not `L*`
  (`compression-definition.md`).
- **Budget-relative monotonicity.** For a fixed confirmation design and
  nested observed candidate sets `C_B ⊆ C_B'` at `B ≤ B'`, with confirmation
  status unchanged for shared candidates, `L̂_B' ≤ L̂_B`. Equal resource
  accounting is separately required for empirical comparisons between
  algorithms; it does not by itself make their candidate sets nested.

## 5. Pareto staircase and discreteness

**Finite-language result.** If the coordinate domain is finite (alphabet
`Sigma` with a length bound, as in bounded-coordinate-v0), the feasibility
predicate and leakage coordinates are computable, and feasibility is decidable
for every candidate, then `L*(y; epsilon, beta)` and the full
leakage-augmented Pareto frontier are computable by enumeration (exponential
in the domain). This includes deterministic decoding with a computable exact
evaluator. For stochastic decoding, finite enumeration also needs a reliability
oracle or exact probability procedure that can decide threshold membership;
candidate-domain finiteness alone is not enough. The v0 problem has alphabet
size 4 and max coordinate length 4, so its domain has `4^0 + 4^1 + 4^2 + 4^3
+ 4^4 = 341` strings, and shortestness is Lean-verified
(`search/bounded/results/lean-verification.json` records 13 public theorems;
PR #103, PR #108).

**Conjecture (basin discreteness, general language).** In the full token
language the set of feasible prompts decomposes into basins separated by
non-smooth transitions, so that the achievable frontier remains locally
discrete; garden-path behavior (`garden-path-prompts.md`) is the observed
signature. Open; testing plan: measure fit as a function of single-token
edits along paths between found candidates on a pinned model.

**Definition (staircase).** The compression path displayed in the product is
the ordered set of frontier points from `L̂` (left endpoint) to explicit
reconstruction (right endpoint). It is a *set of attained points*, not a
continuous curve; the slider snaps to points by design
(`compression-definition.md`).

## 6. Witness cost vs discovery cost (the Lean/AlphaProof separation)

**Definition (discovery complexity).** `D_A(y, epsilon)` = the minimal
`W_search` budget at which `A` first evaluates a prompt with
`m >= 1 - epsilon` and length `≤ L̂_A(B, epsilon)` for `B` large; infinity if
never.

**Claim (empirical, external evidence).** AlphaProof produces very short
formal witnesses (Lean proofs) while consuming enormous training and
test-time search (DeepMind, Nature 2026, s41586-025-09833-y); FunSearch's
discovered programs are short relative to the evolutionary search that found
them (Nature 2024). The separation "description length of the witness ≪
discovery work" is the empirical backbone of the six-account ledger: `C(p)`
(coordinate cost) and `V_verify` (certification cost) are small, `W_search`
is the expensive account.

**Conjecture C4.** There exist target families where `D_A(y, epsilon)` grows
super-polynomially in `1/epsilon` while `L*(y; epsilon, beta)` stays bounded.
Falsifiable on finite languages by measuring `W_search` of several
algorithms; a positive answer justifies reporting discovery cost as a
first-class scientific quantity rather than a footnote.

**Mapping to accounts.** `C(p)` = prefix-free coordinate cost + tokenizer
view; `T_dec` = decoder calls/samples; `W_search` = all search work incl.
failures; `D_crit` = longest event-DAG dependency path; `V_verify` =
post-freeze sampling/replay/proofs; `M_desc(c)` = model/interface manifest.
See #106 for exact ledger semantics.

## 7. Computability conditions

- Finite coordinate domain + decidable feasibility + computable leakage
  coordinates: `L*` and the frontier are computable (exponential). For
  stochastic decoding, feasibility needs an exact reliability decision
  procedure; enumerating prompts does not compute unknown population rates.
- Infinite domain, computable `m`, **deterministic decoding** (`rho` in
  `{0,1}`), enumerable search: `L*` is semi-computable from above (enumerate
  prompts in length order; `L* ≤ min so far`), not computable in general, by
  the same diagonal argument that makes `K` non-computable. Under stochastic
  decoding, prompt enumeration alone does not generally compute `rho`; an
  exact probability procedure or valid reliability bounds are additional
  requirements.
- `m` itself a non-computable judge (e.g. arbitrary human proxy): no
  computability claim survives; the object degrades to the found value plus
  the judge manifest. This is why judge-based metrics must be declared as
  such in the run manifest.

## 8. Open questions

1. (C1, C3, C4) as in `leakage-formalization.md` and above.
2. Sharpness of the two-part bound: can the constant be made usefully small
   for pinned models by measuring `|prog(M)|` concretely? (Measuring a
   learned model's program length is not meaningful for trained weights —
   recorded as an open methodological problem, not attempted.)
3. Does `L̂` concentrate as `epsilon → 0` on family-structured targets (i.e.
   is the found value a stable estimator across random restarts)? Empirical
   question for stage 2.
4. Cross-model transfer of found coordinates (stage 2+ experiment; no claim
   yet).
5. Relation between the weak-coding-theorem multiplicity term `Z_f(t)` and
   Aleph's leakage vector: when many near-copying prompts generate the same
   target, does preimage multiplicity concentrate on carriers? Open; a
   positive answer would connect section 3's `Z_f(t)` to
   `leakage-formalization.md`.
