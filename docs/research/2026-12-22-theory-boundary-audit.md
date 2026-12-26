# Aleph theory boundary audit v1

Date: 2026-12-22

## Scope

This audit checks whether the current Typed Inverse Access framing supports a
real mathematical contribution. It separates formal facts that are useful for
the protocol from results that could carry a paper-level theory claim. No
claim below relies on the synthetic calibration archive as scientific data.

## Proposition 1: shortest-after-confirmation certificate

Let the full development transcript `D_dev` freeze a candidate set
`C(D_dev)` with `|C| <= K_max`, a finite family of `R` constraints, the target
universe, endpoint, candidate/attempt universe, threshold `tau`, and all
analysis choices. Let `G` fresh confirmation units be independent draws from a
declared family-level sampling law and independent of the full development
transcript. For each candidate/constraint cell, let `Z_g(c,r)` be the
predeclared unit-level outcome in `[0,1]`. A unit can be one independent
source/template-family block, with any within-block weighting fixed in advance.
Operational failure is mapped to zero only when that composite endpoint is
predeclared; missing or unverified units otherwise make the analysis
inconclusive. Define the empirical mean
`theta_hat(c,r) = mean_g Z_g(c,r)`. Nominal units that share a source or
template lineage are not independent. If the design crosses task and template
lineages, its uncertainty method must respect dependence in both dimensions
rather than counting each cross-cell as an independent block.

`eps = sqrt(log(2 K_max R / alpha) / (2 G))`.

Conditional on the full development transcript and the frozen design, with
probability at least `1-alpha`, every cell satisfies
`|theta_hat(c,r)-theta(c,r)| <= eps`, where `theta(c,r) = E[Z_g(c,r)]` under the
declared family-level sampling law. This is Hoeffding plus a union bound and
does not require independence between candidate/constraint cells. It does
require independent bounded confirmation units within each cell. Accepting
only candidates with `min_r theta_hat(c,r) >= tau + eps` yields simultaneous
lower-bound certification `theta(c,r) >= tau` for every accepted cell.
Selecting the shortest candidate after this certificate preserves the same
guarantee for the frozen finite candidate set. It does not prove that the set
contains a globally shortest feasible candidate.

### Proof sketch

Condition on the complete `D_dev` and its frozen candidate, endpoint, threshold,
and analysis choices. Hoeffding bounds each mean of independent `[0,1]`
family-level outcomes. Allocate `alpha/(K_max R)` to each cell and union-bound
over at most `K_max R` cells. The final shortest-candidate selection is
measurable with respect to the already-certified intervals and does not reopen
the sample. If the deterministic `K_max` cap holds only with probability at
least `1-beta`, the total failure probability is at most `alpha+beta`. Any
confirmation peek, retry, candidate expansion, or threshold change requires a
fresh split or a predeclared multiplicity/anytime-valid procedure.

### Status

This is standard concentration plus sample splitting, not a novel theorem.
The estimand is the expected predeclared unit-level outcome under the named
family sampling law. A population interpretation requires that law to be
representative of the claimed population. The guarantee does not identify a
mean paired contrast or a median paired difference. Aleph's defensible
contribution is the typed composition of candidate-budget, constraint-family,
evaluator, lineage, and receipt identities, together with the selection-bias
counterexample. The paper must not call this a new confidence bound or an
open-world reliability certificate.

The current Stage-2 row field called `family` denotes a construct stratum, not
an independent generator/template lineage. The family map therefore cannot
instantiate the independent-unit assumption. The current public paired
estimator targets a median of family-level paired differences, not the
candidate-by-constraint pass probability above. Its contract must remain
inconclusive until source/template-family IDs are independently recorded and
the estimand-specific endpoint and failure policy are frozen. The six-model
local MLX grid also does not instantiate this proposition: its 48 rows per
checkpoint are six fixed prompts crossed with eight fixed synthetic targets,
not independent family draws, and its artifacts are excluded from scientific
denominators.

### Counterexample when confirmation is reused

