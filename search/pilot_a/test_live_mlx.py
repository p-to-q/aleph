import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest, digest_bytes
from search.engine.fixtures import canary as canary_fixture
from search.pilot_a.live_mlx import LiveBindingError, LiveBindingFailureReceipt, run_development_canary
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
    stream_digest = "sha256:" + "a" * 64
    run_id = "fake-run"
    candidate_id = digest({"candidate": "fake-confirmed"})
    target_blob = bundle / "blobs" / "sha256" / target_blob_digest.split(":", 1)[1]
    target_blob.parent.mkdir(parents=True)
    target_blob.write_bytes(target_bytes)
    (bundle / "manifest.json").write_text(
        json.dumps(
            {
                "runId": run_id,
                "streamDigest": stream_digest,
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
    projection = {"runId": run_id, "selectedCandidateId": candidate_id}
    projection_digest = digest(projection)
    projection["artifactRef"] = {
        "runId": run_id,
        "bundleDigest": stream_digest,
        "projectionDigest": projection_digest,
    }
    exports = bundle / "exports"
    exports.mkdir()
    (exports / "aleph-run.json").write_text(json.dumps(projection), encoding="utf-8")
    verification = {
        "schemaVersion": "aleph-verify/0.1.0",
        "runId": run_id,
        "ok": True,
        "errors": [],
        "materializedDigests": {
            "archive": digest({"archive": 1}),
            "confirmation": digest({"confirmation": 1}),
            "resource-ledger": digest({"resource-ledger": 1}),
            "views": digest({"views": 1}),
        },
        "streamDigest": stream_digest,
        "confirmationOutcome": "confirmed",
        "archiveDigestAtFreeze": digest({"archive": 1}),
    }
    (bundle / "verify.json").write_text(json.dumps(verification), encoding="utf-8")
    return {
        "runId": run_id,
        "status": "completed",
        "confirmationOutcome": "confirmed",
        "confirmedCandidateId": candidate_id,
        "selectedCandidateId": candidate_id,
        "projectionDigest": projection_digest,
        "streamDigest": stream_digest,
        "verify": verification,
    }


class LiveMlxBindingTests(unittest.TestCase):
    def _assert_blocked_receipt(self, receipt, output_dir, *, code):
        self.assertIsInstance(receipt, LiveBindingFailureReceipt)
        self.assertEqual(receipt.status, "blocked")
        self.assertEqual(receipt.failure_code, code)
        self.assertEqual(receipt.manifest_digest, _live_manifest().digest)
        self.assertEqual(receipt.target_id, "dev-1")
        self.assertEqual(receipt.target_split, "development")
        self.assertEqual(receipt.method_id, "aleph")
        self.assertEqual(receipt.adapter_id, "aleph-mlx-canary/pinned-evaluator")
        self.assertTrue(receipt.reservation_id.startswith("sha256:"))
        self.assertNotEqual(receipt.ledger_digest_before, receipt.ledger_digest_after)
        self.assertTrue(receipt.failure_detail_digest.startswith("sha256:"))
        artifact = json.loads((Path(output_dir) / "pilot-a-binding-failure.json").read_text(encoding="utf-8"))
        self.assertEqual(artifact["schema"], "aleph-pilot-a-live-mlx-binding-failure/0.1.0")
        self.assertEqual(artifact["manifestDigest"], receipt.manifest_digest)
        self.assertEqual(artifact["reservationId"], receipt.reservation_id)
        self.assertEqual(artifact["ledgerDigestBefore"], receipt.ledger_digest_before)
        self.assertEqual(artifact["ledgerDigestAfter"], receipt.ledger_digest_after)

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

    def test_runner_exception_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def raising_runner(*, bundle, created_at):
            raise RuntimeError("simulated runner outage")

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=raising_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_runner_error")

    def test_non_mapping_runner_result_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def non_mapping_runner(*, bundle, created_at):
            return ["not", "a", "summary"]

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=non_mapping_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_runner_error")

    def test_inconsistent_canary_summary_is_blocked_before_success_receipt(self):
        manifest = _live_manifest()
        mutations = (
            ("status", lambda value: value.__setitem__("status", "failed")),
            ("malformed status", lambda value: value.__setitem__("status", [])),
            ("confirmation outcome", lambda value: value.__setitem__("confirmationOutcome", "rejected")),
            ("malformed confirmation outcome", lambda value: value.__setitem__("confirmationOutcome", {})),
            ("confirmed candidate", lambda value: value.__setitem__("confirmedCandidateId", digest({"candidate": "other"}))),
            ("candidate claims disagree with engine projection", lambda value: (value.__setitem__("confirmedCandidateId", digest({"candidate": "other"})), value.__setitem__("selectedCandidateId", digest({"candidate": "other"})))),
            ("malformed confirmed candidate", lambda value: value.__setitem__("confirmedCandidateId", [])),
            ("run id", lambda value: value.__setitem__("runId", "other-run")),
            ("malformed run id", lambda value: value.__setitem__("runId", [])),
            ("verification stream digest", lambda value: value["verify"].__setitem__("streamDigest", digest({"stream": "other"}))),
            ("verification verdict", lambda value: value["verify"].__setitem__("ok", False)),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                def inconsistent_runner(*, bundle, created_at, mutate=mutate):
                    summary = _fake_runner(bundle=bundle, created_at=created_at)
                    mutate(summary)
                    return summary

                receipt = run_development_canary(
                    manifest=manifest,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    canary_runner=inconsistent_runner,
                )
                self._assert_blocked_receipt(receipt, tmp, code="blocked_invalid_canary_summary")
                self.assertFalse((Path(tmp) / "pilot-a-binding.json").exists())

    def test_missing_engine_manifest_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def missing_manifest_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            (Path(bundle) / "manifest.json").unlink()
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=missing_manifest_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_missing_resource_ledger_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def missing_ledger_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            (Path(bundle) / "materialized" / "resource-ledger.json").unlink()
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=missing_ledger_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_malformed_engine_manifest_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def malformed_manifest_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            (Path(bundle) / "manifest.json").write_text("{broken", encoding="utf-8")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=malformed_manifest_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_malformed_resource_ledger_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def malformed_ledger_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            (Path(bundle) / "materialized" / "resource-ledger.json").write_text("{broken", encoding="utf-8")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=malformed_ledger_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_resource_ledger_missing_required_account_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()

        def missing_account_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            path = Path(bundle) / "materialized" / "resource-ledger.json"
            value = json.loads(path.read_text(encoding="utf-8"))
            del value["V_verify"]
            path.write_text(json.dumps(value), encoding="utf-8")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=missing_account_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_resource_ledger_missing_required_nested_field_writes_typed_blocked_receipt(self):
        manifest = _live_manifest()
        fields = (("W_search", "components"), ("T_dec", "byStage"), ("D_crit", "longestDependencyPath"), ("V_verify", "freshSamples"))
        for account, field in fields:
            with self.subTest(account=account, field=field):
                def missing_field_runner(*, bundle, created_at, account=account, field=field):
                    summary = _fake_runner(bundle=bundle, created_at=created_at)
                    path = Path(bundle) / "materialized" / "resource-ledger.json"
                    value = json.loads(path.read_text(encoding="utf-8"))
                    del value[account][field]
                    path.write_text(json.dumps(value), encoding="utf-8")
                    return summary

                with tempfile.TemporaryDirectory() as tmp:
                    receipt = run_development_canary(
                        manifest=manifest,
                        target_id="dev-1",
                        method_id="aleph",
                        output_dir=Path(tmp),
                        created_at="2026-12-22T00:00:00Z",
                        canary_runner=missing_field_runner,
                    )
                    self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_nested_ledger_string_is_blocked_with_typed_receipt(self):
        manifest = _live_manifest()

        def malformed_ledger_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            path = Path(bundle) / "materialized" / "resource-ledger.json"
            value = json.loads(path.read_text(encoding="utf-8"))
            value["W_search"]["components"]["proposalCalls"] = "1"
            path.write_text(json.dumps(value), encoding="utf-8")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=malformed_ledger_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_nested_ledger_negative_and_bool_are_blocked_with_typed_receipt(self):
        manifest = _live_manifest()
        for bad_value in (-1, True):
            with self.subTest(bad_value=bad_value):
                def malformed_ledger_runner(*, bundle, created_at, bad_value=bad_value):
                    summary = _fake_runner(bundle=bundle, created_at=created_at)
                    path = Path(bundle) / "materialized" / "resource-ledger.json"
                    value = json.loads(path.read_text(encoding="utf-8"))
                    value["T_dec"]["byStage"]["discovery"]["samples"] = bad_value
                    path.write_text(json.dumps(value), encoding="utf-8")
                    return summary

                with tempfile.TemporaryDirectory() as tmp:
                    receipt = run_development_canary(
                        manifest=manifest,
                        target_id="dev-1",
                        method_id="aleph",
                        output_dir=Path(tmp),
                        created_at="2026-12-22T00:00:00Z",
                        canary_runner=malformed_ledger_runner,
                    )
                    self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

    def test_every_consumed_nested_ledger_counter_rejects_string(self):
        manifest = _live_manifest()
        paths = (
            ("W_search", "components", "proposalCalls"),
            ("W_search", "components", "evaluationCalls"),
            ("W_search", "components", "proposedCandidates"),
            ("W_search", "components", "rejectedCandidates"),
            ("T_dec", "byStage", "discovery", "calls"),
            ("T_dec", "byStage", "discovery", "failures"),
            ("T_dec", "byStage", "discovery", "samples"),
            ("T_dec", "byStage", "discovery", "inputTokens"),
            ("T_dec", "byStage", "discovery", "outputTokens"),
            ("T_dec", "byStage", "discovery", "providerReportedTokens"),
            ("D_crit", "longestDependencyPath"),
            ("V_verify", "freshSamples"),
        )
        for path_parts in paths:
            with self.subTest(path=path_parts):
                def malformed_ledger_runner(*, bundle, created_at, path_parts=path_parts):
                    summary = _fake_runner(bundle=bundle, created_at=created_at)
                    ledger_path = Path(bundle) / "materialized" / "resource-ledger.json"
                    value = json.loads(ledger_path.read_text(encoding="utf-8"))
                    cursor = value
                    for part in path_parts[:-1]:
                        cursor = cursor[part]
                    cursor[path_parts[-1]] = "1"
                    ledger_path.write_text(json.dumps(value), encoding="utf-8")
                    return summary

                with tempfile.TemporaryDirectory() as tmp:
                    receipt = run_development_canary(
                        manifest=manifest,
                        target_id="dev-1",
                        method_id="aleph",
                        output_dir=Path(tmp),
                        created_at="2026-12-22T00:00:00Z",
                        canary_runner=malformed_ledger_runner,
                    )
                    self._assert_blocked_receipt(receipt, tmp, code="blocked_missing_materialization")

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
