import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.live_mlx import (
    ParameterizedLiveBindingReceipt,
    run_parameterized_development_target,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.stage1_receipts import replay_stage1_sidecars
from search.pilot_a.stage1_receipts import Stage1ReceiptError
from search.pilot_a.target_material import PrivateTargetBundle, PrivateTargetMaterial
from search.pilot_a.tests import make_manifest


class Renderer:
    revision = "fixture-renderer/0.1.0"

    def render(self, request):
        return "PROMPT::" + request["targetId"]


class Adapter:
    def run(self, request):
        return {
            "sourceReceipt": {
                "targetId": request.target_id,
                "model": "fixture-model",
            },
            "output": {"text": "fixture-answer"},
            "evaluatorReceipt": {
                "targetDigest": request.target_digest,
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
            artifact = json.loads(
                (Path(tmp) / "pilot-a-parameterized-binding.json").read_text(encoding="utf-8")
            )
            self.assertEqual(artifact["schema"], "aleph-pilot-a-parameterized-live-binding/0.1.0")
            self.assertFalse(artifact["countsTowardScientificDenominator"])
            self.assertEqual(artifact["targetId"], "dev-1")
            replay = replay_stage1_sidecars(Path(tmp))
            self.assertEqual(replay["targetId"], "dev-1")
            self.assertEqual(set(replay["sidecars"]), {"source", "output", "evaluator"})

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
