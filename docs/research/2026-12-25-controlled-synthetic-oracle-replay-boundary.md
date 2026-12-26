# Controlled synthetic oracle and replay boundary

This note corrects the software-validation semantics for the controlled
synthetic generator and replay verifier. Outputs from the corrected generator
are `syntheticOnly=true` and `scientificUse=false`. They validate finite
enumeration and receipt handling only. They are not model, scientific, or
natural-task results.

## Exact finite-space scope

The declared finite candidate set is the six strings generated from one target
token and the five fixed prefixes. The corrected synthetic oracle evaluates
each candidate's raw output with the declared normalized exact-match predicate.
Its objective is minimum candidate UTF-8 byte length among successful
candidates, subject to the declared synthetic evaluator-call and byte budgets.
The receipt separately labels whitespace-delimited word count as `words` and
UTF-8 byte count as `promptUtf8Bytes`. It makes no model-token claim. Model
input/output token counts in execution receipts remain executor-reported model
token units and are independent budget fields.

If no successful candidate is feasible, the optimum is explicitly `null`,
with `feasible=false`. If the evaluator-call budget prevents complete coverage
of all byte-feasible candidates, `completeEnumeration=false` and the optimum
also remains `null`. Enumeration does not establish a population-reliability
frontier, a model oracle, or any optimum outside this exact finite candidate
set, predicate, synthetic executor, and resource definition.

## Replay boundary

Replay binds the archived evaluator implementation and predicate, reconstructs
the generator's target identities, verifies candidate membership, recomputes
candidate and confirmation match values from raw observations, recomputes
terminal statuses from confirmation rows, validates candidate freeze rules,
checks declared resource limits, and binds the frozen seed receipts, comparison
contract, target/method freeze identities, confirmation seed set, observation
counts, and canonical manifest and budget schemas. A self-redigested status,
match value, identity field, protocol field, or non-budget manifest change does
not pass these semantic checks. Replay establishes internal consistency against
this implementation. It does not authenticate that raw observations were
actually produced by a model or executor.

Executor-reported runtime identity and resource observations remain assertions
inside this synthetic receipt. Their internal consistency can be checked, but
replay does not authenticate the executor, runtime, or origin of those claims.

## Historical receipt status

Checked-in historical JSON and JSONL receipts are retained byte-for-byte. In
particular, `search/pilot_a/controlled-synthetic/receipt-v3-live-qwen-budget128-probeOK-20261222.json`
and its execution wrapper remain historical records. Their prior finite-oracle
field selected by prompt-string length without evaluating the declared exact
success predicate or feasibility. That oracle field is superseded and invalid
for exact-optimum claims. The receipt's historical runtime observations and
accounting are not rewritten by this correction, and no new model calls or
scientific payloads are produced here.

The corrected generator is code-defined and versioned by its explicit
synthetic predicate and cost fields. No replacement scientific execution
receipt is created by this change.
