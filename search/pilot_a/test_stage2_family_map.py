import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.stage2_family_map import (
    Stage2FamilyMapError,
    build_stage2_family_map,
    validate_stage2_family_map,
)
from search.pilot_a.test_stage2_bundle import Stage2BundleTests


class Stage2FamilyMapTests(unittest.TestCase):
    def test_family_map_binds_bundle_split_tetrad_and_all_members(self):
        bundle = Stage2BundleTests._bundle()
        family_map = build_stage2_family_map(bundle, split="development")
        self.assertEqual(family_map.stage2_bundle_digest, bundle.digest)
        self.assertEqual(family_map.target_ids, tuple(sorted(member.target_id for member in bundle.targets if member.split == "development")))
        self.assertEqual(len(family_map.members), 4)
        self.assertEqual(len({member.tetrad_id for member in family_map.members}), 1)
        self.assertEqual(len(family_map.family_ids), 1)
        self.assertFalse(family_map.has_independent_family_ids)
        canonical = family_map.to_canonical()
        self.assertEqual(canonical["familyMapDigest"], family_map.digest)
        self.assertEqual(validate_stage2_family_map(canonical, bundle, split="development"), family_map)

    def test_family_map_rejects_split_or_stale_membership(self):
        bundle = Stage2BundleTests._bundle()
        value = build_stage2_family_map(bundle, split="development").to_canonical()
        value["members"][0]["familyId"] = "semantic-transformation"
        value["familyMapDigest"] = digest({key: item for key, item in value.items() if key != "familyMapDigest"})
        with self.assertRaisesRegex(Stage2FamilyMapError, "does not exactly bind"):
            validate_stage2_family_map(value, bundle, split="development")

        value = build_stage2_family_map(bundle, split="development").to_canonical()
        wrong_split = build_stage2_family_map(bundle, split="confirmation").to_canonical()
        with self.assertRaisesRegex(Stage2FamilyMapError, "schema or split disagrees"):
            validate_stage2_family_map(wrong_split, bundle, split="development")

    def test_family_map_digest_tampering_is_rejected(self):
        bundle = Stage2BundleTests._bundle()
        value = copy.deepcopy(build_stage2_family_map(bundle, split="development").to_canonical())
        value["members"].pop()
        with self.assertRaisesRegex(Stage2FamilyMapError, "familyMapDigest does not bind"):
            validate_stage2_family_map(value, bundle, split="development")


if __name__ == "__main__":
    unittest.main()
