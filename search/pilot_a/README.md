# Pilot A declaration contract

`search.pilot_a.manifest` freezes the cross-method study identity before a
run. It intentionally separates three things that are easy to blur.

- `TargetSpec` records split, source stratum, and a contamination-screen receipt
  without embedding target text in the public declaration.
- `MethodSpec` records access tier, baseline role, code/config identity, and a
  multidimensional `BudgetVector`. Budget fields remain separate and are never
  collapsed into one scalar.
- `PilotManifest.digest` binds the declaration with the repository's canonical
  NFC/JCS-compatible SHA-256 form.

The parser is fail-closed. Unknown fields, missing fields, duplicate IDs,
invalid digests, invalid split/role values, and a missing development,
confirmation, or held-out split are rejected before any search begins.

This is a declaration contract only. It does not certify a result, compare
methods, or imply that the target text is uncontaminated. Those claims require
the archive, confirmation, human-panel, and analysis contracts.
