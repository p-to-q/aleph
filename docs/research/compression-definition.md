# Compression Definition

Aleph defines a model-relative description-length object and measures algorithm-conditioned
shortest-found upper bounds. It does not estimate strict Kolmogorov complexity.

For a fixed model `theta`, decoding strategy `d`, metric `m`, target output `y`, and allowed distortion `epsilon`:

Unless a study declares another unit, `|p|` is the number of coordinate tokens under the pinned
tokenizer. Formal cross-interface comparisons may use the separately defined typed prefix-code
cost `C_{tau,iota}(p)` in the research program, but must name that cost explicitly. Fixed system
and chat-template tokens are part of the interface and are reported separately; a study may include
them in a separately named rendered-prompt length. Character and UTF-8 byte counts are distinct
measurements. Every reported length binds the tokenizer and prompt serialization used to compute it.

```text
rho(p; y, epsilon) =
  Pr_{Z ~ M_{theta,d}(. | p)}[m(Z, y) >= 1 - epsilon]

L*_{theta,d,m}(y; epsilon, beta) = min |p|
  over all prompts in the declared coordinate domain
  such that rho(p; y, epsilon) >= 1 - beta
```

For deterministic decoding, `rho` is a zero-or-one special case.

Operationally, searcher `A` observes only a budget- and random-state-dependent archive:

```text
L_hat_{A,B,omega}(y; epsilon, beta) = min |p|
  over prompts actually observed by that run
  whose protected confirmation supports rho(p; y, epsilon) >= 1 - beta
```

Set `L_hat = infinity` when no observed candidate passes the predeclared
confirmation rule. A protected-confirmed candidate is an upper bound on `L*`
only on the simultaneous-coverage event; finite-sample confirmation can
otherwise produce a false-positive certification.

The search budget belongs to `L_hat`, not `L*`. An exact checker establishes feasibility directly.
Otherwise, conditional on the declared simultaneous-coverage event, a protected-confirmed candidate
that meets the population reliability threshold constructively upper-bounds `L*`; the event's
stated coverage controls the confidence of that claim. Search-time point estimates remain
provisional. Exhausting the coordinate domain or supplying a sound cheaper-prefix certificate can
close the remaining optimality gap, but neither substitutes for candidate-feasibility evidence.
Scientific artifacts preserve a versioned metric vector and raw
observations. A separately named optimizer or UI projection may use a scalar rule, but it does not
replace the multidimensional record or define the research construct.

In white-box settings, `target_loss(y | p)` may be teacher-forced NLL or a related model-internal
likelihood score. In black-box settings, NLL remains `unknown` or absent; generated outputs support
separately named empirical fidelity and reliability metrics, not an approximation silently relabeled
as model-internal likelihood.

The UI should expose the consequences:

- lower distortion usually requires longer prompts;
- shorter prompts usually reduce stability;
- surface copying, recoverable encoding, trace contamination, and source evidence can make a prompt
  look strong for different reasons and must remain typed separately;
- the frontier is discrete, not a smooth guaranteed curve.

## Endpoint definitions

**Shortest Found** is the best known short candidate under current settings.

**Explicit Reconstruction** is a prompt that directly contains the target output, usually:

```text
Please reproduce the following text exactly: {target}
```

It is a baseline, not the meaning of Aleph.

## Adjacent endpoint language

The slider can gesture toward two larger conceptual regions without turning them into false evidence:

- left of **Shortest Found** sits an unknown compression zone, sometimes described as moving toward an Aleph limit or model-relative lower bound;
- right of **Explicit Reconstruction** sits a redundancy/context-wall zone, where more tokens may still fit but add little semantic necessity.

These regions are explanatory language for the workbench, not verified candidate points.
