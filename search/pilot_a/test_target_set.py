import copy
import json
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.target_set import (
    DEFAULT_FAMILY_COUNTS,
    DEFAULT_SPLIT_COUNTS,
    TARGET_FAMILIES,
    TargetSetError,
    build_target_set,
    canonical_target_set,
    target_set_from_canonical,
)


class TargetSetTests(unittest.TestCase):
    def test_default_layout_is_fixed_and_balanced(self):
        target_set = build_target_set()
        self.assertEqual(target_set.split_counts, DEFAULT_SPLIT_COUNTS)
        self.assertEqual(target_set.family_counts, DEFAULT_FAMILY_COUNTS)
        self.assertEqual(len(target_set.targets), 40)
        for split, counts in target_set.family_split_counts.items():
            self.assertEqual(set(counts), set(TARGET_FAMILIES))
            self.assertEqual(set(counts.values()), {4 if split != "confirmation" else 2})

    def test_constructor_marks_contamination_unassessed_without_receipt(self):
        target_set = build_target_set()
        self.assertTrue(all(target.contamination.status == "unassessed" for target in target_set.targets))
        self.assertTrue(all(target.contamination.evidence_digest is None for target in target_set.targets))

    def test_identity_and_digests_are_stable(self):
        first = build_target_set()
        second = build_target_set()
        self.assertEqual(first.digest, second.digest)
        self.assertEqual(
            [target.target_id for target in first.targets],
            [target.target_id for target in second.targets],
        )
        self.assertEqual(
            [target.target_digest for target in first.targets],
            [target.target_digest for target in second.targets],
        )

    def test_public_artifact_contains_no_target_text(self):
        artifact = build_target_set().to_canonical()
        self.assertNotIn("targetText", str(artifact))
        self.assertNotIn("content", str(artifact))
        for target in artifact["targets"]:
            self.assertEqual(
                set(target),
                {
                    "schema", "targetId", "targetDigest", "split", "sourceKind", "stratum",
                    "sourceGroupId", "memberRole", "contamination",
                },
            )
            self.assertIn("evidenceDigest", target["contamination"])

    def test_round_trip_and_digest_binding(self):
        artifact = build_target_set().to_canonical()
        parsed = target_set_from_canonical(artifact)
        self.assertEqual(parsed.digest, artifact["targetSetDigest"])
        self.assertEqual(canonical_target_set(artifact), artifact)

    def test_checked_in_artifact_matches_generator(self):
        path = Path(__file__).with_name("target_sets") / "pilot-a-targets-v0.json"
        artifact = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(artifact, build_target_set().to_canonical())

    def test_legacy_screened_clean_artifact_remains_parseable(self):
        artifact = build_target_set().to_canonical()
        for target in artifact["targets"]:
            target["contamination"]["status"] = "screened_clean"
            target["contamination"]["evidenceDigest"] = digest(
                {"legacy": target["targetId"]}
            )
        artifact.pop("targetSetDigest")
        artifact["targetSetDigest"] = digest(artifact)
        parsed = target_set_from_canonical(artifact)
        self.assertTrue(all(target.contamination.status == "screened_clean" for target in parsed.targets))

    def test_rejects_tampered_counts_or_digest(self):
        artifact = build_target_set().to_canonical()
        bad_counts = copy.deepcopy(artifact)
        bad_counts["splitCounts"]["development"] += 1
        with self.assertRaisesRegex(TargetSetError, "splitCounts"):
            target_set_from_canonical(bad_counts)
        bad_digest = copy.deepcopy(artifact)
        bad_digest["targetSetDigest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(TargetSetError, "targetSetDigest"):
            target_set_from_canonical(bad_digest)

    def test_rejects_family_source_mismatch(self):
        artifact = build_target_set().to_canonical()
        artifact["targets"][0]["sourceKind"] = "control"
        with self.assertRaisesRegex(TargetSetError, "family/source mismatch"):
            target_set_from_canonical(artifact)

    def test_rejects_source_group_spanning_splits(self):
        artifact = build_target_set().to_canonical()
        artifact["targets"][16]["sourceGroupId"] = artifact["targets"][0]["sourceGroupId"]
        artifact["targetSetDigest"] = digest({
            key: value for key, value in artifact.items() if key != "targetSetDigest"
        })
        with self.assertRaisesRegex(TargetSetError, "sourceGroupId.*spans splits"):
            target_set_from_canonical(artifact)


if __name__ == "__main__":
    unittest.main()
