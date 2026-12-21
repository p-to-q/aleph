import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest, digest_bytes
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
    model = "mlx-community/Qwen3-1.7B-4bit@3b1b1768f8f8cf8351c712464f906e86c2b8269e"
    revision = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
    evaluator = canary_fixture.canary_evaluation_identity(
        model=model,
        revision=revision,
        decoding=canary_fixture.canary_decoding(),
        observation_mode="black_box",
        runtime=runtime,
    )
    target_bytes = canary_fixture.CANARY_TARGET.encode("utf-8")
    target_blob_digest = digest_bytes(target_bytes)
    target_blob = bundle / "blobs" / "sha256" / target_blob_digest.split(":", 1)[1]
    target_blob.parent.mkdir(parents=True)
    target_blob.write_bytes(target_bytes)
    (bundle / "manifest.json").write_text(
        json.dumps(
            {
                "streamDigest": "sha256:" + "a" * 64,
                "targetDigest": canary_fixture.canary_target_digest(),
                "targetBlobDigest": target_blob_digest,
                "adapterDigests": [digest({"adapter": "fake-proposal"}), evaluator.adapter_digest],
                "modelManifest": {
                    "model": model,
                    "revision": revision,
                    "decoding": canary_fixture.canary_decoding(),
                    "observationMode": "black_box",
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
            self.assertEqual(
                receipt.evaluator_protocol_digest,
                canary_fixture.canary_evaluation_identity(
                    model="mlx-community/Qwen3-1.7B-4bit@3b1b1768f8f8cf8351c712464f906e86c2b8269e",
                    revision="3b1b1768f8f8cf8351c712464f906e86c2b8269e",
                    decoding=canary_fixture.canary_decoding(),
                    observation_mode="black_box",
                    runtime={"mlx": "0.31.2", "mlxLm": "0.31.3", "python": "3.13.2"},
                ).adapter_digest,
            )
            self.assertEqual(
                receipt.target_material_digest,
                digest({"materialKind": "payload", "payload": canary_fixture.CANARY_TARGET}),
            )
            binding = json.loads((Path(tmp) / "pilot-a-binding.json").read_text(encoding="utf-8"))
            self.assertEqual(binding["schema"], "aleph-pilot-a-live-mlx-binding/0.2.0")
            self.assertEqual(binding["evaluatorProtocolDigest"], receipt.evaluator_protocol_digest)
            self.assertEqual(binding["targetMaterialDigest"], receipt.target_material_digest)

    def test_rejects_malformed_runner_summary_before_receipt_write(self):
        manifest = _live_manifest()
        for label, mutate, message in (
            ("missing-run-id", lambda summary: summary.pop("runId"), "runId"),
            ("wrong-status", lambda summary: summary.update(status="failed"), "status"),
            ("missing-outcome", lambda summary: summary.update(confirmationOutcome=None), "confirmationOutcome"),
            ("confirmed-without-id", lambda summary: summary.update(confirmedCandidateId=None), "confirmed canary summaries"),
            ("non-confirmed-with-id", lambda summary: summary.update(confirmationOutcome="rejected"), "non-confirmed canary summaries"),
        ):
            def malformed_runner(*, bundle, created_at, mutate=mutate):
                summary = _fake_runner(bundle=bundle, created_at=created_at)
                mutate(summary)
                return summary
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as tmp:
                    with self.assertRaisesRegex(LiveBindingError, message):
                        run_development_canary(
                            manifest=manifest,
                            target_id="dev-1",
                            method_id="aleph",
                            output_dir=Path(tmp),
                            created_at="2026-12-22T00:00:00Z",
                            canary_runner=malformed_runner,
                        )
                    self.assertFalse((Path(tmp) / "pilot-a-binding.json").exists())

    def test_rejects_engine_bundle_without_evaluator_identity_before_receipt_write(self):
        manifest = _live_manifest()

        def wrong_evaluator_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            path = Path(bundle) / "manifest.json"
            value = json.loads(path.read_text(encoding="utf-8"))
            value["adapterDigests"] = [digest({"wrong": "evaluator"})]
            path.write_text(json.dumps(value), encoding="utf-8")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(LiveBindingError, "expected evaluator identity"):
                run_development_canary(
                    manifest=manifest,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    canary_runner=wrong_evaluator_runner,
                )
            self.assertFalse((Path(tmp) / "pilot-a-binding.json").exists())

    def test_rejects_engine_bundle_target_blob_mismatch_before_receipt_write(self):
        manifest = _live_manifest()

        def wrong_target_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            target_blob = Path(bundle) / "blobs" / "sha256" / digest_bytes(b"not the target").split(":", 1)[1]
            target_blob.write_bytes(b"not the target")
            path = Path(bundle) / "manifest.json"
            value = json.loads(path.read_text(encoding="utf-8"))
            value["targetBlobDigest"] = digest_bytes(b"not the target")
            path.write_text(json.dumps(value), encoding="utf-8")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(LiveBindingError, "targetBlobDigest"):
                run_development_canary(
                    manifest=manifest,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    canary_runner=wrong_target_runner,
                )
            self.assertFalse((Path(tmp) / "pilot-a-binding.json").exists())

    def test_rejects_engine_bundle_target_blob_content_mismatch_before_receipt_write(self):
        manifest = _live_manifest()

        def wrong_target_content_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            target_blob = (
                Path(bundle)
                / "blobs"
                / "sha256"
                / digest_bytes(canary_fixture.CANARY_TARGET.encode("utf-8")).split(":", 1)[1]
            )
            target_blob.write_bytes(b"not the pinned target")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(LiveBindingError, "differs from pinned canary source"):
                run_development_canary(
                    manifest=manifest,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    canary_runner=wrong_target_content_runner,
                )
            self.assertFalse((Path(tmp) / "pilot-a-binding.json").exists())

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
