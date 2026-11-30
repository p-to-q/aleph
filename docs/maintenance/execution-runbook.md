# Execution runbook: local smoke to larger validation

## Latest checkpoint — 2026-11-30

Read the [terminal Kaggle checkpoint](2026-11-30-terminal-kaggle-checkpoint.md)
before using the historical commands below. Benchmark PR #67 is merged and its
exact tree passed 695 canonical offline tests (four expected skips). D4 offline
proof and the separately reviewed Kaggle 3.12.16 zero-call admission are complete
within their documented scopes. Private formal attempts r1 and r2 are terminal,
scoreless, and their single-create authorizations are consumed. No new Task,
retry or model call is authorized by this runbook. A further evaluation needs a
new reviewed preregistration and coordinated authorization; H2/source authority
and qualified public score/attachment gates remain open.


## Current publication checkpoint — 2026-11-27

Product PR #168 and standalone PR #34 merged the authenticated platform
checkpoint into both release maps. The [HF community checkpoint](https://huggingface.co/datasets/p-to-q/aleph-bench/discussions/2)
is published; this made no dataset Git write and did not publish H2.
The public Kaggle benchmark binds frozen-ladder task v4, while the latest public
task is v16. Both exact versions received metadata-only description/provenance
updates, with no new task, run or model call. Receipt hashes and immutable release
mirrors are recorded in [the release map](../../release-status.json).

H2's owning standalone issue #12 requires the runner, verifier, release builder
and source-authority gate to be merged and green, then generated tagged-source
publication/CAS and independent public readback. Kaggle portable-scorer and
effective-decoding qualification remain separate hosted-execution gates.
Earlier dated receipts below retain their original source and acceptance scope.

GitHub CLI authentication was verified again after the owner reported login recovery.
Repository Actions is enabled, but a fresh `source-parity.yml` dispatch on main
still returned HTTP 422, “Actions has been disabled for this user.” No new run
was created. Authentication recovery therefore does not qualify hosted CI.
The [post-login dispatch receipt](https://github.com/p-to-q/aleph-benchmark/releases/download/v0.2.0.dev1/aleph-actions-post-login-recheck-20261127.json)
retains the exact observed source identities and refusal; no account settings changed.

## Current local route

Use a clean Git source and retain its exact commit. Run `npm ci`, `npm run lint`,
`npm test`, `npm run build` and `npm audit --omit=optional`. Run the built app,
check `/health`, fixture selection, file import/export and unavailable-backend
notices. These checks do not call a model provider.

For the pinned Apple Silicon model smoke, follow
[the live canary receipt](../research/2026-11-27-mlx-canary-receipt.md). Use the
pinned MLX/model snapshot, a new output directory, and explicit timestamp:

```bash
search/.venv/bin/python -m search.engine.canary run --bundle /absolute/new/bundle --created-at YYYY-MM-DDTHH:MM:SSZ
python3 -m search.engine.canary verify --bundle /absolute/new/bundle
python3 -m search.engine.canary_evidence /absolute/new/bundle
```

Run verification again in a separate interpreter with no model runtime. Retain
model/source/tokenizer identities, raw outputs, usage, event stream and projection.
The existing smoke target `42` only checks plumbing and bounded arithmetic.

## Standalone benchmark route

Clone `p-to-q/aleph-benchmark` at the recorded staging tag. Use CPython 3.13 /
UCD 15.1.0 on POSIX and write output outside the source:

```bash
python3.13 -I -S -B scripts/accept-local.py > ../acceptance.json
```

Require clean source, all explicit acceptance steps, skip counts, conformance
vectors and the pinned package-tree digest. Staging acceptance is not authority
cutover, an installed-wheel release, or a model score.

For the earlier 318-test SOURCE-bound checkpoint, check out exact implementation
`30edf95d3378b1ed5bd8c4608d24e0aedf861916` in a fresh standalone clone and run:

```bash
python3.13 -I -S -B scripts/accept-local.py --evidence-dir ../acceptance-evidence
```

The external directory must be new and its parent must exist. Retain its exact
stage output, `SOURCE.json`, `package/` and `receipt.json`; verify source identity
and cleanliness at both ends and equality of SOURCE's package digest with the
actual export. The [318-test acceptance record](evidence/benchmark-source-governance.json)
identifies the tested source and immutable release-asset digest. The older staging
tag remains its own checkpoint and does not provide this newer evidence option.

For the E5 generated-task source checkpoint, use exact implementation
`62058a8b813a071d2dfbf4708b5a7081a6e67a1f` and the same command with a new
external evidence directory. Its [388-test acceptance record](evidence/benchmark-generated-task-source.json)
binds SOURCE, the unchanged scorer package and 38 retained original files.
Keep `generated-source/` with the raw stage logs: it contains the two task files,
strict receipt schema and E5 provenance receipt. The original parent schema is
mechanically reconstructed from four identity constant rebindings. Tests use
fake SDKs and a credential-free child process with network operations denied;
local Unix creation/binding remains available for filesystem boundary tests.
This is offline source validation. Hosted Python/SDK, decoding, portable scorer
qualification and fresh execution authorization are still required before
running those task files on Kaggle.

## Kaggle diagnostic contract — authorization consumed

The following contract records the completed one-shot attempt, not authorization
to create another Task or retry its failed control.


Issue #107 owns the next hosted transition after #106. Check current SDK/catalog,
free quota and absence of active paid automation. Freeze a fresh source/notebook,
model mapping, decoding, call budget, policy and runtime. Preserve at least
max($2,20% of DAILY) and 20% of MONTHLY. Never enable paid overage or paid compute.
Fsync a unique one-shot dispatch journal before task creation. Creation can run
the notebook: do not also invoke `tasks run`, retry an ambiguous create, or use a
new journal to bypass the one-run limit. Complete path: one proposer, four
discovery calls, one fresh protected confirmation. Capture exact task version/run,
raw outputs, usage, quota before/after and a closed archive. Verify offline before
claiming completion. Every failure is retained and stops the run. No public score
or HF numeric update follows from this diagnostic.

The 2026-11-27 authorization has now been consumed by one task/run. See the
[terminal receipt](evidence/kaggle-107-terminal.json): empty prompts are rejected
by this model path. No confirmation completed. Do not rerun the dated runner.
Before another authorization, choose and version a provider-compatible null
control: a shared, non-target-bearing scaffold changes the experimental context
and must be declared and costed for every candidate, not silently substituted
only for the failed control. Alternatively predeclare the null baseline as
unsupported for a model and use an appropriate comparison design. Validate the
actual serialized request shape offline before the next hosted run.

## Offline request-shape admission

The pinned SDK audit is available without another Task or model call. Use a
separate optional environment, not the product environment:

```bash
uv venv --python 3.13 /absolute/new/audit-env
uv pip install --python /absolute/new/audit-env/bin/python 'kaggle-benchmarks==0.6.3' 'openai==3.16.2'
/absolute/new/audit-env/bin/python -I -B scripts/audit-kaggle-request-shape.py --output /absolute/new/request-audit.json
```

Exit 2 means blocked admission; exit 0 means only that the audited request shapes
were preserved, not that a provider accepted them. The command uses a fresh
credential-free child, temporary home, socket/DNS guard and in-memory HTTP
transport. It exercises the real ModelProxy factory, Aleph adapter and OpenAI
serializer; its response is explicitly mocked. It never invokes `run_diagnostic`,
creates a Task, authenticates, or enables another run.

The [source-bound local receipt](evidence/kaggle-request-shape-audit.json) captured
three mock requests and zero network/model calls. Empty candidate text became
`content: null`. The default ModelProxy factory also set `support_temperature`
to false, so requested `temperature=0` became JSON null, including the
confirmation-shaped probe. The discovery/confirmation seeds remained 107/108.
This is a macOS SDK-wire audit, not Linux hosted qualification; the original
hosted run did not retain its wire request or effective provider temperature.
Treat that temperature as unknown. Do not infer deterministic decoding from the
configuration field or silently flip the SDK capability flag. A future policy
must declare supported effective decoding and a faithful control before fresh
bounded execution authorization.

## Larger-scale admission

Freeze a finite target set, controls, metrics, decoding, model versions and
confirmation rules before execution. First one item/model, then a declared small
batch, then a larger pre-budgeted matrix. Require complete evidence and reserve
at each boundary; missing usage stays unknown. Estimate cost from measured small
runs and obtain fresh authorization for spending beyond free allocations.
Implementations already available are the engine, protected confirmation, raw
receipts, offline replay and standalone acceptance. Portable scorer/cross-runtime
proof, full source authority transition, H2 publication, representative multi-model
validation and scientific power/calibration remain separate unfinished gates.
Never scale by waking an expired v10 controller.

## Historical publication status before another release

H1's historical card/Croissant correction is complete; use the
[anonymous snapshot auditor](hf-h1-readback.md) and retained byte-level result
before repeating a historical publication task. Standalone PR #29 now supplies
the independently reviewed offline HF/Croissant wrapper (423 tests / four expected
skips; actual directory/config loading 30/240 rows). H2's current source-authority,
tagged-source publication/CAS and readback requirements are stated above;
Kaggle portable/platform qualification is a separate execution gate.
Standalone [PR #31](https://github.com/p-to-q/aleph-benchmark/pull/31) supplies
only the separately receipted [local macOS wheel candidate](evidence/benchmark-installed-cli.json):
438 source tests / four expected skips, 13 installed replay stages, and unchanged
frozen scorer bytes. Linux installation was still open at that checkpoint and
is qualified in the next section; hosted Python/SDK/effective-decoding proof
remains open. GitHub Actions did not produce a run for that reviewed head;
local acceptance is not hosted CI evidence. This progression grants no new
Kaggle execution authorization.

## Linux installed candidate and current hosted runtime

The [Linux installed-CLI record](evidence/benchmark-linux-installed-cli.json)
qualifies exact standalone source on Docker Linux arm64, CPython 3.13.2 and
UCD 15.1.0. Its 439 tests / three expected skips, 13 installed stages, actual
console execution, matching source/installed mock bytes and reproducible wheels
close the local Linux slice. The archive retains bootstrap and qualification
failures; network-disabled candidate execution is distinct from dependency
preparation. This does not establish hosted Actions execution.

The [zero-call hosted record](evidence/kaggle-runtime-observation.json) is a
completed private runtime observation, not a fresh six-call canary or model
result. Actual Kaggle Python 3.12.16 / UCD 15.0.0 remains incompatible, and the
actor reports supportTemperature=false. Portable scorer and effective-decoding
acceptance must precede another model run. The public legacy task stays intact.

The workflow dispatch account refusal remains an external gate. The earlier
missing HF browser session was resolved by the current community publication
checkpoint above; H2 still requires its source-authority and exact-source
publication acceptance. A release/version update cannot clear those gates.
