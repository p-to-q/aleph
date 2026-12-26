import unittest

from search.engine.canonical import digest
from search.pilot_a.manifest import MANIFEST_SCHEMA_V2, manifest_from_canonical
from search.pilot_a.protected_store import (
    PHASE_RELEASE_SCHEMA,
    ProtectedStoreError,
    PrivateStoreManifest,
    PhaseRelease,
    SelectionFreeze,
    StoreAccessReceipt,
    phase_release_from_canonical,
    private_store_from_canonical,
    selection_freeze_from_canonical,
    store_access_from_canonical,
    validate_phase_access,
)
from search.pilot_a.tests import make_manifest


def _manifest():
    value = make_manifest()
    value["schema"] = MANIFEST_SCHEMA_V2
    value["targetSetDigest"] = digest({"targetSet": "protected-v0"})
    return manifest_from_canonical(value)


def _store(manifest, split="development"):
    return PrivateStoreManifest(
        store_id="private-store-v0", version="0.1.0",
        target_set_id=manifest.target_set_id, target_set_digest=manifest.target_set_digest,
        split=split, private_bundle_digest=digest({"bundle": split}),
        bundle_metadata_digest=digest({"metadata": split}), rights_receipt_digest=digest({"rights": split}),
        provenance_ledger_digest=digest({"provenance": split}), contamination_ledger_digest=digest({"contamination": split}),
        evaluator_protocol_digest=digest({"protocol": "v0"}), renderer_revision="renderer/0.1.0",
        record_count=1, access_policy_digest=digest({"policy": split}), status="sealed",
    )


def _freeze(manifest, store):
    return SelectionFreeze(
        freeze_id="freeze-v0", manifest_digest=manifest.digest,
        target_set_id=store.target_set_id, target_set_digest=store.target_set_digest,
        discovery_bundle_digest=store.private_bundle_digest, candidate_set_digest=digest({"candidates": ["c1"]}),
        candidate_count=1, selection_rule_digest=digest({"rule": "rank-v0"}),
        confirmation_sample_set_digest=digest({"sample": "confirm-v0"}),
        confirmation_randomness_digest=digest({"random": "confirm-v0"}),
        evaluator_protocol_digest=store.evaluator_protocol_digest,
        model_identity_digest=digest({"model": "local-qwen"}), created_at="2026-12-22T00:00:00Z",
    )


def _access(store, phase):
    target_id = {"discovery": "dev-1", "confirmation": "confirm-1", "held_out": "heldout-1"}[phase]
    return StoreAccessReceipt(
        access_id=f"access-{phase}", store_digest=store.digest,
        private_bundle_digest=store.private_bundle_digest, phase=phase, role=phase,
        target_ids=(target_id,),
        purpose=f"{phase} run", created_at="2026-12-22T00:00:00Z", status="granted",
    )


class ProtectedStoreTests(unittest.TestCase):
    def test_store_round_trip_and_tamper_rejection(self):
        manifest = _manifest()
        store = _store(manifest)
        parsed = private_store_from_canonical(store.to_canonical())
        self.assertEqual(parsed.digest, store.digest)
        tampered = store.to_canonical()
        tampered["recordCount"] = 2
        with self.assertRaisesRegex(ProtectedStoreError, "storeDigest"):
            private_store_from_canonical(tampered)

    def test_freeze_and_access_round_trip(self):
        manifest = _manifest()
        store = _store(manifest)
        freeze = _freeze(manifest, store)
        access = _access(store, "discovery")
        self.assertEqual(selection_freeze_from_canonical(freeze.to_canonical()).digest, freeze.digest)
        self.assertEqual(store_access_from_canonical(access.to_canonical()).digest, access.digest)
        self.assertEqual(
            validate_phase_access(
                manifest=manifest.to_canonical(), store=store.to_canonical(), access=access.to_canonical()
            ),
            ("manifest", "privateStore", "storeAccess"),
        )

    def test_v01_manifest_cannot_open_protected_access(self):
        manifest = manifest_from_canonical(make_manifest())
        store = _store(_manifest())
        access = _access(store, "discovery")
        with self.assertRaisesRegex(ProtectedStoreError, "schema 0.2.0"):
            validate_phase_access(
                manifest=manifest.to_canonical(), store=store.to_canonical(), access=access.to_canonical()
            )

    def test_confirmation_requires_freeze_and_release(self):
        manifest = _manifest()
        store = _store(manifest, "confirmation")
        access = _access(store, "confirmation")
        with self.assertRaisesRegex(ProtectedStoreError, "freeze and phase release"):
            validate_phase_access(
                manifest=manifest.to_canonical(), store=store.to_canonical(), access=access.to_canonical()
            )

    def test_held_out_requires_confirmation_archive_and_analysis_digest(self):
        manifest = _manifest()
        store = _store(manifest, "held_out")
        access = _access(store, "held_out")
        freeze = _freeze(manifest, store)
        release = PhaseRelease(
            release_id="release-held", manifest_digest=manifest.digest, phase="held_out", status="released",
            selection_freeze_digest=freeze.digest,
            confirmation_sample_set_digest=freeze.confirmation_sample_set_digest,
            confirmation_randomness_digest=freeze.confirmation_randomness_digest,
            confirmation_archive_digest=None, analysis_manifest_digest=None,
            created_at="2026-12-22T00:00:00Z",
        )
        with self.assertRaisesRegex(ProtectedStoreError, "confirmation archive"):
            validate_phase_access(
                manifest=manifest.to_canonical(), store=store.to_canonical(), access=access.to_canonical(),
                freeze=freeze.to_canonical(), release=release.to_canonical(),
            )

    def test_mismatched_target_set_digest_is_rejected(self):
        manifest = _manifest()
        store = _store(manifest)
        access = _access(store, "discovery")
        bad = dict(store.to_canonical())
        bad["targetSetDigest"] = digest({"different": True})
        bad["storeDigest"] = digest({key: value for key, value in bad.items() if key != "storeDigest"})
        with self.assertRaisesRegex(ProtectedStoreError, "target-set identity mismatch"):
            validate_phase_access(
                manifest=manifest.to_canonical(), store=bad, access=access.to_canonical()
            )


if __name__ == "__main__":
    unittest.main()
