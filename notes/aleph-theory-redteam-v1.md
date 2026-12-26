# Aleph theory red-team v1

Last reviewed: 2026-12-22

This note tests two materially different theory framings for the current Aleph
program. It is deliberately conservative. The repository now has one
owner-authored Stage-1 target bundle with deterministic predicates and a
single-model development calibration, but no denominator-complete scientific
comparison, fresh confirmation, held-out result, or multi-model observations.

## Framing A: typed measurement of a criterion-sensitive frontier

For a pinned model interface `M`, target `y`, candidate domain `D`, budget
vector `b`, and criterion `c`, define the population reliability of a prompt
`x` as

`r_M(x,y;c) = P_{z ~ Q_c}[ evaluator(M(x; z), y) = 1 ]`.

The criterion-sensitive feasible set is

`F_M(y; c, tau, b) = { x in D_b : r_M(x,y;c) >= tau }`.

The oracle length is the set-valued frontier

`L*_M(y;c,tau,b) = min_{x in F_M} len(x)`, with `infinity` when `F_M` is empty.

An actual search only returns an algorithm- and budget-conditioned upper bound
`Lhat_A,M`, and a fresh confirmation can certify a selected candidate's
reliability without proving global optimality. The useful mathematical result
here is a monotonicity lemma, not a new complexity theorem.

**Nested-frontier lemma.** If `D_b subseteq D'_b'`, `tau' <= tau`, and the
criterion `c'` is weaker in the sense that every `c` success is a `c'` success,
then

`L*_{M}(y;c',tau',b') <= L*_{M}(y;c,tau,b)`.

The proof is set inclusion. Its value is operational: every reported
improvement must identify which domain, criterion, threshold, tokenizer,
copy-policy, and budget component changed. A shorter result across a changed
tier is not a method win.

This framing is defensible as a measurement contract and supports finite exact
tracks, but the lemma itself is elementary. It cannot be the headline theorem.

## Framing B: cross-model shared-coordinate theory

For models `M_1,...,M_k`, define the shared feasible set

`F_shared = intersection_i F_{M_i}(y;c_i,tau_i,b_i)`.

The tempting claim is that a readable or short source-model coordinate should
transfer to another model. There is no such model-free guarantee. A finite
counterexample is enough.

**Transfer no-free-lunch counterexample.** Let the candidate domain contain two
prompts `a,b` with equal length. Construct two deterministic interfaces with
`M_1(a)=y`, `M_1(b)!=y`, `M_2(a)!=y`, and `M_2(b)=y`. Then the source-optimal
coordinate `a` has transfer reliability zero on `M_2`, while `b` is the
target-optimal coordinate. Adding readability labels or source-model length
does not change the construction. Therefore source compression, readability,
or source success alone cannot identify a positive transfer effect.

The strongest theorem-like statement available without additional assumptions
is conditional: if a declared shared subset `S` satisfies a lower bound on
`P[M_i(x)=y]` for every `x in S` and every model `i`, then any confirmed member
of `S` transfers by definition. This is a certification statement, not a
prediction theorem. A predictive transfer claim needs assumptions that tie
models together, such as a measured common-support condition or a preregistered
feature map whose held-out calibration is tested.

## Why provenance remains non-identifiable

For any finite set of evaluated prompts and outputs, construct two latent
worlds with the same model interface on that set. In world `W_copy`, the target
is encoded by the prompt and the model has no relevant memorized association.
In world `W_memory`, the model has the target association and the prompt merely
activates it. If the observable interface agrees on the evaluated prompts,
the likelihood of the collected data is identical while the provenance label
differs. No estimator based only on those observations can recover the label
uniformly. A randomized training/checkpoint intervention or an external source
change is required to identify a causal source effect.

This boundary is stronger than a warning about leakage. It says that natural
prompt-output pairs support accessibility claims, not causal claims about where
the information came from.

## Experimental consequences

1. Keep the primary estimand as the criterion-sensitive frontier and report
   `Lhat` versus finite exact `L*` only on enumerated domains.
2. Treat transfer as a falsifiable secondary axis. Use source-selected prompts,
   target-selected prompts, and a predeclared shared-coordinate set, with
   independent model interfaces and held-out targets.
3. Include an explicit transfer-null control such as the two-permutation
   assignment above. It should be able to produce zero overlap even when both
   models have perfect within-model compression.
4. Do not infer provenance from compression, readability, or a human link score.
   Require a controlled intervention for any causal wording.
5. The paper can claim a new measurement protocol or an empirical law only if
   the real archive contains legal targets, executable evaluator predicates,
   matched baselines, fresh confirmation, and failure-inclusive analysis.

## Claim boundary

The nested-frontier lemma and selection-aware confirmation are useful support
results. The transfer counterexample and provenance non-identifiability result
are boundary results. None establishes a universal transfer law, a global
minimum for open search, or a benchmark score. The current synthetic fixture
remains protocol smoke only.
