import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.stage2_bundle import (
    STAGE2_BUNDLE_SCHEMA,
    STAGE2_CONTAMINATION_SCHEMA,
    STAGE2_RIGHTS_SCHEMA,
    STAGE2_TARGET_SCHEMA,
    Stage2BundleError,
    Stage2BundleManifest,
    Stage2ContaminationReceipt,
    Stage2RightsReceipt,
    Stage2SplitFreeze,
    Stage2TargetRecord,
    assert_failure_inclusive_denominator,
    canonical_stage2_bundle,
    stage2_bundle_from_canonical,
    validate_failure_inclusive_denominator,
)


class Stage2BundleTests(unittest.TestCase):
    @staticmethod
    def _bundle():
        # Schema-only test data. The identifiers and digest-shaped declarations
        # below are fabricated to exercise parser invariants and do not attest
        # to real rights, independent contamination screening, or scientific use.
        target_set_id = "TEST-ONLY-stage2-private-fixture-v1"
        target_set_digest = digest({"targetSet": target_set_id, "version": "0.1.0"})
        protocol_digest = digest({"protocol": "stage2-evaluator-v1"})
        renderer = "stage2-renderer/0.1.0"
        records = []
        index = 0
        for split, family in (("development", "exact-structured"), ("confirmation", "semantic-transformation"), ("held_out", "behavioral-instruction")):
            tetrad_id = f"TEST-ONLY-tetrad-{split}"
            for source_kind in ("canonical", "paraphrase", "new-composition", "decoy"):
                index += 1
                material_digest = digest({"privateMaterial": index})
                rights = Stage2RightsReceipt(
                    source_uri=f"fixture://not-a-real-source/{index}", retrieved_at="2026-12-22T00:00:00Z",
                    source_revision=f"test-revision-{index}", license_id="TEST-ONLY", license_status="verified",
                    source_digest=digest({"source": index}), payload_digest=material_digest,
                    evidence_digest=digest({"rights": index}), copy_policy="private_material_never_published",
                    access_tier="private",
                )
                contamination = Stage2ContaminationReceipt(
                    screen_version="contamination-screen/0.1.0", method="independent-lexicon-and-retrieval",
                    corpus_scope="TEST-ONLY-corpus", screened_at="2026-12-22T00:01:00Z",
                    input_digest=material_digest, result="accepted", evidence_digest=digest({"screen": index}),
                )
                target = Stage2TargetRecord(
                    target_id=f"TEST-ONLY-target-{index}", target_digest="sha256:" + "0" * 64,
                    tetrad_id=tetrad_id, family=family, split=split, source_kind=source_kind,
                    material_digest=material_digest, evaluator_code_digest=digest({"evaluator": index}),
                    evaluator_protocol_digest=protocol_digest, rights=rights, contamination=contamination,
                    freeze_epoch="TEST-ONLY-freeze-2026-12-22",
                )
                target = Stage2TargetRecord(**{**target.__dict__, "target_digest": digest(target.identity(target_set_id))})
                records.append(target)
        split_counts = {"development": 4, "confirmation": 4, "held_out": 4}
        rights_ledger_digest = digest([record.rights.to_canonical() for record in records])
        contamination_ledger_digest = digest([record.contamination.to_canonical() for record in records])
        metadata_digest = digest({
            "schema": STAGE2_BUNDLE_SCHEMA, "bundleId": "TEST-ONLY-stage2-bundle-v1", "version": "0.1.0",
            "targetSetId": target_set_id, "targetSetDigest": target_set_digest, "scientificUse": True,
            "syntheticOnly": False, "evaluatorProtocolDigest": protocol_digest, "rendererRevision": renderer,
            "splitCounts": split_counts, "freezeEpoch": "TEST-ONLY-freeze-2026-12-22",
        })
        freeze = Stage2SplitFreeze(
            freeze_epoch="TEST-ONLY-freeze-2026-12-22", frozen_at="2026-12-22T00:02:00Z", target_set_digest=target_set_digest,
            target_ids_digest=digest(sorted(record.target_id for record in records)), split_counts=split_counts,
            rights_ledger_digest=rights_ledger_digest, contamination_ledger_digest=contamination_ledger_digest,
            evaluator_protocol_digest=protocol_digest, renderer_revision=renderer, bundle_metadata_digest=metadata_digest,
        )
        return Stage2BundleManifest(
            bundle_id="TEST-ONLY-stage2-bundle-v1", version="0.1.0", target_set_id=target_set_id,
            target_set_digest=target_set_digest, scientific_use=True, synthetic_only=False,
            evaluator_protocol_digest=protocol_digest, renderer_revision=renderer, targets=tuple(records), freeze=freeze,
            rights_ledger_digest=rights_ledger_digest, contamination_ledger_digest=contamination_ledger_digest,
        )

    def test_round_trip_binds_provenance_legal_and_screen_receipts(self):
        bundle = self._bundle()
        parsed = stage2_bundle_from_canonical(bundle.to_canonical())
        self.assertEqual(parsed.digest, bundle.digest)
        self.assertEqual(parsed.to_canonical(), canonical_stage2_bundle(bundle.to_canonical()))
        self.assertEqual(parsed.freeze.split_counts, {"development": 4, "confirmation": 4, "held_out": 4})
        self.assertEqual(parsed.targets[0].rights.license_status, "verified")
        self.assertEqual(parsed.targets[0].contamination.result, "accepted")

    def test_every_frozen_stage_split_must_be_non_empty(self):
        bundle = self._bundle()
        counts = dict(bundle.freeze.split_counts)
        counts["confirmation"] = 0
        with self.assertRaisesRegex(Stage2BundleError, "positive integers"):
            Stage2SplitFreeze(
                freeze_epoch=bundle.freeze.freeze_epoch,
                frozen_at=bundle.freeze.frozen_at,
                target_set_digest=bundle.freeze.target_set_digest,
                target_ids_digest=bundle.freeze.target_ids_digest,
                split_counts=counts,
                rights_ledger_digest=bundle.freeze.rights_ledger_digest,
                contamination_ledger_digest=bundle.freeze.contamination_ledger_digest,
                evaluator_protocol_digest=bundle.freeze.evaluator_protocol_digest,
                renderer_revision=bundle.freeze.renderer_revision,
                bundle_metadata_digest=bundle.freeze.bundle_metadata_digest,
            )

    def test_tampered_receipt_or_split_fails_closed(self):
        value = self._bundle().to_canonical()
        value["targets"][0]["rights"]["licenseId"] = "different-license"
        with self.assertRaisesRegex(Stage2BundleError, "bundleDigest"):
            stage2_bundle_from_canonical(value)
        value = self._bundle().to_canonical()
        value["targets"][0]["split"] = "held_out"
        value["bundleDigest"] = digest({k: v for k, v in value.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(Stage2BundleError, "splitCounts|targetDigest|tetrad"):
            stage2_bundle_from_canonical(value)

    def test_license_and_contamination_receipts_are_semantically_bound(self):
        value = self._bundle().to_canonical()
        rights = value["targets"][0]["rights"]
        rights["licenseStatus"] = "restricted"
        rights["receiptDigest"] = digest({k: v for k, v in rights.items() if k != "receiptDigest"})
        value["bundleDigest"] = digest({k: v for k, v in value.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(Stage2BundleError, "verified license"):
            stage2_bundle_from_canonical(value)

        value = self._bundle().to_canonical()
        contamination = value["targets"][0]["contamination"]
        contamination["result"] = "risk"
        contamination["receiptDigest"] = digest({k: v for k, v in contamination.items() if k != "receiptDigest"})
        value["bundleDigest"] = digest({k: v for k, v in value.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(Stage2BundleError, "accepted contamination"):
            stage2_bundle_from_canonical(value)

    def test_synthetic_only_and_unverified_provenance_are_not_promoted(self):
        bundle = self._bundle().to_canonical()
        bundle["targets"][0]["rights"]["syntheticOnly"] = True
        bundle["targets"][0]["rights"]["receiptDigest"] = digest({k: v for k, v in bundle["targets"][0]["rights"].items() if k != "receiptDigest"})
        bundle["bundleDigest"] = digest({k: v for k, v in bundle.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(Stage2BundleError, "synthetic-only"):
            stage2_bundle_from_canonical(bundle)

    def test_failure_inclusive_denominator_keeps_terminal_failures(self):
        rows = [
            {"methodId": "target-first", "targetId": "t-1", "seed": "s-1", "status": "completed"},
            {"methodId": "target-first", "targetId": "t-1", "seed": "s-2", "status": "unavailable"},
            {"methodId": "random", "targetId": "t-1", "seed": "s-1", "status": "unsupported"},
            {"methodId": "random", "targetId": "t-1", "seed": "s-2", "status": "failed"},
        ]
        result = assert_failure_inclusive_denominator(rows, target_ids=("t-1",), method_ids=("target-first", "random"), seeds=("s-1", "s-2"))
        self.assertTrue(result.complete)
        self.assertEqual(result.by_status["unavailable"], 1)
        self.assertEqual(result.by_status["unsupported"], 1)
        partial = rows[:-1]
        result = validate_failure_inclusive_denominator(partial, target_ids=("t-1",), method_ids=("target-first", "random"), seeds=("s-1", "s-2"))
        self.assertEqual(result.missing_keys, (("random", "t-1", "s-2"),))
        with self.assertRaisesRegex(Stage2BundleError, "missing rows"):
            assert_failure_inclusive_denominator(partial, target_ids=("t-1",), method_ids=("target-first", "random"), seeds=("s-1", "s-2"))


if __name__ == "__main__":
    unittest.main()
