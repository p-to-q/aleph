import unittest
from dataclasses import replace

from search.engine.canonical import digest
from search.pilot_a.archive_coverage import ArchiveCoverageSpec
from search.pilot_a.archive_writer import ArchiveWriterError, ScientificArchiveWriter
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.paired import MethodFacade
from search.pilot_a.tests import make_manifest


class ScientificArchiveWriterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = manifest_from_canonical(make_manifest())
        cls.coverage = ArchiveCoverageSpec.for_manifest(
            cls.manifest,
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1", "seed-2"),
        )
        cls.facade = MethodFacade(cls.manifest, "aleph")

    def record(self, seed):
        return self.facade.record(
            "dev-1",
            seed,
            "completed",
            request_payload={"seed": seed},
            receipt_payload={"ok": True, "seed": seed},
        )

    def test_append_and_finalize_returns_complete_immutable_archive(self):
        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        writer.append(self.record("seed-1"))
        writer.append(self.record("seed-2"))
        archive, result = writer.finalize()
        self.assertTrue(result.complete)
        self.assertEqual(result.expected_records, 2)
        self.assertEqual(len(archive.records), 2)
        self.assertEqual(writer.archive, archive)
        with self.assertRaisesRegex(ArchiveWriterError, "already finalized"):
            writer.finalize()
        with self.assertRaisesRegex(ArchiveWriterError, "after finalize"):
            writer.append(self.record("seed-1"))

    def test_finalize_rejects_partial_archive(self):
        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        writer.append(self.record("seed-1"))
        with self.assertRaisesRegex(ArchiveWriterError, "missing expected"):
            writer.finalize()
        # A failed finalize is recoverable.  The writer remains appendable so a
        # caller can complete the pre-registered denominator and retry.
        writer.append(self.record("seed-2"))
        archive, result = writer.finalize()
        self.assertTrue(result.complete)
        self.assertEqual(len(archive.records), 2)

    def test_empty_archive_finalize_is_rejected(self):
        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        with self.assertRaisesRegex(ArchiveWriterError, "missing expected"):
            writer.finalize()

    def test_constructor_rejects_out_of_scope_coverage(self):
        bad_targets = ArchiveCoverageSpec(
            split="development",
            method_ids=("aleph",),
            seeds=("seed-1",),
            target_ids=("other-target",),
        )
        with self.assertRaisesRegex(ArchiveWriterError, "targetIds do not match"):
            ScientificArchiveWriter(self.manifest, bad_targets)

    def test_append_rejects_unknown_method_target_seed_and_manifest(self):
        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        base = self.record("seed-1")
        with self.assertRaisesRegex(ArchiveWriterError, "outside coverage"):
            writer.append(replace(base, method_id="other"))
        with self.assertRaisesRegex(ArchiveWriterError, "outside coverage"):
            writer.append(replace(base, target_id="other-target"))
        with self.assertRaisesRegex(ArchiveWriterError, "outside coverage"):
            writer.append(replace(base, seed="seed-3"))
        with self.assertRaisesRegex(ArchiveWriterError, "disagrees with writer manifest"):
            writer.append(replace(base, manifest_digest=digest({"other": True})))

    def test_append_rejects_duplicate_key(self):
        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        record = self.record("seed-1")
        writer.append(record)
        with self.assertRaisesRegex(ArchiveWriterError, "duplicate"):
            writer.append(record)


if __name__ == "__main__":
    unittest.main()
