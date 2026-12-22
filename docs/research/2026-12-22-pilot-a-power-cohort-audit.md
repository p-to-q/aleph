# Pilot-A power and cohort-size audit

**Status:** fail-closed planning analysis. This note creates no target cohort,
changes no receipt, and reports no scientific result. Numerical scenarios below
are design illustrations, not evidence about Aleph or a registered target
population.

## Estimator and independent unit

The current Pilot-A paired estimator computes paired target/seed differences,
takes a median within each mapped generator family, then takes the median of
those family aggregates. Generator families are the independent units. Tetrads,
targets, and repeated seeds within a family do not increase the independent
family count. The estimator requires a complete family map, an attested
independence assumption, and 100% complete paired family coverage. If a family
contains any incomplete pair, the result is `inconclusive`; failures remain in
the archive and denominator.

The four Stage-2 construct categories (`exact-structured`,
`semantic-transformation`, `behavioral-instruction`, and
`boundary-contrastive`) are strata, not independent generator-family identities.
The current family-map contract explicitly reports that its `family` values
are construct strata. Therefore the planned 64 tetrads, or 4 construct labels,
cannot be counted as 64 or 4 independent families. No independent family count
is currently established for Stage 2.

## Exact sign-test thresholds

For a family-level paired sign-test illustration with no zero differences,
the table gives the minimum number of positive family signs needed for a
two-sided exact binomial test at alpha 0.05. Ties reduce the number of
informative signs, so the cutoff must be recomputed on the nonzero differences.
This sign-test rejection rule is distinct from the registered estimator's
confidence interval and is not a replacement analysis.

| Independent families with nonzero signs | Positive signs required | Null two-sided p-value at cutoff |
| ---: | ---: | ---: |
| 4 | impossible | minimum attainable p is 0.125 |
| 6 | 6 | 0.03125 |
| 8 | 8 | 0.00781 |
| 12 | 10 | 0.03857 |
| 16 | 13 | 0.02127 |
| 32 | 23 | 0.02006 |
| 72 | 45 | 0.04437 |

Six independent, nonzero family signs are only the mathematical minimum for
any two-sided rejection at this alpha. They do not provide adequate power for
small or moderate effects.

## Illustrative effect scenarios

To expose sensitivity without claiming it matches the registered metric, this
calculation assumes one binary outcome per independent family, independent
Bernoulli outcomes within a pair, method A success probability 0.50, and method
B probability `0.50 + d`. The effect `d` is therefore a risk difference of
0.10, 0.25, or 0.40. Tied family outcomes are retained and the exact sign test
uses only nonzero differences. The values below are exact binomial sums, not
Monte Carlo estimates. Power is conditional on the estimator being available
and all declared families being complete.

| Independent families | Sign cutoff if all nonzero | Power d=0.10 | Power d=0.25 | Power d=0.40 |
| ---: | ---: | ---: | ---: | ---: |
| 6 | 6 | 0.001 | 0.003 | 0.008 |
| 16 | 13 | 0.037 | 0.174 | 0.539 |
| 32 | 23 | 0.081 | 0.442 | 0.922 |
| 72 | 45 | 0.175 | 0.836 | 1.000 |

This model is only one possible paired outcome distribution. Correlation between
methods, family-level aggregation, ties, repeated target composition, and a
continuous metric can materially change power. These values must not be
transferred to the estimator as a formal power guarantee.

## Failure-rate sensitivity under the current gate

For a transparent operational scenario, let `r` be the probability that an
independent family has at least one incomplete paired row. Because the current
estimator fails closed when any declared family is incomplete, the probability
that all `N` declared families pass the completeness gate is `(1-r)^N` under
independent family-level failure. This is analysis availability, not statistical
power and not an estimated field failure rate.

| Declared independent families | Availability at r=0% | Availability at r=10% | Availability at r=25% |
| ---: | ---: | ---: | ---: |
| 16 | 1.000 | 0.185 | 0.010 |
| 32 | 1.000 | 0.034 | 0.0001 |
| 72 | 1.000 | 0.0005 | <0.000001 |

A per-target or per-run failure rate cannot be substituted for `r` without a
frozen family size and a rule that maps terminal rows to family completeness.
The strict availability decline means cohort inflation alone does not solve
missing paired outcomes. Do not recode failures as ordinary zero scores or drop
them after observation. Any alternate failure-aware estimand needs to be
specified and tested before confirmation.

## Confidence-interval width

The registered estimator's interval is an exact sign interval on family-level
aggregates, with endpoints taken from observed order statistics. Its numeric
width cannot be computed from family count alone. It depends on the observed
family-level values and their distribution. For a metric known to lie in `[0,1]`,
its worst-case width is at most 1.0. For an unbounded metric, no finite
family-count-only upper bound exists.

The current implementation returns the full observed range for sample sizes
where its first admissible sign rank is one. Consequently, a normal-approximate
rate interval such as the 0.49 figure in the controlled-synthetic study is not
the registered estimator's interval width. For outcomes bounded to `[0,1]`, the
current width is the observed family maximum minus minimum, between 0 and 1.
Family count alone does not determine it.

| Independent families | Current exact interval endpoints | Width from family count alone |
| ---: | --- | --- |
| 6 | observed minimum to observed maximum | unknown, at most 1.0 for `[0,1]` outcomes |
| 16 | observed minimum to observed maximum | unknown, at most 1.0 for `[0,1]` outcomes |
| 32 | observed minimum to observed maximum | unknown, at most 1.0 for `[0,1]` outcomes |
| 72 | observed minimum to observed maximum | unknown, at most 1.0 for `[0,1]` outcomes |

Do not label `1.96 / sqrt(N)` or a plug-in binomial width as a CI-width result
for this estimator. A separate code review should decide whether to retain the
deliberately conservative interval or implement the narrowest central exact sign
interval with tests; this note does not change estimator behavior.

## Cohort recommendation and limits

A six-family cohort is only a minimum for a possible two-sided sign-test
rejection. Under the explicit binary illustration above, 72 **complete,
independent generator-family clusters** are needed to reach approximately 80%
power for a 0.25 risk difference. This is a conditional planning reference,
not a recommended scientific sample size, because the endpoint distribution,
plausible effect, within-pair dependence, family-size distribution, and
family-level failure rate are not empirically established. At a hypothetical
10% family incompleteness rate, the current all-complete gate has only about
0.05% availability at 72 families.

Accordingly, no confirmatory minimum cohort can be recommended from current
artifacts. Before freezing one, define independent generator-family lineages
separately from construct strata, freeze the primary metric and effect scale,
specify within-family target/seed aggregation and failure handling, then run a
family-clustered power simulation for that exact estimator and target split.
Until those inputs and a valid family map exist, the 64-tetrad Stage-2 plan is
protocol metadata only and all family-level inference remains inconclusive.
