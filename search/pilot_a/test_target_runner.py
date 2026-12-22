import unittest

from search.engine.canonical import digest
from search.pilot_a.target_material import PrivateTargetBundle, PrivateTargetMaterial
from search.pilot_a.target_runner import run_target_material


class Renderer:
    revision = "fixture-renderer/0.1.0"

    def __init__(self, prompt="PROMPT"):
        self.prompt = prompt
        self.requests = []

    def render(self, request):
        self.requests.append(request)
        return self.prompt + "::" + request["targetId"]


class Adapter:
    def __init__(self, output=None, error=None):
        self.output = output or {
            "sourceReceipt": {"source": "fixture"},
            "output": {"text": "answer"},
            "evaluatorReceipt": {"reliability": 1.0},
        }
        self.error = error
        self.requests = []

    def run(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        return self.output


def bundle():
    material = {"question": "2+2"}
    target = PrivateTargetMaterial(
        target_id="private-stage1:exact:01",
        target_digest=digest({"targetId": "private-stage1:exact:01"}),
        material_kind="payload",
        material=material,
        material_digest=digest({"materialKind": "payload", "payload": material}),
    )
    return PrivateTargetBundle(
        target_set_id="private-stage1",
        target_set_digest=digest({"targetSet": "private-stage1"}),
        split="development",
        targets=(target,),
    )


class TargetRunnerTests(unittest.TestCase):
    def setUp(self):
        self.bundle = bundle()
        self.target = self.bundle.targets[0]
        self.evaluator_digest = digest({"protocol": "exact-v0"})

    def run_one(self, renderer=None, adapter=None):
        return run_target_material(
            bundle=self.bundle,
            expected_bundle_digest=self.bundle.digest,
            target_id=self.target.target_id,
            expected_target_digest=self.target.target_digest,
            evaluator_predicate="exact_match_v0",
            evaluator_protocol_digest=self.evaluator_digest,
            method_id="fixture-method",
            renderer=renderer,
            adapter=adapter,
        )

    def test_dispatch_binds_payload_and_separate_receipts(self):
        renderer = Renderer()
        adapter = Adapter()
        result = self.run_one(renderer, adapter)
        self.assertEqual(result.status, "completed")
        self.assertEqual(len(renderer.requests), 1)
        self.assertEqual(renderer.requests[0]["materialDigest"], self.target.material_digest)
        self.assertEqual(len(adapter.requests), 1)
        self.assertEqual(adapter.requests[0].target_id, self.target.target_id)
        self.assertEqual(result.source_receipt_digest, digest(adapter.output["sourceReceipt"]))
        self.assertEqual(result.output_digest, digest(adapter.output["output"]))
        self.assertEqual(result.evaluator_receipt_digest, digest(adapter.output["evaluatorReceipt"]))
        self.assertFalse(result.to_canonical()["countsTowardScientificDenominator"])

    def test_missing_renderer_and_adapter_fail_closed(self):
        missing_renderer = self.run_one(None, Adapter())
        missing_adapter = self.run_one(Renderer(), None)
        self.assertEqual(missing_renderer.failure_code, "blocked_missing_renderer")
        self.assertEqual(missing_adapter.failure_code, "blocked_missing_adapter")

    def test_adapter_errors_and_incomplete_receipts_fail_closed(self):
        error = self.run_one(Renderer(), Adapter(error=RuntimeError("boom")))
        incomplete = self.run_one(Renderer(), Adapter(output={"output": {"text": "x"}}))
        self.assertEqual(error.failure_code, "blocked_adapter_error")
        self.assertEqual(incomplete.failure_code, "blocked_missing_receipt_fields")

    def test_digest_mismatch_rejects_before_dispatch(self):
        with self.assertRaisesRegex(ValueError, "bundleDigest"):
            run_target_material(
                bundle=self.bundle,
                expected_bundle_digest=digest({"wrong": True}),
                target_id=self.target.target_id,
                expected_target_digest=self.target.target_digest,
                evaluator_predicate="exact_match_v0",
                evaluator_protocol_digest=self.evaluator_digest,
                method_id="fixture-method",
                renderer=Renderer(),
                adapter=Adapter(),
            )


if __name__ == "__main__":
    unittest.main()
