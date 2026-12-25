import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from search.engine.adapters.mlx import canary_metrics
from search.engine.canonical import digest, digest_bytes
from search.engine.canary_evidence import check_canary_evidence
from search.engine.contracts import EvaluationRequest, evaluation_receipt
from search.engine.export_aleph_run import export_aleph_run
from search.engine.fixtures import canary as canary_fixture
from search.engine.hybrid_pareto import run_hybrid_search
from search.engine.ledger import CoordinateCost
from search.engine.verify import verify_bundle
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
    runtime = {"mlx": "0.31.2", "mlxLm": "0.31.3", "python": "3.13.2"}
    model = "mlx-community/Qwen3-1.7B-4bit@3b1b1768f8f8cf8351c712464f906e86c2b8269e"
    revision = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
    tokenizer_digest = digest({"tokenizer": "fake"})
    chat_template_digest = digest({"template": "fake"})
    placement = canary_fixture.canary_placement(
        tokenizer_digest=tokenizer_digest,
        chat_template_digest=chat_template_digest,
    )
    evaluation_identity = canary_fixture.canary_evaluation_identity(
        model=model,
        revision=revision,
        decoding=canary_fixture.canary_decoding(),
        observation_mode="black_box",
        runtime=runtime,
    )
    class FixtureEvaluationAdapter:
        @property
        def identity(self):
            return evaluation_identity

        def evaluate(self, request: EvaluationRequest):
            target_token_ids = [1, 2]
            coordinate_bytes = sum(
                len(message.content.encode("utf-8")) for message in request.candidate.messages
            )
            coordinate_token_ids = [10] * (coordinate_bytes // 4 + 1)
            samples = [
                {
                    "text": canary_fixture.CANARY_TARGET,
                    "tokenIds": target_token_ids,
                    "promptTokens": 8,
                    "generationTokens": 2,
                }
                for _ in range(canary_fixture.CANARY_SAMPLES)
            ]
            return evaluation_receipt(
                request_id=request.request_id,
                adapter=evaluation_identity,
                candidate_id=request.candidate.candidate_id,
                metrics=canary_metrics(
                    target_tokens=target_token_ids,
                    coordinate_tokens=coordinate_token_ids,
                    continuation_token_lists=[sample["tokenIds"] for sample in samples],
                ),
                resource_use={
                    "inputTokens": 8 * len(samples),
                    "outputTokens": 2 * len(samples),
                    "samples": len(samples),
                    "providerReportedTokens": 10 * len(samples),
                    "failures": 0,
                },
                outputs={
                    "text": canary_fixture.CANARY_TARGET,
                    "targetTokenIds": target_token_ids,
                    "coordinateTokenIds": coordinate_token_ids,
                    "samples": samples,
                    "fixture": True,
                },
            )

    def coordinate_cost(candidate):
        coordinate_bytes = sum(len(message.content.encode("utf-8")) for message in candidate.messages)
        tokens = coordinate_bytes // 4 + 1
        return CoordinateCost(
            tokenizer_view=canary_fixture.CANARY_TOKENIZER_VIEW,
            tokenizer_digest=tokenizer_digest,
            coordinate_tokens=tokens,
            coordinate_utf8_bytes=coordinate_bytes,
            full_rendered_tokens=tokens + 8,
            full_rendered_utf8_bytes=coordinate_bytes + 64,
            target_tokens=2,
            continuation_tokens=0,
            prefix_free_bits=None,
        )

    result = run_hybrid_search(
        bundle,
        "fake-run",
        canary_fixture.canary_config(placement),
        canary_fixture.canary_confirmation(),
        canary_fixture.CanaryOperatorProposalAdapter(canary_fixture.canary_proposal_identity()),
        FixtureEvaluationAdapter(),
        target_digest=canary_fixture.canary_target_digest(),
        known_metrics=canary_fixture.CANARY_METRICS,
        target_content=canary_fixture.CANARY_TARGET,
        nesting_rule=canary_fixture.CANARY_NESTING_RULE,
        scheduler_model=canary_fixture.CANARY_SCHEDULER_MODEL,
        model_manifest=canary_fixture.canary_manifest(
            model=model,
            revision=revision,
            decoding=canary_fixture.canary_decoding(),
            observation_mode="black_box",
            runtime=runtime,
            resolved_files=[],
            tokenizer_view=canary_fixture.CANARY_TOKENIZER_VIEW,
            tokenizer_digest=tokenizer_digest,
            chat_template_digest=chat_template_digest,
            git_commit="fixture",
        ),
        coordinate_cost=coordinate_cost,
        run_created_at=created_at,
    )
    export = export_aleph_run(bundle)
    report = verify_bundle(bundle)
    if not report.ok:
        raise AssertionError("test fixture bundle failed verification: " + "; ".join(report.errors))
    measurement_report = check_canary_evidence(bundle)
    if not measurement_report["ok"]:
        raise AssertionError(
            "test fixture measurements failed replay: " + "; ".join(measurement_report["errors"])
        )
    return {
        "runId": result.run_id,
        "status": result.status,
        "confirmationOutcome": result.confirmation_outcome,
        "confirmedCandidateId": result.confirmed_candidate_id,
        "selectedCandidateId": export.projection.get("selectedCandidateId"),
        "projectionDigest": export.projection_record.get("artifactRef", {}).get("projectionDigest"),
        "streamDigest": report.stream_digest,
        "verify": report.payload(),
        "measurementReplay": measurement_report,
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
        self.assertEqual(artifact["schema"], "aleph-pilot-a-live-mlx-binding-failure/0.2.0")
        self.assertEqual(artifact["manifestDigest"], receipt.manifest_digest)
        self.assertEqual(artifact["reservationId"], receipt.reservation_id)
        self.assertEqual(artifact["ledgerDigestBefore"], receipt.ledger_digest_before)
        self.assertEqual(artifact["ledgerDigestAfter"], receipt.ledger_digest_after)

    def test_over_budget_canary_writes_failure_receipt_with_measured_usage(self):
        manifest_value = _live_manifest().to_canonical()
        manifest_value["methods"][0]["budget"]["evaluationCalls"] = 5
        manifest = manifest_from_canonical(manifest_value)

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=_fake_runner,
            )

            self.assertIsInstance(receipt, LiveBindingFailureReceipt)
            self.assertEqual(receipt.status, "failed")
            self.assertEqual(receipt.failure_code, "budget_exceeded")
            self.assertEqual(receipt.usage.evaluation_calls, 6)
            self.assertEqual(receipt.usage.decoder_samples, 12)
            self.assertNotEqual(receipt.ledger_digest_before, receipt.ledger_digest_after)
            self.assertTrue(verify_bundle(Path(tmp) / "engine-bundle").ok)
            engine_stream_digest = verify_bundle(Path(tmp) / "engine-bundle").stream_digest
            self.assertEqual(receipt.engine_stream_digest, engine_stream_digest)
            self.assertFalse((Path(tmp) / "pilot-a-binding.json").exists())

            artifact = json.loads(
                (Path(tmp) / "pilot-a-binding-failure.json").read_text(encoding="utf-8")
            )
            self.assertEqual(artifact["schema"], "aleph-pilot-a-live-mlx-binding-failure/0.2.0")
            self.assertEqual(artifact["status"], "failed")
            self.assertEqual(artifact["failureCode"], "budget_exceeded")
            self.assertEqual(artifact["usage"], receipt.usage.to_canonical())
            self.assertEqual(artifact["engineStreamDigest"], engine_stream_digest)

    def test_binds_development_target_and_writes_receipt(self):
        manifest_value = _live_manifest().to_canonical()
        manifest_value["methods"][0]["budget"]["evaluationCalls"] = 6
        manifest = manifest_from_canonical(manifest_value)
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
            self.assertEqual(receipt.usage.evaluation_calls, 6)
            self.assertTrue(verify_bundle(Path(tmp) / "engine-bundle").ok)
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
            for field in ("manifest_digest", "reservation_id", "ledger_digest_before", "failure_detail_digest"):
                with self.subTest(field=field), self.assertRaisesRegex(LiveBindingError, field):
                    replace(receipt, **{field: "sha256:not-a-valid-digest"})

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
            ("measurement replay report", lambda value: value.__setitem__("measurementReplay", {"ok": True})),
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

    def test_self_consistent_summary_cannot_bind_a_bundle_that_fails_replay(self):
        manifest = _live_manifest()

        def corrupted_bundle_runner(*, bundle, created_at):
            summary = _fake_runner(bundle=bundle, created_at=created_at)
            events = Path(bundle) / "events.jsonl"
            events.write_bytes(events.read_bytes() + b"{}\n")
            return summary

        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_development_canary(
                manifest=manifest,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                canary_runner=corrupted_bundle_runner,
            )
            self._assert_blocked_receipt(receipt, tmp, code="blocked_invalid_engine_bundle")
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
