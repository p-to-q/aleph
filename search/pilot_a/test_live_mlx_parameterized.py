import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from search.engine.canonical import digest
from search.pilot_a.live_mlx import (
    ParameterizedLiveBindingReceipt,
    run_parameterized_development_target,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.stage1_receipts import derive_stage1_run_summary, replay_stage1_sidecars, validate_stage1_run_manifest
from search.pilot_a.stage1_receipts import Stage1ReceiptError
from search.pilot_a.stage1_mlx_adapter import Stage1MLXAdapter
from search.pilot_a.target_material import PrivateTargetBundle, PrivateTargetMaterial
from search.pilot_a.tests import make_manifest


class Renderer:
    revision = "fixture-renderer/0.1.0"

    def render(self, request):
        return "PROMPT::" + request["targetId"]


class Tokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking):
        return [11, 12, 13]


def stream_generate(model, tokenizer, prompt_ids, *, max_tokens, sampler):
    yield SimpleNamespace(text=model["text"], prompt_tokens=len(prompt_ids), generation_tokens=1, finish_reason="stop")


class Adapter:
    def run(self, request):
        return {
            "sourceReceipt": {
                "targetId": request.target_id,
                "model": "fixture-model",
            },
            "output": {
                "text": "fixture-answer",
                "sampleTokenRows": [{"inputTokens": 2, "outputTokens": 1}],
            },
            "usage": {
                "schema": "aleph-pilot-a-baseline-usage/0.1.0",
                "proposalCalls": 1,
                "evaluationCalls": 1,
                "decoderSamples": 1,
                "decoderInputTokens": 2,
                "decoderOutputTokens": 1,
                "wallClockSeconds": 1,
                "humanMinutes": 0,
            },
            "evaluatorReceipt": {
                "targetDigest": request.target_digest,
                "status": "pass",
                "reliability": 1.0,
            },
        }


def _manifest_and_bundle():
    manifest = manifest_from_canonical(make_manifest())
    target = manifest.targets[0]
    material = {"question": "2+2"}
    private_target = PrivateTargetMaterial(
        target_id=target.target_id,
        target_digest=target.target_digest,
        material_kind="payload",
        material=material,
        material_digest=digest({"materialKind": "payload", "payload": material}),
    )
    bundle = PrivateTargetBundle(
        target_set_id=manifest.target_set_id,
        target_set_digest=digest({"targetSet": manifest.target_set_id}),
        split="development",
        targets=(private_target,),
    )
    return manifest, bundle


