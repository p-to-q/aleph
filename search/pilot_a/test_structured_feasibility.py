import copy
import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.structured_feasibility import (
    STRUCTURED_FEASIBILITY_ID,
    STRUCTURED_FEASIBILITY_SCHEMA,
    StructuredFeasibilityError,
    build_structured_feasibility_bundle,
    load_structured_feasibility_bundle,
    structured_feasibility_from_canonical,
    write_structured_feasibility_bundle,
)
from search.pilot_a.target_set import build_target_set


class StructuredFeasibilityTests(unittest.TestCase):
    def test_bundle_is_explicitly_feasibility_only(self):
        bundle = build_structured_feasibility_bundle()
        artifact = bundle.to_canonical()
        self.assertEqual(artifact["schema"], STRUCTURED_FEASIBILITY_SCHEMA)
        self.assertEqual(artifact["bundleId"], STRUCTURED_FEASIBILITY_ID)
        self.assertFalse(artifact["scientificUse"])
        self.assertEqual(artifact["denominatorPolicy"], "excluded_from_scientific_denominator")
        self.assertEqual(artifact["track"], "single_model_development_feasibility")
        self.assertEqual(len(artifact["records"]), 8)

    def test_ids_are_disjoint_and_groups_are_complete(self):
        scientific = {target.target_id for target in build_target_set().targets}
        bundle = build_structured_feasibility_bundle()
        ids = {record.target_id for record in bundle.records}
        self.assertTrue(ids.isdisjoint(scientific))
        self.assertEqual(len(ids), 8)
        for group in {record.source_group for record in bundle.records}:
            self.assertEqual(
                {record.member_role for record in bundle.records if record.source_group == group},
                {"canonical", "paraphrase", "novel", "decoy"},
            )

    def test_all_predicate_kinds_execute_without_arbitrary_code(self):
        bundle = build_structured_feasibility_bundle()
        exact = next(record for record in bundle.records if record.predicate.kind == "exact")
        semantic = next(record for record in bundle.records if record.predicate.kind == "semantic")
        behavior = next(record for record in bundle.records if record.predicate.kind == "behavior")
        self.assertTrue(exact.evaluate(exact.predicate.parameters["expected"]))
        self.assertFalse(exact.evaluate({"wrong": True}))
        self.assertFalse(exact.evaluate(object()))
        required = semantic.predicate.parameters["required"]
        self.assertTrue(semantic.evaluate(dict(required)))
        self.assertFalse(semantic.evaluate({"valid": False, "extra": 1}))
        self.assertTrue(behavior.evaluate({"values": [1, 2, 2, 5]}))
        self.assertFalse(behavior.evaluate({"values": [1, 3, 2]}))

    def test_digest_round_trip_and_checked_in_artifact(self):
        bundle = build_structured_feasibility_bundle()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "structured-feasibility-v0.json"
            written = write_structured_feasibility_bundle(path)
            parsed = load_structured_feasibility_bundle(path)
        self.assertEqual(written.digest, bundle.digest)
        self.assertEqual(parsed.digest, bundle.digest)
        self.assertEqual(written.to_canonical(), bundle.to_canonical())

    def test_loader_rejects_tampered_digest_and_unknown_predicate(self):
        artifact = build_structured_feasibility_bundle().to_canonical()
        bad_digest = copy.deepcopy(artifact)
        bad_digest["bundleDigest"] = digest({"wrong": True})
        with self.assertRaisesRegex(StructuredFeasibilityError, "bundleDigest"):
            structured_feasibility_from_canonical(bad_digest)

        bad_predicate = copy.deepcopy(artifact)
        bad_predicate["records"][0]["predicate"]["op"] = "execute_python"
        bad_predicate["bundleDigest"] = digest({k: v for k, v in bad_predicate.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(StructuredFeasibilityError, "canonical_equal"):
            structured_feasibility_from_canonical(bad_predicate)

    def test_loader_rejects_scientific_use_or_contamination_claim(self):
        artifact = build_structured_feasibility_bundle().to_canonical()
        artifact["scientificUse"] = True
        with self.assertRaisesRegex(StructuredFeasibilityError, "scientificUse"):
            structured_feasibility_from_canonical(artifact)

        artifact = build_structured_feasibility_bundle().to_canonical()
        artifact["records"][0]["contamination"]["status"] = "unassessed"
        artifact["records"][0]["contamination"]["evidenceDigest"] = digest({"fake": True})
        artifact["bundleDigest"] = digest({k: v for k, v in artifact.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(StructuredFeasibilityError, "unassessed records"):
            structured_feasibility_from_canonical(artifact)

        artifact = build_structured_feasibility_bundle().to_canonical()
        artifact["records"][0]["contamination"]["status"] = "screened_clean"
        artifact["bundleDigest"] = digest({k: v for k, v in artifact.items() if k != "bundleDigest"})
        with self.assertRaisesRegex(StructuredFeasibilityError, "screened_clean records"):
            structured_feasibility_from_canonical(artifact)

    def test_checked_in_artifact_matches_generator(self):
        path = Path(__file__).with_name("feasibility") / "structured-feasibility-v0.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), build_structured_feasibility_bundle().to_canonical())


if __name__ == "__main__":
    unittest.main()
