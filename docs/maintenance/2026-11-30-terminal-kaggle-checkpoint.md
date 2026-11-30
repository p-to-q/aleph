# November 30 — terminal Kaggle evaluation and accepted source

Product **1.0.5**, benchmark CLI **0.2.0.dev1**, protocol/scorer package **0.2.0**,
portable runtime package **0.1.0**, and historical HF mock **0.1.0** remain
separate version domains. This checkpoint updates their source/evidence map;
it does not rename old binaries, move tags or release a new scientific protocol.

## What is now on GitHub

Benchmark [PR #67](https://github.com/p-to-q/aleph-benchmark/pull/67) merged at
`e0dae63c9ddeb21d103776ffb3c6b361b748fe50`; its tree equals accepted head
`57fe3e2df9054ceee5d77a7d2ee8b9354d5532a3`. Canonical CPython 3.13.2 / UCD
15.1.0 acceptance passed **695 tests with four expected skips**, plus source
parity, governance, generated tasks, package checking and 42/28/4 packaged
scorer-conformance checks. The [exact final-head receipt](evidence/benchmark-r2-canonical-acceptance-20261130.json)
is local offline acceptance, not hosted Actions or independent human review.

The prior C2/D1 checkpoint is historical. Upstream #77/#78/#79 are closed
against their scoped proof/implementation/runtime gates. The [D4 receipt](evidence/benchmark-proof-release-d4-20261130.json)
binds a new proven **offline Linux-matrix** release; old unproven manifests stay
unproven. The [hosted CPython 3.12.16 receipt](evidence/benchmark-cp31216-hosted-20261130.json)
records the separately reviewed zero-model-call runtime admission. Neither
artifact is a numeric model score or source-authority cutover.

## Real model execution: failed, no score

The first private formal attempt stopped at 6/900 after a length-truncated raw
response. The separately preregistered r2 Task v1 ran exactly once, run
`7849529`, and stopped at **129/900**: 128 wire-qualified responses followed by
an empty raw `finish_reason`. It withheld the score. Observed raw usage and
daily/monthly allowance debit reconcile to **USD 0.1951995**; this is not an
invoice or a price quote.

The [compact terminal receipt](evidence/benchmark-r2-terminal-failure-20261130.json)
was independently reconstructed from the retained source/Notebook, one-shot
journal, native Task/run and complete captured response archive. Its SHA-256
is `ceb90341c1365a5fc4303446bf59d70f109f983cbc88e9c78c89b62fde920e6d`.
Raw private responses and Notebook output remain outside Git.

A read-only API refresh at **2026-11-30 00:09:47 UTC / 08:09:47 Asia/Shanghai**
confirmed private Task v1, exactly one terminal run, a null result, unchanged
allowance usage and an unchanged retry-barrier journal. Both Task and backing
Notebook remain unpublished. The authorization is consumed: no retry, recreated
Task, second run or model dispatch is authorized by this checkpoint. Provider
revision and effective decoding remain unknown.

## Current public surfaces and next gate

The public Kaggle Benchmark still displays the legacy frozen-ladder **Task v4**;
its UI rows, zeros and historical 0.25 display are not qualified v0.2 scores.
No new Benchmark revision or v0.2 Task attachment was published. The HF revision
and production `/health` observations are recorded in the [machine checkpoint](evidence/terminal-kaggle-checkpoint-20261130.json).
HF remains the historical mock dataset with H2 unpublished. Production health
returns version 1.0.5; that GET did not test a new hosted model call.

Keep standalone #1/#12/#40/#47 and their upstream research/release gates open.
The next model evaluation needs failure analysis and a distinct reviewed,
preregistered authorization. It must retain all 900 response slots and the
frozen scorer, stay within admitted free quota without paid overage, and pass
raw-evidence/cost reconciliation plus independent canonical replay before any
public score or exact-version attachment. Do not silently relax termination
validation or revive consumed/expired execution queues to obtain a score.
