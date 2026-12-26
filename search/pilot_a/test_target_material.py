import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.target_material import (
    BOUND_RUN_MANIFEST_SCHEMA,
    PRIVATE_TARGET_SCHEMA,
    PrivateTargetBundleError,
    bind_target_bundle_to_run_manifest,
    load_private_target_bundle,
)
from search.pilot_a.target_set import build_target_set


class PrivateTargetMaterialTests(unittest.TestCase):
    def setUp(self):
        self.target_set = build_target_set()
        self.development = [
            target for target in self.target_set.targets if target.split == "development"
        ]

    @staticmethod
    def _record(target, *, material=None):
        if material is None:
            material = {"answer": f"private-answer-{target.target_id}"}
        return {
            "schema": PRIVATE_TARGET_SCHEMA,
            "targetId": target.target_id,
            "targetDigest": target.target_digest,
            "materialKind": "payload",
            "payload": material,
            "materialDigest": digest({"materialKind": "payload", "payload": material}),
        }

    def _records(self):
        return [self._record(target) for target in self.development]

    @staticmethod
    def _write_jsonl(path, records):
        path.write_text(
            "".join(json.dumps(record, sort_keys=True) + "\n" for record in records),
            encoding="utf-8",
        )

    def test_missing_development_target_fails_closed(self):
        records = self._records()[:-1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            with self.assertRaisesRegex(PrivateTargetBundleError, "missing target material"):
                load_private_target_bundle(path, self.target_set)

    def test_duplicate_target_fails_closed(self):
        records = self._records()
        records.append(records[0].copy())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            with self.assertRaisesRegex(PrivateTargetBundleError, "duplicate targetId"):
                load_private_target_bundle(path, self.target_set)

    def test_target_digest_mismatch_fails_closed(self):
        records = self._records()
        records[0]["targetDigest"] = digest({"wrong": records[0]["targetId"]})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            with self.assertRaisesRegex(PrivateTargetBundleError, "targetDigest mismatch"):
                load_private_target_bundle(path, self.target_set)

    def test_extra_or_wrong_split_target_fails_closed(self):
        records = self._records()
        confirmation = next(
            target for target in self.target_set.targets if target.split == "confirmation"
        )
        records.append(self._record(confirmation))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            with self.assertRaisesRegex(PrivateTargetBundleError, "extra or wrong-split"):
                load_private_target_bundle(path, self.target_set)

    def test_material_kind_rejects_extra_material_field(self):
        records = self._records()
        records[0]["predicate"] = "opaque-predicate"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            with self.assertRaisesRegex(PrivateTargetBundleError, "must not include predicate"):
                load_private_target_bundle(path, self.target_set)

    def test_material_digest_mismatch_fails_closed(self):
        records = self._records()
        records[0]["materialDigest"] = "sha256:" + "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            with self.assertRaisesRegex(PrivateTargetBundleError, "materialDigest does not match"):
                load_private_target_bundle(path, self.target_set)

    def test_successful_private_jsonl_binding_is_digest_bound(self):
        records = self._records()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            bundle = load_private_target_bundle(path, self.target_set)

        self.assertEqual(bundle.target_set_id, self.target_set.target_set_id)
        self.assertEqual(bundle.target_set_digest, self.target_set.digest)
        self.assertEqual(bundle.split, "development")
        self.assertEqual(bundle.target_ids, tuple(sorted(target.target_id for target in self.development)))
        self.assertTrue(bundle.digest.startswith("sha256:"))

    def test_successful_directory_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for index, record in enumerate(self._records()):
                (path / f"target-{index:02d}.json").write_text(
                    json.dumps(record), encoding="utf-8"
                )
            bundle = load_private_target_bundle(path, self.target_set)

        self.assertEqual(len(bundle.targets), len(self.development))

    def test_run_manifest_binding_contains_no_private_material(self):
        records = self._records()
        records[0]["payload"] = {"answer": "private-secret-material"}
        records[0]["materialDigest"] = digest(
            {"materialKind": "payload", "payload": records[0]["payload"]}
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.jsonl"
            self._write_jsonl(path, records)
            bundle = load_private_target_bundle(path, self.target_set)

        bound = bind_target_bundle_to_run_manifest(
            {"studyId": "pilot-a-v0", "manifestDigest": digest({"manifest": "public"})},
            bundle,
        )
        self.assertEqual(bound["schema"], BOUND_RUN_MANIFEST_SCHEMA)
        self.assertEqual(bound["targetMaterialBundleDigest"], bundle.digest)
        self.assertEqual(bound["targetSetId"], self.target_set.target_set_id)
        self.assertEqual(bound["targetSetDigest"], self.target_set.digest)
        self.assertNotIn("private-secret-material", json.dumps(bound, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
