import unittest

from search.pilot_a.archive_coverage import (
    ArchiveCoverageError,
    ArchiveCoverageSpec,
    archive_coverage_from_canonical,
    check_archive_coverage,
    validate_archive_coverage,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.paired import MethodFacade, PairedArchive
from search.pilot_a.tests import make_manifest


class ArchiveCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = manifest_from_canonical(make_manifest())
        cls.coverage = ArchiveCoverageSpec.for_manifest(
            cls.manifest,
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1", "seed-2"),
        )

    def _archive(self):
        facade = MethodFacade(self.manifest, "aleph")
        archive = PairedArchive.for_manifest(self.manifest)
        archive = archive.append(
            facade.record("dev-1", "seed-1", "completed", request_payload={"x": 1}, receipt_payload={"ok": True})
        )
        archive = archive.append(
            facade.record("dev-1", "seed-2", "blocked", request_payload={"x": 2}, failure_code="no_model")
        )
        return archive

    def test_complete_coverage_accepts_failure_inclusive_rows(self):
        result = validate_archive_coverage(self._archive(), self.manifest, self.coverage)
        self.assertTrue(result.complete)
        self.assertEqual(result.expected_records, 2)
        self.assertEqual(result.observed_records, 2)
        self.assertEqual(result.by_status["completed"], 1)
        self.assertEqual(result.by_status["blocked"], 1)
        self.assertEqual(result.to_canonical()["complete"], True)

    def test_partial_archive_is_reported_and_rejected(self):
        facade = MethodFacade(self.manifest, "aleph")
        archive = PairedArchive.for_manifest(self.manifest).append(
            facade.record("dev-1", "seed-1", "completed", request_payload={"x": 1}, receipt_payload={"ok": True})
        )
        result = check_archive_coverage(archive, self.manifest, self.coverage)
        self.assertFalse(result.complete)
        self.assertEqual(result.missing_keys, (("aleph", "dev-1", "seed-2"),))
        with self.assertRaisesRegex(ArchiveCoverageError, "missing expected"):
            validate_archive_coverage(archive, self.manifest, self.coverage)

    def test_wrong_split_is_extra_and_rejected(self):
        facade = MethodFacade(self.manifest, "aleph")
        archive = PairedArchive.for_manifest(self.manifest)
        for seed in ("seed-1", "seed-2"):
            archive = archive.append(
                facade.record("confirm-1", seed, "blocked", request_payload={"x": seed}, failure_code="wrong_split")
            )
        result = check_archive_coverage(archive, self.manifest, self.coverage)
        self.assertEqual(result.extra_keys, (("aleph", "confirm-1", "seed-1"), ("aleph", "confirm-1", "seed-2")))
        with self.assertRaisesRegex(ArchiveCoverageError, "outside the declared denominator"):
            validate_archive_coverage(archive, self.manifest, self.coverage)

    def test_unknown_method_and_duplicate_declarations_fail_closed(self):
        with self.assertRaisesRegex(ArchiveCoverageError, "not declared"):
            ArchiveCoverageSpec.for_manifest(self.manifest, split="development", method_ids=("other",), seeds=("seed-1",))
        with self.assertRaisesRegex(ArchiveCoverageError, "must not contain duplicates"):
            ArchiveCoverageSpec.for_manifest(self.manifest, split="development", method_ids=("aleph", "aleph"), seeds=("seed-1",))

    def test_coverage_digest_is_stable_and_target_bound(self):
        first = self.coverage.to_canonical()
        second = ArchiveCoverageSpec.for_manifest(
            self.manifest,
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1", "seed-2"),
        ).to_canonical()
        self.assertEqual(first, second)
        self.assertEqual(first["targetIds"], ["dev-1"])

    def test_canonical_parser_binds_digest_and_rejects_tampering(self):
        value = self.coverage.to_canonical()
        parsed = archive_coverage_from_canonical(value)
        self.assertEqual(parsed, self.coverage)

        tampered = dict(value)
        tampered["seeds"] = ["seed-1", "seed-3"]
        with self.assertRaisesRegex(ArchiveCoverageError, "does not bind"):
            archive_coverage_from_canonical(tampered)


if __name__ == "__main__":
    unittest.main()
