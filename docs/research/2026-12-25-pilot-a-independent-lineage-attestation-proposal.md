# Pilot A independent-lineage attestation proposal

**Status:** design proposal only. This note defines a possible executable gate
for a future version of `binary_endpoint_estimator`. It does not establish that
an issuer, trust root, eligible scientific cohort, or valid attestation
currently exists. It authorizes no inference, interval, or scientific result.

The protected-cohort protocol already requires frozen lineage provenance,
independent review, and a trust rule. The current Stage-2 family map proves
membership in construct/tetrad strata, while the binary estimator's
self-digested envelope proves only its own structural bindings. This proposal
specifies the additional artifact and verifier boundary needed to close that
gate. It does not change estimator behavior: absent successful verification,
lineage effects and intervals remain unavailable and the result remains
`inconclusive`.

## Security boundary

Three claims must remain separate.

1. **Canonical digest consistency** means the bytes or canonical object match
   a declared digest. It detects changed content only when the expected digest
   is obtained from a trusted channel. Anyone can alter a self-digested object
   and recompute its digest. A digest alone does not identify an author, prove
   origin or time, or establish the truth of a claim.
2. **Signature authentication** means a private key signed particular payload
   bytes and the verifier accepts that key under a separately trusted policy.
   A valid signature does not establish that the issuer is independent or that
   the assertion is true.
3. **Claim validation** means the verifier checks that an authenticated issuer
   was eligible and independent under a predeclared policy, that its evidence
   supports the lineage relation, and that every bound study artifact matches.
   This still yields evidence under a declared rule, not mathematical proof of
   real-world independence.

Caller-supplied trust registries cannot authorize inference. The verifier must
load a policy from a verifier-controlled location or accept a policy artifact
whose signature chains to a trust root pinned outside the caller's submission.
The pinned policy digest, permitted issuer identities and roles, allowed
attestation scope, validity and revocation rules, and policy version must be
visible in the verification result. If the verifier has no pinned root or
cannot establish the policy chain, verification is unavailable and inference
is closed.

## Proposed signed payload

Proposed schema identifier
`aleph-pilot-a-independent-lineage-attestation/0.2.0`. The payload is a strict,
unknown-field-rejecting object serialized with the repository's pinned
`aleph-canonical/0.2.0` profile. Sign the exact canonical payload bytes. Do not
sign an envelope containing its own digest or signature.

| Field group | Required content |
| --- | --- |
| Purpose and version | `schema`, `purpose` fixed to Pilot A independent-lineage assignment, `attestationId`, and `analysisProtocolDigest` identifying the frozen estimator protocol and endpoint. |
| Issuer claim | `issuerId`, `issuerCredentialDigest`, `issuerRole`, `trustPolicyDigest`, `trustRootDigest`, `issuedAt`, `validFrom`, `validUntil`, and `epoch`. Their trust is established outside this payload by the verifier's pinned policy and root. |
| Frozen study | `stage2BundleDigest`, `targetSetDigest`, `freezeDigest`, the digest of the canonical existing Stage-2 family map, `split`, `targetCoverageDigest`, and an exact sorted `targetIds` list or a digest plus independently retrievable immutable list. Coverage must equal the estimator's frozen coverage, not a caller-selected subset. |
| Lineage assignment | Sorted rows containing `targetId`, `targetDigest`, `tetradId`, `constructFamily`, `sourceKinds`, and `lineageId`, plus a digest of the complete canonical row list as the independent-lineage map digest. The verifier checks exact one-to-one target coverage, no duplicate targets, and that lineage IDs are not inferred from construct family or tetrad labels. |
| Source provenance | Per target, bind the Stage-2 `materialDigest`, rights receipt digest, `sourceDigest`, and `payloadDigest`, contamination receipt digest and `inputDigest`, and the provenance/evidence digest supporting the source-to-lineage relation. Bind the aggregate rights and contamination ledger digests as carried by the frozen bundle. |
| Evaluator contract | Bind the evaluator code and protocol digests for every target, or the common digest where they are identical. A lineage assignment cannot be transferred to a changed evaluator/cohort without a new attestation. |
| Replay context | Bind the Stage-2 freeze epoch, split, protocol digest, coverage digest, unique `attestationId`, issuer-monotonic sequence or nonce, and a verifier-checked validity window. A fresh attestation is required for a changed cohort, split, protocol, or epoch. The verifier keeps accepted IDs/sequences and supersession state in trusted storage so replay checks do not depend on caller-provided history. |

The signing envelope should carry an explicit payload type and one or more
signatures over the canonical payload. The verifier must reject a payload type
or schema mismatch, noncanonical bytes, unsupported algorithms, missing
signatures, and signatures not accepted by the pinned policy. A signature's
key ID is a lookup hint, not an authority. If multiple signers are required by
policy, all required distinct identities and roles must verify.

