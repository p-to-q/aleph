import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.stage1_bundle import (
    STAGE1_COPY_POLICY,
    STAGE1_RENDERER_REVISION,
    build_stage1_bundle_metadata,
    build_stage1_records,
    build_stage1_target_set,
    write_stage1_bundle,
)
from search.pilot_a.stage1_evaluator import PREDICATES
from search.pilot_a.stage1_renderer import Stage1PromptRenderer
from search.pilot_a.target_material import load_private_target_bundle
from search.pilot_a.target_runner import run_target_material


class Stage1BundleTests(unittest.TestCase):
    def test_layout_is_balanced_and_screened(self):
        target_set = build_stage1_target_set()
        self.assertEqual(len(target_set.targets), 40)
        self.assertEqual(target_set.split_counts, {"development": 16, "confirmation": 8, "held_out": 16})
        self.assertTrue(all(item.contamination.status == "screened_clean" for item in target_set.targets))
        self.assertTrue(all(item.contamination.evidence_digest for item in target_set.targets))

    def test_records_bind_to_target_set_and_predicates(self):
        target_set = build_stage1_target_set()
        records = build_stage1_records(target_set)
        self.assertEqual(len(records), 40)
        self.assertEqual(len({record["targetId"] for record in records}), 40)
        for record in records:
            payload = record["payload"]
            self.assertEqual(record["targetDigest"], next(item.target_digest for item in target_set.targets if item.target_id == record["targetId"]))
            self.assertEqual(record["materialDigest"], digest({"materialKind": "payload", "payload": payload}))
            self.assertIn(payload["evaluatorPredicate"], PREDICATES)

    def test_held_out_rows_use_a_distinct_generator_and_transform_namespace(self):
        target_set = build_stage1_target_set()
        records = build_stage1_records(target_set)
        dev = [record["payload"] for record, target in zip(records, target_set.targets) if target.split == "development"]
        held_out = [record["payload"] for record, target in zip(records, target_set.targets) if target.split == "held_out"]
        self.assertTrue(all(item["generatorVersion"].endswith("-held_out") for item in held_out))
        self.assertTrue(all(item["transformationId"].startswith("heldout-") for item in held_out))
        self.assertTrue(set(item["transformationId"] for item in dev).isdisjoint(item["transformationId"] for item in held_out))

    def test_bundle_metadata_is_self_bound_and_rights_explicit(self):
        target_set = build_stage1_target_set()
        records = build_stage1_records(target_set)
        metadata = build_stage1_bundle_metadata(target_set, records)
        body = dict(metadata)
        declared = body.pop("bundleDigest")
        self.assertEqual(declared, digest(body))
        self.assertTrue(metadata["scientificUse"])
        self.assertEqual(metadata["copyPolicy"], STAGE1_COPY_POLICY)
        self.assertEqual(metadata["rendererRevision"], STAGE1_RENDERER_REVISION)
        self.assertEqual(metadata["recordCount"], 40)
        self.assertEqual(metadata["rightsReceiptDigest"], digest(metadata["rightsReceipt"]))
        self.assertEqual(metadata["contaminationLedgerDigest"], digest(metadata["contaminationLedger"]))
        self.assertEqual(metadata["recordsDigest"], digest(records))
        review = dict(metadata["evaluatorReview"])
        review_digest = review.pop("reviewDigest")
        self.assertEqual(review_digest, digest(review))

    def test_bundle_writes_and_private_loader_binds_all_records(self):
        target_set = build_stage1_target_set()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bundle"
            write_stage1_bundle(root)
            bundle = load_private_target_bundle(root / "records-development.jsonl", target_set, split="development")
            self.assertEqual(len(bundle.targets), 16)
            self.assertEqual(bundle.target_set_digest, target_set.digest)

    def test_renderer_hides_answer_key(self):
        target_set = build_stage1_target_set()
        record = build_stage1_records(target_set)[0]
        prompt = Stage1PromptRenderer().render({"payload": record["payload"]})
        self.assertIn("instruction", prompt)
        self.assertNotIn("answerKey", prompt)
        self.assertNotIn(str(record["payload"]["answerKey"]), prompt)

    def test_predicates_execute_for_all_task_classes(self):
        target_set = build_stage1_target_set()
        records = build_stage1_records(target_set)
        seen = set()
        for record in records:
            payload = record["payload"]
            predicate = PREDICATES[payload["evaluatorPredicate"]]
            key = payload["answerKey"]
            if isinstance(key, str):
                output = key
            elif payload["evaluatorPredicate"] == "stage1_json_object_exact_v1":
                output = json.dumps(key, sort_keys=True)
            elif payload["evaluatorPredicate"] == "stage1_behavior_constraints_v1":
                output = f"This report includes {key['requiredToken']}."
            else:
                output = f"{key['prefix']} The information is {key['requiredPhrase']}."
            result = predicate(payload, output)
            self.assertEqual(result["status"], "pass")
            seen.add(payload["evaluatorPredicate"])
        self.assertEqual(seen, set(PREDICATES))

    def test_runner_seam_binds_one_scientific_use_request_without_writing_rows(self):
        target_set = build_stage1_target_set()
        records = build_stage1_records(target_set)
        record = records[0]
        from search.pilot_a.target_material import PrivateTargetBundle, PrivateTargetMaterial

        target = target_set.targets[0]
        material = PrivateTargetMaterial(
            target_id=record["targetId"],
            target_digest=record["targetDigest"],
            material_kind="payload",
            material=record["payload"],
            material_digest=record["materialDigest"],
        )
        bundle = PrivateTargetBundle(target_set.target_set_id, target_set.digest, "development", (material,))
        class FakeAdapter:
            def run(self, request):
                return {
                    "sourceReceipt": {"adapter": "fake", "targetId": request.target_id},
                    "output": {"text": "fake"},
                    "evaluatorReceipt": {"predicate": request.evaluator_predicate, "status": "pass"},
                }
        result = run_target_material(
            bundle=bundle,
            expected_bundle_digest=bundle.digest,
            target_id=target.target_id,
            expected_target_digest=target.target_digest,
            evaluator_predicate=record["payload"]["evaluatorPredicate"],
            evaluator_protocol_digest=digest({"protocol": "stage1-deterministic-predicates-v1"}),
            method_id="stage1-fake",
            renderer=Stage1PromptRenderer(),
            adapter=FakeAdapter(),
            scientific_use=True,
        )
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.scientific_use)
        self.assertFalse(result.to_canonical()["countsTowardScientificDenominator"])


if __name__ == "__main__":
    unittest.main()