class ParameterizedLiveBindingTests(unittest.TestCase):
    def test_replay_malformed_json_fails_with_receipt_error(self):
        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=root, created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=Adapter(),
            )
            binding_path = root / "pilot-a-parameterized-binding.json"
            original_binding = binding_path.read_text(encoding="utf-8")
            binding_path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "must be an object"):
                replay_stage1_sidecars(root)
            binding_path.write_text(original_binding, encoding="utf-8")
            (root / "stage1-output-receipt.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "sidecar must be an object"):
                replay_stage1_sidecars(root)

    def test_historical_v01_binding_and_run_manifest_replay(self):
        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=root / "dev-1", created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=Adapter(),
            )
            binding_path = root / "dev-1" / "pilot-a-parameterized-binding.json"
            binding = json.loads(binding_path.read_text(encoding="utf-8"))
            binding["schema"] = "aleph-pilot-a-parameterized-live-binding/0.1.0"
            binding.pop("declaredBudget")
            binding.pop("usage")
            binding.pop("engineStreamDigest", None)
            binding_digest = digest(binding)
            binding_path.write_text(json.dumps(binding, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            for kind in ("source", "output", "evaluator"):
                sidecar_path = root / "dev-1" / f"stage1-{kind}-receipt.json"
                sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
                sidecar["bindingReceiptDigest"] = binding_digest
                sidecar_path.write_text(json.dumps(sidecar, indent=2, sort_keys=True) + "\n", encoding="utf-8")

            summary = derive_stage1_run_summary(root)
            legacy = dict(summary)
            legacy["schema"] = "aleph-pilot-a-stage1-development-run/0.1.0"
            for field in ("evaluatorNotRun", "scientificUse", "countsTowardScientificDenominator"):
                legacy.pop(field, None)
            legacy["rows"] = [
                {key: value for key, value in row.items() if key not in {"bindingDigest", "outputDir"}}
                for row in summary["rows"]
            ]
            manifest_path = root / "run-manifest.json"
            summary_path = root / "summary.json"
            manifest_path.write_text(json.dumps(legacy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            summary_without_manifest_index = dict(legacy)
            summary_without_manifest_index.pop("targetIds")
            summary_path.write_text(json.dumps(summary_without_manifest_index, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            validated = validate_stage1_run_manifest(manifest_path, summary_path=summary_path)
            self.assertEqual(validated["schema"], "aleph-pilot-a-stage1-development-run/0.1.0")
            self.assertEqual(validated["completed"], 1)

            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=root / "blocked", created_at="2026-12-22T00:00:01Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=None,
            )
            mixed = derive_stage1_run_summary(root)
            mixed["schema"] = "aleph-pilot-a-stage1-development-run/0.1.0"
            for field in ("evaluatorNotRun", "scientificUse", "countsTowardScientificDenominator"):
                mixed.pop(field)
            mixed["rows"] = [
                {key: value for key, value in row.items() if key not in {"bindingDigest", "outputDir"}}
                for row in mixed["rows"]
            ]
            mixed_path = root / "run-manifest-mixed-v01.json"
            mixed_path.write_text(json.dumps(mixed), encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "only supports completed rows"):
                validate_stage1_run_manifest(mixed_path)

            binding["unexpected"] = "field"
            binding_path.write_text(json.dumps(binding), encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "fields differ from v0.1"):
                replay_stage1_sidecars(root / "dev-1")

    def test_summary_preserves_completed_and_blocked_binding_rows(self):
        manifest_value = make_manifest()
        dev2 = json.loads(json.dumps(manifest_value["targets"][0]))
        dev2["targetId"] = "dev-2"
        dev2["targetDigest"] = digest({"target": "dev-2"})
        dev2["contamination"]["evidenceDigest"] = digest({"screen": "dev-2"})
        manifest_value["targets"].insert(1, dev2)
        dev3 = json.loads(json.dumps(manifest_value["targets"][0]))
        dev3["targetId"] = "dev-3"
        dev3["targetDigest"] = digest({"target": "dev-3"})
        dev3["contamination"]["evidenceDigest"] = digest({"screen": "dev-3"})
        manifest_value["targets"].insert(2, dev3)
        manifest = manifest_from_canonical(manifest_value)
        first = _manifest_and_bundle()[1].targets[0]
        second_material = {"question": "3+3"}
        second = PrivateTargetMaterial(
            target_id="dev-2", target_digest=dev2["targetDigest"], material_kind="payload",
            material=second_material,
            material_digest=digest({"materialKind": "payload", "payload": second_material}),
        )
        third_material = {"question": "4+4"}
        third = PrivateTargetMaterial(
            target_id="dev-3", target_digest=dev3["targetDigest"], material_kind="payload",
            material=third_material,
            material_digest=digest({"materialKind": "payload", "payload": third_material}),
        )
        bundle = PrivateTargetBundle(
            target_set_id=manifest.target_set_id,
            target_set_digest=digest({"targetSet": manifest.target_set_id}),
            split="development", targets=(first, second, third),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=root / "completed", created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=Adapter(),
            )
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-2", method_id="aleph",
                output_dir=root / "blocked", created_at="2026-12-22T00:00:01Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=None,
            )
            class OverBudgetAdapter:
                def run(self, request):
                    result = Adapter().run(request)
                    result["usage"]["decoderOutputTokens"] = 1001
                    result["output"]["sampleTokenRows"][0]["outputTokens"] = 1001
                    return result

            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-3", method_id="aleph",
                output_dir=root / "failed", created_at="2026-12-22T00:00:02Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=OverBudgetAdapter(),
            )
            summary = derive_stage1_run_summary(root)
            rows = {row["targetId"]: row for row in summary["rows"]}
            self.assertEqual(summary["completed"], 1)
            self.assertEqual(summary["blocked"], 1)
            self.assertEqual(summary["failed"], 1)
            self.assertEqual(rows["dev-1"]["evaluatorStatus"], "pass")
            self.assertEqual(rows["dev-2"]["evaluatorStatus"], "not_run")
            self.assertIsNone(rows["dev-2"]["evaluatorReliability"])
            self.assertEqual(rows["dev-3"]["evaluatorStatus"], "not_run")
            self.assertIsNone(rows["dev-3"]["evaluatorReliability"])

    def test_stage1_mlx_adapter_output_passes_parameterized_seam_offline(self):
        manifest, bundle = _manifest_and_bundle()
        private_target = bundle.targets[0]
        material = {"question": "2+2", "answerKey": "4"}
        updated_target = PrivateTargetMaterial(
            target_id=private_target.target_id,
            target_digest=private_target.target_digest,
            material_kind="payload",
            material=material,
            material_digest=digest({"materialKind": "payload", "payload": material}),
        )
        bundle = PrivateTargetBundle(
            target_set_id=bundle.target_set_id,
            target_set_digest=bundle.target_set_digest,
            split=bundle.split,
            targets=(updated_target,),
        )
        adapter = Stage1MLXAdapter.from_components(
            model={"text": "4"}, tokenizer=Tokenizer(), stream_generate=stream_generate,
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"}, tokenizer_digest=digest("tokenizer"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="stage1_exact_utf8_v1",
                evaluator_protocol_digest=digest({"protocol": "stage1"}),
                renderer=Renderer(), adapter=adapter,
            )
            self.assertEqual(receipt.status, "completed")
            replay_stage1_sidecars(Path(tmp))

    def test_parameterized_target_binds_receipts_and_ledger(self):
        manifest, bundle = _manifest_and_bundle()
        evaluator_digest = digest({"protocol": "exact-v0"})
        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_parameterized_development_target(
                manifest=manifest,
                bundle=bundle,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=evaluator_digest,
                renderer=Renderer(),
                adapter=Adapter(),
            )
            self.assertIsInstance(receipt, ParameterizedLiveBindingReceipt)
            self.assertEqual(receipt.status, "completed")
            self.assertFalse(receipt.scientific_use)
            self.assertNotEqual(receipt.ledger_digest_before, receipt.ledger_digest_after)
            self.assertTrue(receipt.source_receipt_digest.startswith("sha256:"))
            self.assertTrue(receipt.output_digest.startswith("sha256:"))
            self.assertTrue(receipt.evaluator_receipt_digest.startswith("sha256:"))
            self.assertEqual(receipt.usage.decoder_input_tokens, 2)
            artifact = json.loads(
                (Path(tmp) / "pilot-a-parameterized-binding.json").read_text(encoding="utf-8")
            )
            self.assertEqual(artifact["schema"], "aleph-pilot-a-parameterized-live-binding/0.2.0")
            self.assertFalse(artifact["countsTowardScientificDenominator"])
            self.assertEqual(artifact["targetId"], "dev-1")
            replay = replay_stage1_sidecars(Path(tmp))
            self.assertEqual(replay["targetId"], "dev-1")
            self.assertEqual(set(replay["sidecars"]), {"source", "output", "evaluator"})

    def test_missing_usage_cannot_complete_or_commit(self):
        class UnmeasuredAdapter:
            def run(self, request):
                result = Adapter().run(request)
                result.pop("usage")
                return result

        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=UnmeasuredAdapter(),
            )
            self.assertEqual(receipt.status, "blocked")
            self.assertEqual(receipt.failure_code, "blocked_missing_usage")
            self.assertIsNone(receipt.output_digest)
            self.assertIsNone(receipt.usage)

    def test_sample_count_and_aggregate_usage_must_match_adapter_rows(self):
        mutations = (
            ("sample count", "decoderSamples", 2),
            ("aggregate input", "decoderInputTokens", 3),
        )
        for label, field, value in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                class InconsistentAdapter:
                    def run(self, request):
                        result = Adapter().run(request)
                        result["usage"][field] = value
                        return result

                manifest, bundle = _manifest_and_bundle()
                receipt = run_parameterized_development_target(
                    manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                    output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                    evaluator_predicate="exact_match_v0",
                    evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                    renderer=Renderer(), adapter=InconsistentAdapter(),
                )
                self.assertEqual(receipt.status, "blocked")
                self.assertEqual(receipt.failure_code, "blocked_invalid_receipt_payload")

    def test_over_budget_usage_is_failed_and_retained(self):
        class OverBudgetAdapter:
            def run(self, request):
                result = Adapter().run(request)
                result["usage"]["decoderOutputTokens"] = 1001
                result["output"]["sampleTokenRows"][0]["outputTokens"] = 1001
                return result

        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=OverBudgetAdapter(),
            )
            self.assertEqual(receipt.status, "failed")
            self.assertEqual(receipt.failure_code, "failed_budget_exceeded")
            self.assertEqual(receipt.usage.decoder_output_tokens, 1001)
            self.assertIsNone(receipt.output_digest)

    def test_replay_rejects_usage_that_disagrees_with_sample_rows(self):
        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=Adapter(),
            )
            sidecar = Path(tmp) / "stage1-output-receipt.json"
            envelope = json.loads(sidecar.read_text(encoding="utf-8"))
            envelope["payload"]["sampleTokenRows"][0]["inputTokens"] = 7
            envelope["outputDigest"] = digest(envelope["payload"])
            sidecar.write_text(json.dumps(envelope), encoding="utf-8")
            binding_path = Path(tmp) / "pilot-a-parameterized-binding.json"
            binding = json.loads(binding_path.read_text(encoding="utf-8"))
            binding["outputDigest"] = envelope["outputDigest"]
            binding_path.write_text(json.dumps(binding), encoding="utf-8")
            binding_digest = digest(binding)
            for kind in ("source", "output", "evaluator"):
                envelope_path = Path(tmp) / f"stage1-{kind}-receipt.json"
                sidecar_envelope = json.loads(envelope_path.read_text(encoding="utf-8"))
                sidecar_envelope["bindingReceiptDigest"] = binding_digest
                envelope_path.write_text(json.dumps(sidecar_envelope), encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "usage|token"):
                replay_stage1_sidecars(Path(tmp))

    def test_replay_rejects_binding_schema_mismatch(self):
        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=Adapter(),
            )
            path = Path(tmp) / "pilot-a-parameterized-binding.json"
            binding = json.loads(path.read_text(encoding="utf-8"))
            binding["schema"] = "aleph-pilot-a-parameterized-live-binding/0.9.0"
            path.write_text(json.dumps(binding), encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "schema mismatch"):
                replay_stage1_sidecars(Path(tmp))

    def test_replay_rejects_redundant_nested_usage_mismatch(self):
        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            run_parameterized_development_target(
                manifest=manifest, bundle=bundle, target_id="dev-1", method_id="aleph",
                output_dir=Path(tmp), created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(), adapter=Adapter(),
            )
            path = Path(tmp) / "stage1-output-receipt.json"
            envelope = json.loads(path.read_text(encoding="utf-8"))
            envelope["payload"]["usage"] = {"inputTokens": 2, "outputTokens": 1, "samples": True}
            envelope["outputDigest"] = digest(envelope["payload"])
            path.write_text(json.dumps(envelope), encoding="utf-8")
            binding_path = Path(tmp) / "pilot-a-parameterized-binding.json"
            binding = json.loads(binding_path.read_text(encoding="utf-8"))
            binding["outputDigest"] = envelope["outputDigest"]
            binding_path.write_text(json.dumps(binding), encoding="utf-8")
            binding_digest = digest(binding)
            for kind in ("source", "output", "evaluator"):
                sidecar_path = Path(tmp) / f"stage1-{kind}-receipt.json"
                sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
                sidecar["bindingReceiptDigest"] = binding_digest
                sidecar_path.write_text(json.dumps(sidecar), encoding="utf-8")
            with self.assertRaisesRegex(Stage1ReceiptError, "nested usage"):
                replay_stage1_sidecars(Path(tmp))

    def test_sidecar_replay_rejects_each_envelope_identity_mismatch(self):
        identity_fields = (
            "targetSetDigest",
            "targetDigest",
            "targetMaterialDigest",
            "evaluatorProtocolDigest",
            "sourceMaterialDigest",
        )
        for field in identity_fields:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                manifest, bundle = _manifest_and_bundle()
                run_parameterized_development_target(
                    manifest=manifest,
                    bundle=bundle,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    evaluator_predicate="exact_match_v0",
                    evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                    renderer=Renderer(),
                    adapter=Adapter(),
                )
                sidecar = Path(tmp) / "stage1-source-receipt.json"
                envelope = json.loads(sidecar.read_text(encoding="utf-8"))
                envelope[field] = digest({"tampered": field})
                sidecar.write_text(json.dumps(envelope), encoding="utf-8")
                with self.assertRaisesRegex(Stage1ReceiptError, field):
                    replay_stage1_sidecars(Path(tmp))

    def test_missing_adapter_is_blocked_without_output_receipts(self):
        manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            receipt = run_parameterized_development_target(
                manifest=manifest,
                bundle=bundle,
                target_id="dev-1",
                method_id="aleph",
                output_dir=Path(tmp),
                created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(),
                adapter=None,
            )
            self.assertEqual(receipt.status, "blocked")
            self.assertEqual(receipt.failure_code, "blocked_missing_adapter")
            self.assertIsNone(receipt.output_digest)
            self.assertNotEqual(receipt.ledger_digest_before, receipt.ledger_digest_after)

    def test_v02_manifest_rejects_mismatched_bundle_target_set_digest(self):
        manifest_value = make_manifest()
        target_set_digest = digest({"targetSet": "authoritative-v0"})
        manifest_value["schema"] = "aleph-pilot-a-manifest/0.2.0"
        manifest_value["targetSetDigest"] = target_set_digest
        manifest = manifest_from_canonical(manifest_value)
        _legacy_manifest, bundle = _manifest_and_bundle()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "targetSetDigest"):
                run_parameterized_development_target(
                    manifest=manifest,
                    bundle=bundle,
                    target_id="dev-1",
                    method_id="aleph",
                    output_dir=Path(tmp),
                    created_at="2026-12-22T00:00:00Z",
                    evaluator_predicate="exact_match_v0",
                    evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                    renderer=Renderer(),
                    adapter=Adapter(),
                )

    def test_confirmation_and_held_out_targets_are_rejected(self):
        manifest, bundle = _manifest_and_bundle()
        with self.assertRaisesRegex(ValueError, "development targets"):
            run_parameterized_development_target(
                manifest=manifest,
                bundle=bundle,
                target_id="confirm-1",
                method_id="aleph",
                output_dir=Path(tempfile.mkdtemp()),
                created_at="2026-12-22T00:00:00Z",
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=digest({"protocol": "exact-v0"}),
                renderer=Renderer(),
                adapter=Adapter(),
            )


if __name__ == "__main__":
    unittest.main()
