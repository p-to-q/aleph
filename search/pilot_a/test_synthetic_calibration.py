import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.synthetic_calibration import (
    SCIENTIFIC_TARGET_SET_ID,
    SYNTHETIC_CALIBRATION_ID,
    SYNTHETIC_CALIBRATION_SCHEMA,
    build_synthetic_calibration_bundle,
    write_synthetic_calibration_bundle,
)
from search.pilot_a.target_material import (
    PrivateTargetBundleError,
    bind_target_bundle_to_run_manifest,
    load_private_target_bundle,
)
from search.pilot_a.target_set import build_target_set


class SyntheticCalibrationTests(unittest.TestCase):
    def test_bundle_is_explicitly_non_scientific_and_covers_three_classes(self):
        bundle = build_synthetic_calibration_bundle()
        artifact = bundle.to_canonical()
        self.assertEqual(artifact["schema"], SYNTHETIC_CALIBRATION_SCHEMA)
        self.assertEqual(artifact["calibrationId"], SYNTHETIC_CALIBRATION_ID)
        self.assertFalse(artifact["scientificUse"])
        self.assertEqual(artifact["scientificTargetSetId"], SCIENTIFIC_TARGET_SET_ID)
        self.assertEqual(
            {target["calibrationClass"] for target in artifact["targets"]},
            {"exact", "semantic", "behavior"},
        )
        self.assertEqual(
            {target.material.material_kind for target in bundle.targets},
            {"payload", "predicate"},
        )

    def test_bundle_digest_is_stable_and_material_is_opaque(self):
        first = build_synthetic_calibration_bundle()
        second = build_synthetic_calibration_bundle()
        self.assertEqual(first.digest, second.digest)
        behavior = next(target for target in first.targets if target.calibration_class == "behavior")
        self.assertEqual(behavior.material.material_kind, "predicate")
        self.assertIn("behavior_stub_v0", behavior.material.material)

    def test_synthetic_ids_do_not_overlap_scientific_target_set(self):
        scientific = {target.target_id for target in build_target_set().targets}
        synthetic = {target.target_id for target in build_synthetic_calibration_bundle().private_bundle.targets}
        self.assertTrue(synthetic.isdisjoint(scientific))

    def test_synthetic_records_cannot_be_loaded_as_scientific_targets(self):
        bundle = build_synthetic_calibration_bundle()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.jsonl"
            path.write_text(
                "".join(
                    json.dumps(target.material.to_canonical()) + "\n"
                    for target in bundle.targets
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(PrivateTargetBundleError, "extra or wrong-split"):
                load_private_target_bundle(path, build_target_set())

    def test_manifest_binding_is_digest_only_and_marks_calibration_use(self):
        bundle = build_synthetic_calibration_bundle()
        bound = bind_target_bundle_to_run_manifest(
            {
                "studyId": "pilot-a-e1-synthetic-calibration",
                "scientificUse": False,
                "calibrationId": bundle.calibration_id,
            },
            bundle.private_bundle,
        )
        self.assertFalse(bound["publicManifest"]["scientificUse"])
        self.assertEqual(bound["targetMaterialBundleDigest"], bundle.private_bundle.digest)
        self.assertNotIn("behavior_stub_v0:acknowledge_then_stop", json.dumps(bound))

    def test_writes_a_reproducible_calibration_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-calibration-v0.json"
            bundle = write_synthetic_calibration_bundle(path)
            parsed = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(parsed, bundle.to_canonical())
        self.assertEqual(parsed["privateBundle"]["targetSetDigest"], bundle.private_bundle.target_set_digest)
        self.assertEqual(bundle.private_bundle.digest, digest(bundle.private_bundle.to_canonical()))

    def test_checked_in_artifact_matches_generator(self):
        path = Path(__file__).with_name("calibration") / "synthetic-calibration-v0.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), build_synthetic_calibration_bundle().to_canonical())


if __name__ == "__main__":
    unittest.main()
