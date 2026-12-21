import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.engine.fixtures import canary as canary_fixture
from search.pilot_a.live_mlx import LiveBindingError, run_development_canary
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.tests import make_manifest


def _live_manifest():
    value = make_manifest()
    value["model"]["id"] = "mlx-community/Qwen3-1.7B-4bit"
    value["model"]["revision"] = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
    runtime = {"mlx": "0.31.2", "mlxLm": "0.31.3", "python": "3.13.2"}
    value["model"]["runtimeDigest"] = digest(runtime)
    value["model"]["tokenizerDigest"] = digest({"tokenizer": "fake"})
    value["targets"][0]["targetDigest"] = canary_fixture.canary_target_digest()
    value["methods"][0]["adapterId"] = "aleph-mlx-canary/pinned-evaluator"
    return manifest_from_canonical(value)


def _fake_runner(*, bundle, created_at):
    bundle = Path(bundle)
    (bundle / "materialized").mkdir(parents=True)
    runtime = {"mlx": "0.31.2", "mlxLm": "0.31.3", "python": "3.13.2"}
    (bundle / "manifest.json").write_text(
        json.dumps(
            {
                "streamDigest": "sha256:" + "a" * 64,
                "modelManifest": {
                    "tokenizerDigest": digest({"tokenizer": "fake"}),
                    "runtime": runtime,
                },
            }
        ),
        encoding="utf-8",
    )
    (bundle / "materialized" / "resource-ledger.json").write_text(
        json.dumps(
            {
                "W_search": {"components": {"proposalCalls": 1, "evaluationCalls": 2, "proposedCandidates": 2, "rejectedCandidates": 0}},
                "T_dec": {"byStage": {"discovery": {"calls": 2, "failures": 0, "inputTokens": 10, "outputTokens": 4, "samples": 2, "providerReportedTokens": 14}}},
                "D_crit": {"longestDependencyPath": 3},
                "V_verify": {"freshSamples": 2},
            }
        ),
        encoding="utf-8",
    )
    return {
        "runId": "fake-run",
        "status": "completed",
        "confirmationOutcome": "confirmed",
        "confirmedCandidateId": "candidate-1",
    }


class LiveMlxBindingTests(unittest.TestCase):
    def test_binds_development_target_and_writes_receipt(self):
        manifest = _live_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=_fake_runner,
            )
            self.assertEqual(receipt.status, "completed")
            self.assertEqual(receipt.confirmation_outcome, "confirmed")
            self.assertEqual(receipt.usage.evaluation_calls, 2)
            self.assertTrue((Path(tmp) / "pilot-a-binding.json").is_file())
            self.assertEqual(receipt.manifest_digest, manifest.digest)
            self.assertNotEqual(receipt.ledger_digest_before, receipt.ledger_digest_after)

    def test_rejects_non_development_target(self):
        manifest = _live_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(LiveBindingError, "development"):
                run_development_canary(
                    manifest=manifest,
                    target_id="confirm-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    canary_runner=_fake_runner,
                )

    def test_rejects_target_digest_mismatch(self):
        value = make_manifest()
        value["model"]["id"] = "mlx-community/Qwen3-1.7B-4bit"
        value["model"]["revision"] = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
        value["methods"][0]["adapterId"] = "aleph-mlx-canary/pinned-evaluator"
        manifest = manifest_from_canonical(value)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(LiveBindingError, "target digest"):
                run_development_canary(
                    manifest=manifest,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    canary_runner=_fake_runner,
                )


if __name__ == "__main__":
    unittest.main()
