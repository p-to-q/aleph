# Benchmark terminal-wire SDK checkpoint — 2026-11-30

This is a source-map follow-up to the November 30 Kaggle terminal-failure
checkpoint. It records later standalone Aleph-Benchmark PR #68 and does not
change any scientific or public release authority.

## Exact merged source and local acceptance

[Benchmark PR #68](https://github.com/p-to-q/aleph-benchmark/pull/68) merged
at `f20964aa7d845db3fa966c0b1ea1df7e44d32724`; Git tree
`8a5f78c181f3007db554ec3459645a998081e58c` equals reviewed head
`b1e9277ac68bb8e1a2dd8a9ba8b273d555c18c90`. The acceptance record reports a
clean CPython 3.13.2 / Unicode 15.1.0 offline run with **697 tests, four
expected skips**, zero model calls, and unchanged scorer conformance (42
fidelity, 28 leakage, 4 unsupported-metric checks). The exact code/test
acceptance source was commit `9d9018c039d9d85171f0f0ce4a9b5fb33ea9a1d5`
(tree `2c0c71bb550c4a1ebbb84d669c7f43de1b60a745`); subsequent changes to the
merged PR head were documentation-only. The receipt and source distinctions
are retained in the [machine checkpoint](evidence/benchmark-terminal-wire-sdk-20261130.json).

The seven-case terminal-wire replay uses exact OpenAI 3.16.2 / HTTPX2 2.16.2
with MockTransport and OS-level network denial. It shows that the SDK preserves
raw response bytes and distinguishes valid `stop`, `length`, empty, explicit
null, and missing termination fields. The qualification gate accepts valid
termination and rejects incomplete termination; each case makes one mocked
request and no external request.

The retained real r2 response's empty `finish_reason` also survives SDK parsing
in the isolated replay, and the existing gate still rejects it. This bounds the
observation to the captured response boundary; it does not identify whether the
provider or proxy translation caused the empty field. It does not justify
coercion, relaxing the gate, or increasing a token limit.

## Hosted and Kaggle readback

A separate source-workflow dispatch against the prior main `e0dae63…` returned
HTTP 422 because Actions were disabled for the current actor. GitHub reported
the repository and workflow enabled; no workflow run was created and no account
setting changed. The 697-test result is local offline acceptance, not hosted CI.

A fresh read-only Kaggle status check confirmed that the already-consumed private
r2 Task v1 remains errored with exactly one errored run (`7849529`); its score
remains null. The existing terminal-failure receipt documents the 129/900 stop
and usage reconciliation. This follow-up issued no model call, task creation,
retry, publication, or Benchmark attachment.

## Version/source map and remaining gates

The product remains **1.0.5**; the standalone CLI remains **0.2.0.dev1**; the
protocol/scorer package remains **0.2.0**; the portable runtime remains **0.1.0**;
and the public HF mock snapshot remains **0.1.0**. These are separate version
axes. Benchmark source authority has not been cut over, HF H2 has not been
published, and there is no qualified v0.2 public Kaggle score or attachment.

This checkpoint supersedes only the benchmark-main pointer in the machine
release map. It does not supersede the r2 terminal receipt, move tags, alter
frozen scorer bytes, or close Aleph-Bench #1/#12/#40/#47 or Aleph #55.
