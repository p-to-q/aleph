# Aleph controlled private target store v1

Status: design contract, not a scientific result

This note defines the smallest store and freeze layer that can turn a local
development bundle into an admissible confirmation/held-out run. It does not
make the checked-in Stage-1 records protected. Those records remain calibration
material because the confirmation and held-out JSONL files are visible in the
review branch.

## Identity layers

Keep the two bundle identities already used by Stage-1 separate and link them
explicitly.

| Identity | Meaning | Required binding |
| --- | --- | --- |
| `privateBundleDigest` | Canonical digest of the exact split records supplied to a run | `targetSetId`, `targetSetDigest`, `split`, ordered record digests, and no public metadata |
| `bundleMetadataDigest` | Canonical digest of the store metadata and policy | rights receipt, provenance ledger, contamination screen, evaluator protocol, renderer revision, copy policy, split inventory, and `privateBundleDigest` |

The public run projection carries both digests. A receipt that carries only one
of them is incomplete. Neither digest reveals target material.

## Minimal store artifacts

### 1. Public target-set declaration

Use the existing metadata-only target set with `targetSetId`,
`targetSetDigest`, split, stratum, target digests, source kind, contamination
status, and screen evidence digest. The declaration must not contain payload,
predicate, answer-key, or renderer text.

### 2. Private store manifest

Create an append-only `aleph-pilot-a-private-store/0.1.0` manifest with these
fields.

```text
storeId
version
targetSetId
targetSetDigest
split
privateBundleDigest
bundleMetadataDigest
rightsReceiptDigest
provenanceLedgerDigest
contaminationLedgerDigest
evaluatorProtocolDigest
rendererRevision
recordCount
accessPolicyDigest
status = sealed | released | revoked
```

The manifest is stored outside the repository or in an ignored private root.
The public projection contains the two bundle digests, the target-set digest,
the split, and the manifest digest. The private root contains the JSONL records
and the full rights/provenance/contamination receipts.

### 3. Fresh-selection freeze

Before confirmation access, write an append-only
`aleph-pilot-a-selection-freeze/0.1.0` artifact containing:

```text
freezeId
manifestDigest
targetSetId
targetSetDigest
discoveryBundleDigest
candidateSetDigest
candidateCount
selectionRuleDigest
confirmationSampleSetDigest
confirmationRandomnessDigest
evaluatorProtocolDigest
modelIdentityDigest
createdAt
```

`candidateSetDigest` is computed from the complete candidate list, including
rejected and failed candidates. `confirmationSampleSetDigest` names the fresh
generation allocation and is created before any confirmation output is read.
The confirmation randomness identity must be independent from discovery
randomness. A freeze cannot be amended in place.

### 4. Access receipts

Every private-material read emits an append-only
`aleph-pilot-a-store-access/0.1.0` receipt with the store manifest digest,
private bundle digest, phase, role (`discovery`, `confirmation`, or `held_out`),
allowed target IDs, purpose, timestamp, and status. A discovery receipt may
name development IDs only. Confirmation and held-out receipts must be denied
until the freeze and phase-release conditions below are satisfied.

## Fail-closed checks

The loader or promotion gate must reject a run when any of these checks fail.

1. `targetSetDigest` does not recompute from the public target-set artifact.
2. The private records contain a duplicate, extra, missing, or wrong-split ID.
3. Any `targetDigest` or `materialDigest` does not match its canonical record.
4. The private-record digest and full metadata digest are conflated or are not
   linked by the store manifest.
5. Rights, provenance, contamination, evaluator, renderer, or copy-policy
   digests are absent or disagree with the store manifest.
6. A discovery request names confirmation or held-out IDs, paths, or bundle
   digests.
7. Confirmation is requested without a sealed selection freeze, a fresh sample
   set, independent confirmation randomness, or a frozen evaluator protocol.
8. Held-out material is released before confirmation receipts, archive replay,
   and the analysis manifest are sealed.
9. An access log is missing, mutable, or inconsistent with the requested phase.
10. The public projection omits either bundle identity or exposes payload text.

## Minimal execution sequence

1. Keep the checked-in Stage-1 bundle calibration-only. Do not relabel its
   `held_out` files as protected evidence.
2. Materialize a fresh private store outside Git with new store, split, and
   bundle identities. Recompute rights, provenance, contamination, evaluator,
   and renderer digests from that material.
3. Run discovery on development only. Archive every terminal state and emit
   discovery access receipts.
4. Seal one selection-freeze artifact. Do not inspect confirmation outputs
   before its digest is fixed.
5. Run the frozen candidates on the fresh confirmation sample set. Emit access,
   source, output, evaluator, and archive receipts with both bundle digests.
6. Keep held-out sealed until confirmation replay and the promotion gate pass.
   Then run held-out once under a separate release receipt.
7. Open the scientific denominator only after archive coverage, replay, failure
   inclusion, and all cross-object digests pass. Otherwise report readiness-only.

## Current implementation gaps

The existing `target_material.py` validates record shape, split coverage, target
digests, and material digests. `search/pilot_a/protected_store.py` now adds
strict append-only parsers for the private-store manifest, selection-freeze,
store-access receipt, and phase-release declaration. Store `split=development`
maps to access `phase=discovery`, while `confirmation` and `held_out` retain
their names. The validator requires v2 manifest target-set identity, exact
store/bundle bindings, a granted access receipt, and freeze/release identities
for confirmation and held-out reads. Historical `PilotManifest/0.1.0` records bind only
`targetSetId` and remain replayable without modification. New scientific runs
should use `PilotManifest/0.2.0`, which requires an explicit top-level
`targetSetDigest` copied from the independent target-set artifact. The parser
never infers this digest from the manifest's target rows, and a 0.1 record must
not be upgraded in place because that would change its canonical digest and
invalidate historical receipts. The promotion gate accepts digest-bearing
mappings for private material and freeze artifacts. The new validator does not
load payloads or execute predicates, and it does not itself create a scientific
denominator. These are the minimum code slices before a real fresh-confirmation
run can be called protected.

The current Stage-1 run remains useful as a model-free development calibration.
It does not satisfy this store contract, establish a protected denominator, or
support a reusable public leaderboard.