Take `K` candidates, all with true pass rate `tau-delta`, and reuse the same
`n` discovery samples to select the shortest empirical passer. If
`q=P{Bin(n,tau-delta)/n >= tau}>0`, the chance that at least one candidate
passes is `1-(1-q)^K`, which approaches one as `K` grows. A shortest-found
result can therefore violate `tau` with high probability.

## Proposition 2: criterion frontier inclusion and strict separation

For a fixed target and model interface, let exact acceptance imply semantic
acceptance. Define the feasible sets under threshold `tau` as `F_exact(tau)` and
`F_sem(tau)`, and the corresponding length frontiers as
`L_exact=min_{p in F_exact}|p|` and `L_sem=min_{p in F_sem}|p|`, with infinity
for an empty set. Then

`F_exact(tau) subseteq F_sem(tau)` and `L_sem <= L_exact`.

The inequality can be strict or involve an infinite gap. A one-token prompt can
produce a semantic paraphrase while an `n`-token prompt is needed for exact
reconstruction, giving `L_sem=1` and `L_exact=n`; exact reachability may also
fail while semantic reachability remains finite.

### Status

The inclusion is elementary and not a theory headline. Its value is a
benchmark invariant and a falsification check. Any reported `L_sem > L_exact`
under a sound evaluator indicates a metric, threshold, or implementation
violation. Exact, structured-behavioral, and semantic tracks must remain
separate estimands. A semantic judge is part of the evaluator contract and
requires its own frozen digest and threshold.

## Proposition 3: paired block median coverage

Let `Delta_1,...,Delta_B` be IID paired target-block contrasts for one
predeclared comparison, with population median `m`. Let `M_B` be the sample
median. For any interval `[Delta_(j), Delta_(B-j+1)]` whose binomial sign tail
under `Binomial(B, 1/2)` is at most `alpha/2`, the interval covers `m` with
probability at least `1-alpha`, assuming the median is well-defined in the
usual weak sense `P(Delta <= m) >= 1/2` and `P(Delta >= m) >= 1/2`.
No Gaussian or equal-variance assumption is required.

### Proof sketch

The number of observations below `m` is stochastically bounded by a
`Binomial(B,1/2)` variable. The event that the order-statistic interval misses
`m` is contained in one of the two binomial tails. A union bound gives the stated
coverage. Ties require the weak-median convention and a declared tie policy.

### Status and limitation

This supports the current exact sign-interval estimator as a robust descriptive
estimator of a block-level population median. It does not identify a mean,
model-wide average, or causal effect. Its IID block assumption is substantive,
and the current caller-provided attestation does not prove independence. Missing
or failed pairs must remain inconclusive rather than being dropped. The
minimum-block gate is a precision/readiness rule, not a theorem.

## What could become a real theory contribution

A paper-level theorem would need one additional domain-specific result beyond
these standard facts. The most plausible routes are:

1. A finite-domain lower or upper bound linking candidate-budget `K`, criterion
   family size `R`, and confirmation cost to the selection-aware frontier, with a
   matching construction or counterexample.
2. An intervention-based theorem showing when a declared source/target relation
   forces a measurable shared-coordinate gap, rather than merely observing a
gap.
3. A theorem connecting a frozen common-support rule to a bounded frontier
   distortion under readable/raw or cross-interface transfer.

Without such a result, the strongest honest theory role is a formal measurement
layer: exact finite-domain invariants, selection-after-confirmation validity,
criterion separation, and robust paired estimands. The empirical typed-access
phenomenon remains the main potential contribution.

## Required experiments for the theory layer

- Enumerate a finite prompt domain and verify exact optimum, certificate
  coverage, and the discovery-only optimism counterexample.
- Vary `K`, `R`, `n`, and `alpha` to test the predicted logarithmic confirmation
  cost while keeping the target block fixed.
- Construct exact/semantic pairs with known strict frontier separation.
- Simulate paired block contrasts with dependence violations to quantify the
  failure of the IID sign interval and verify the fail-closed policy.
