import unittest

from search.engine.canonical import digest
from search.pilot_a.manifest import (
    BUDGET_SCHEMA,
    MANIFEST_SCHEMA,
    TARGET_SCHEMA,
    PilotManifestError,
    canonical_manifest,
    manifest_from_canonical,
)


def make_manifest():
    def target(target_id, split, source_kind):
        return {
            "schema": TARGET_SCHEMA,
            "targetId": target_id,
            "targetDigest": digest({"target": target_id}),
            "split": split,
            "sourceKind": source_kind,
            "stratum": source_kind,
            "sourceGroupId": target_id,
            "memberRole": "single",
            "contamination": {
                "status": "screened_clean",
                "screenVersion": "contamination-screen/0.1.0",
                "evidenceDigest": digest({"screen": target_id}),
            },
        }

    budget = {
        "schema": BUDGET_SCHEMA,
        "proposalCalls": 20,
        "evaluationCalls": 40,
        "decoderSamples": 80,
        "decoderInputTokens": 1000,
        "decoderOutputTokens": 1000,
        "wallClockSeconds": 300,
        "humanMinutes": 0,
    }
    return {
        "schema": MANIFEST_SCHEMA,
        "studyId": "pilot-a-v0",
        "version": "0.1.0",
        "createdAt": "2026-12-22T00:00:00Z",
        "model": {
            "id": "local-qwen",
            "revision": "rev-1",
            "tokenizerDigest": digest({"tokenizer": "t"}),
            "runtimeDigest": digest({"runtime": "r"}),
        },
        "targetSetId": "targets-v0",
        "confirmationProtocol": "fresh-confirmation/0.1.0",
        "contaminationLedgerVersion": "contamination-ledger/0.1.0",
        "targets": [
            target("dev-1", "development", "canonical"),
            target("confirm-1", "confirmation", "paraphrase"),
            target("heldout-1", "held_out", "novel"),
        ],
        "methods": [
            {
                "methodId": "aleph",
                "adapterId": "aleph-hybrid",
                "codeRevision": "abc123",
                "accessTier": "black_box",
                "baselineRole": "aleph",
                "budget": budget,
                "configDigest": digest({"method": "aleph"}),
            }
        ],
    }


class PilotManifestTests(unittest.TestCase):
    def test_round_trip_and_digest_are_stable(self):
        value = make_manifest()
        parsed = manifest_from_canonical(value)
        self.assertEqual(parsed.split_counts, {"development": 1, "confirmation": 1, "held_out": 1})
        self.assertEqual(parsed.digest, manifest_from_canonical(canonical_manifest(value)).digest)

    def test_rejects_unknown_field(self):
        value = make_manifest()
        value["unexpected"] = True
        with self.assertRaisesRegex(PilotManifestError, "unknown field"):
            manifest_from_canonical(value)

    def test_rejects_duplicate_target_and_missing_split(self):
        value = make_manifest()
        value["targets"][1]["targetId"] = value["targets"][0]["targetId"]
        with self.assertRaisesRegex(PilotManifestError, "duplicate targetId"):
            manifest_from_canonical(value)
        value = make_manifest()
        value["targets"] = value["targets"][:2]
        with self.assertRaisesRegex(PilotManifestError, "held_out"):
            manifest_from_canonical(value)

    def test_rejects_bad_digest_and_budget(self):
        value = make_manifest()
        value["model"]["tokenizerDigest"] = "sha256:not-a-digest"
        with self.assertRaises(PilotManifestError):
            manifest_from_canonical(value)

    def test_rejects_source_group_spanning_splits(self):
        value = make_manifest()
        value["targets"][1]["sourceGroupId"] = value["targets"][0]["sourceGroupId"]
        with self.assertRaisesRegex(PilotManifestError, "sourceGroupId.*spans splits"):
            manifest_from_canonical(value)
        value = make_manifest()
        value["methods"][0]["budget"]["proposalCalls"] = -1
        with self.assertRaises(PilotManifestError):
            manifest_from_canonical(value)


if __name__ == "__main__":
    unittest.main()