## Issuer independence and verifier policy

Issuer independence cannot be established by a field inside the issuer's own
signed statement. A future policy needs an independently governed credential
process, pinned before target outcomes are opened. At minimum, an authority
other than the study submitter and attestation issuer must issue or approve a
credential that binds the issuer's verified identity, organization, role,
permitted purpose, scope, and validity period to an accepted key. Policy must
also define disqualifying involvement in target/source creation, cohort
selection, evaluator construction, analysis, and outcome access. The issuer
must provide evidence for these predicates, and a separately authorized
reviewer or governance process must record the decision and evidence digest.
Self-asserted independence, a self-signed registry, a signature by an
unregistered key, or a caller-designated registry fails this gate.

The verifier checks, in order:

1. Parse the strict schema and verify canonical bytes and all internal digests.
2. Verify the envelope signature(s) against the externally pinned policy and
   root, including identity, role, scope, validity, and revocation state.
3. Verify the issuer credential and independently recorded independence review
   against the policy. Reject a credential issued by the same principal whose
   independence it asserts.
4. Recompute the Stage-2 bundle, target-set, freeze, coverage, assignment,
   rights, contamination, source payload, evaluator, and protocol bindings
   from the authoritative artifacts. Check exact target coverage and frozen
   split membership.
5. Reject stale, replayed, expired, revoked, superseded, mismatched, or
   synthetic-only evidence using trusted accepted-ID/sequence and
   supersession state. Bind the accepted attestation digest into the estimator
   output so later results identify exactly which policy and attestation were
   used.

## Fail-closed result states

| Condition | Verifier result | Estimator consequence |
| --- | --- | --- |
| Missing attestation, trust root, pinned policy, credential, or independence review | `unavailable` | `inconclusive`, no lineage effects or interval |
| Malformed/noncanonical payload, digest mismatch, incomplete coverage, invalid signature, or artifact-binding mismatch | `invalid` | Reject input; no estimate |
| Unknown, out-of-scope, expired, revoked, or independence-unverified issuer | `untrusted` | `inconclusive`, no lineage effects or interval |
| Synthetic-only evidence, stale epoch, replay, or superseded attestation | `ineligible` | `inconclusive`, no lineage effects or interval |
| All signature, trust, independence, provenance, and coverage checks pass | `verified` | Eligible for the separately preregistered estimator gate; this alone is not a result or authorization to claim scientific validity |

Missing and corrupt evidence remain distinct from an explicit terminal method
failure. Nothing in this attestation changes the estimator's failure-as-zero
rule for an observed terminal failure, or permits missing evidence to become a
score.

## Standards analogy only

The following primary specifications supply useful artifact vocabulary and
cryptographic envelope patterns. Their existence does not validate Aleph's
independence predicates, source claims, or scientific cohort.

- **DSSE protocol** — <https://github.com/dsse-lf/dsse/blob/master/protocol.md>.
  The relevant component is the envelope carrying `payloadType`, exact payload
  bytes, and signatures over pre-authentication encoding (PAE), which binds the
  payload type and length. Aleph would still define its own trusted identities
  and issuer-independence policy.
- **in-toto Statement v1** —
  <https://github.com/in-toto/attestation/blob/9294e52190339981e15ff4a8196c44b24dd95fbc/spec/v1.0/statement.md>.
  The relevant components are digest-addressed `subject`, `predicateType`, and
  `predicate`. These organize a claim around exact artifacts and a typed
  predicate, but do not decide whether an issuer is independent.
- **SLSA Provenance v1.0** — <https://slsa.dev/spec/v1.0/provenance>.
  The relevant fields are `buildDefinition` with build type, external
  parameters, and resolved dependencies, and `runDetails` with builder identity,
  invocation metadata, and byproducts. This is a vocabulary analogy for
  separating frozen cohort definition from attestation execution evidence.
- **Sigstore Cosign blob signing** —
  <https://docs.sigstore.dev/cosign/signing/signing_with_blobs/>. The relevant
  components are a signature, identity-bearing certificate, and optional
  transparency-log bundle/checkpoint used to verify keyless signing and record
  inclusion. Identity and transparency evidence authenticate a signing event
  under Sigstore's trust model, not the truth of the lineage claim or Aleph's
  independence rule.

## Current boundary

As of this proposal, no valid independent issuer, verifier-pinned trust root,
or verified scientific Stage-2 cohort is available. The current synthetic
calibration observation receipts are smoke-only and cannot satisfy this
proposal. Keep the production inference gate closed until a separately
reviewed schema, trust policy, credentialing process, real cohort evidence,
verifier implementation, and adversarial tests exist. This note is a design
input only and must not be cited as evidence that any of those prerequisites
have been met.
