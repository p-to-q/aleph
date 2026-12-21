import unittest
from dataclasses import replace

from search.engine.canonical import digest
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.paired import (
    FAILURE_OUTCOME_STATES,
    MethodFacade,
    OUTCOME_STATES,
    PairedArchive,
    PairedArchiveError,
    paired_archive_from_canonical,
)
from search.pilot_a.tests import make_manifest


class PairedArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = manifest_from_canonical(make_manifest())

    def test_facade_binds_manifest_and_preserves_failure_rows(self):
        facade = MethodFacade(self.manifest, "aleph")
        completed = facade.record(
            "dev-1",
            "seed-1",
            "completed",
            request_payload={"candidate": "a"},
            receipt_payload={"fit": 0.9},
        )
        failed = facade.record(
            "dev-1",
            "seed-2",
            "failed",
            request_payload={"candidate": "b"},
            failure_code="adapter_timeout",
        )
        archive = PairedArchive.for_manifest(self.manifest).append(completed).append(failed)
        replay = archive.replay()
        self.assertEqual(replay["records"], 2)
        self.assertEqual(replay["byStatus"], {"completed": 1, "failed": 1, "indeterminate": 0, "blocked": 0})
        self.assertEqual(replay["byMethod"]["aleph"]["failed"], 1)

    def test_round_trip_is_digest_bound_and_canonical(self):
        facade = MethodFacade(self.manifest, "aleph")
        record = facade.record(
            "confirm-1",
            "seed-1",
            "indeterminate",
            request_payload={"candidate": "c"},
        )
        archive = PairedArchive.for_manifest(self.manifest).append(record)
        rebuilt = paired_archive_from_canonical(archive.to_canonical())
        self.assertEqual(rebuilt.digest, archive.digest)
        self.assertEqual(rebuilt.records[0].record_id, record.record_id)

    def test_rejects_duplicate_method_target_seed(self):
        facade = MethodFacade(self.manifest, "aleph")
        record = facade.record("dev-1", "seed-1", "blocked", request_payload={"x": 1}, failure_code="no_model")
        other = facade.record("dev-1", "seed-1", "blocked", request_payload={"x": 2}, failure_code="no_model")
        with self.assertRaisesRegex(PairedArchiveError, "duplicate methodId/targetId/seed"):
            PairedArchive(self.manifest.digest, (record, other))

    def test_rejects_manifest_or_model_mismatch_on_parse(self):
        facade = MethodFacade(self.manifest, "aleph")
        record = facade.record("dev-1", "seed-1", "completed", request_payload={"x": 1}, receipt_payload={"ok": True})
        value = PairedArchive.for_manifest(self.manifest).append(record).to_canonical()
        value["records"][0]["model"]["revision"] = "other"
        value["records"][0]["recordId"] = digest(value["records"][0])
        with self.assertRaises(PairedArchiveError):
            paired_archive_from_canonical(value)

    def test_optional_manifest_validation_checks_model_target_tier_and_budget(self):
        facade = MethodFacade(self.manifest, "aleph")
        record = facade.record(
            "dev-1", "seed-1", "completed", request_payload={"x": 1}, receipt_payload={"ok": True}
        )
        value = PairedArchive.for_manifest(self.manifest).append(record).to_canonical()
        parsed = paired_archive_from_canonical(value, manifest=self.manifest)
        self.assertEqual(parsed.digest, digest(value))

        wrong_model = replace(record, model_revision="other")
        wrong_model_value = PairedArchive.for_manifest(self.manifest).append(wrong_model).to_canonical()
        with self.assertRaisesRegex(PairedArchiveError, "record.model"):
            paired_archive_from_canonical(wrong_model_value, manifest=self.manifest)

        wrong_budget = replace(
            record,
            budget=replace(record.budget, proposal_calls=record.budget.proposal_calls + 1),
        )
        wrong_budget_value = PairedArchive.for_manifest(self.manifest).append(wrong_budget).to_canonical()
        with self.assertRaisesRegex(PairedArchiveError, "record.budget"):
            paired_archive_from_canonical(wrong_budget_value, manifest=self.manifest)

    def test_completed_and_failure_require_their_evidence(self):
        facade = MethodFacade(self.manifest, "aleph")
        with self.assertRaisesRegex(PairedArchiveError, "receiptDigest"):
            facade.record("dev-1", "seed-1", "completed", request_payload={"x": 1})
        with self.assertRaisesRegex(PairedArchiveError, "failureCode"):
            facade.record("dev-1", "seed-2", "failed", request_payload={"x": 2})

    def test_versioned_failure_states_require_failure_codes(self):
        facade = MethodFacade(self.manifest, "aleph")
        self.assertIn("indeterminate", OUTCOME_STATES)
        for offset, status in enumerate(FAILURE_OUTCOME_STATES, start=10):
            with self.subTest(status=status):
                with self.assertRaisesRegex(PairedArchiveError, "failureCode"):
                    facade.record(
                        "dev-1",
                        f"seed-{offset}",
                        status,
                        request_payload={"status": status},
                    )
                record = facade.record(
                    "dev-1",
                    f"seed-{offset}",
                    status,
                    request_payload={"status": status},
                    failure_code=f"fixture_{status}",
                )
                self.assertEqual(record.status, status)

    def test_outcome_state_boundaries_and_legacy_indeterminate(self):
        facade = MethodFacade(self.manifest, "aleph")
        with self.assertRaisesRegex(PairedArchiveError, "one of"):
            facade.record("dev-1", "seed-unknown", "unknown", request_payload={"x": 1})
        with self.assertRaisesRegex(PairedArchiveError, "must not carry failureCode"):
            facade.record(
                "dev-1",
                "seed-completed-failure",
                "completed",
                request_payload={"x": 1},
                receipt_payload={"ok": True},
                failure_code="unexpected",
            )
        legacy = facade.record(
            "dev-1",
            "seed-legacy-indeterminate",
            "indeterminate",
            request_payload={"x": 1},
        )
        self.assertEqual(legacy.status, "indeterminate")

    def test_replay_adds_outcome_state_counts_without_collapsing_new_states(self):
        facade = MethodFacade(self.manifest, "aleph")
        records = [
            facade.record(
                "dev-1",
                "seed-completed",
                "completed",
                request_payload={"x": "completed"},
                receipt_payload={"ok": True},
            ),
            facade.record(
                "dev-1",
                "seed-timeout",
                "timed_out",
                request_payload={"x": "timed_out"},
                failure_code="adapter_timeout",
            ),
            facade.record(
                "dev-1",
                "seed-invalid",
                "invalid_output",
                request_payload={"x": "invalid_output"},
                failure_code="schema_error",
            ),
            facade.record(
                "dev-1",
                "seed-legacy",
                "indeterminate",
                request_payload={"x": "indeterminate"},
            ),
        ]
        archive = PairedArchive.for_manifest(self.manifest)
        for record in records:
            archive = archive.append(record)
        replay = archive.replay()
        self.assertEqual(
            replay["byStatus"],
            {"completed": 1, "failed": 0, "indeterminate": 1, "blocked": 0},
        )
        self.assertEqual(replay["byOutcomeState"]["timed_out"], 1)
        self.assertEqual(replay["byOutcomeState"]["invalid_output"], 1)
        self.assertEqual(replay["byMethodOutcomeState"]["aleph"]["timed_out"], 1)
        self.assertEqual(replay["byMethodOutcomeState"]["aleph"]["invalid_output"], 1)
        self.assertEqual(replay["byMethod"]["aleph"]["failed"], 0)
        self.assertEqual(replay["schema"], "aleph-pilot-a-paired-replay/0.2.0")


if __name__ == "__main__":
    unittest.main()
