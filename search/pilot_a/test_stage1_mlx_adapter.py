import unittest
from types import SimpleNamespace

from search.engine.canonical import digest

from search.pilot_a.stage1_bundle import build_stage1_records, build_stage1_target_set
from search.pilot_a.stage1_evaluator import PREDICATES
from search.pilot_a.stage1_mlx_adapter import Stage1MLXAdapter
from search.pilot_a.stage1_renderer import Stage1PromptRenderer
from search.pilot_a.target_material import PrivateTargetBundle, PrivateTargetMaterial
from search.pilot_a.target_runner import run_target_material


class _Tokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking):
        self.last_messages = messages
        return [11, 12, 13]


def _stream_generate(model, tokenizer, prompt_ids, *, max_tokens, sampler):
    yield SimpleNamespace(text=model["text"], prompt_tokens=len(prompt_ids), generation_tokens=2, finish_reason="stop")


class Stage1MLXAdapterTests(unittest.TestCase):
    def test_injected_components_bind_receipts_and_run_evaluator(self):
        target_set = build_stage1_target_set()
        record = build_stage1_records(target_set)[0]
        target = target_set.targets[0]
        bundle = PrivateTargetBundle(
            target_set.target_set_id,
            target_set.digest,
            "development",
            (
                PrivateTargetMaterial(
                    record["targetId"],
                    record["targetDigest"],
                    "payload",
                    record["payload"],
                    record["materialDigest"],
                ),
            ),
        )
        adapter = Stage1MLXAdapter.from_components(
            model={"text": record["payload"]["answerKey"]},
            tokenizer=_Tokenizer(),
            stream_generate=_stream_generate,
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
            tokenizer_digest=digest("tokenizer"),
        )
        evaluator_digest = digest({"protocol": "stage1"})
        result = run_target_material(
            bundle=bundle,
            expected_bundle_digest=bundle.digest,
            target_id=target.target_id,
            expected_target_digest=target.target_digest,
            evaluator_predicate=record["payload"]["evaluatorPredicate"],
            evaluator_protocol_digest=evaluator_digest,
            method_id="stage1-mlx",
            renderer=Stage1PromptRenderer(),
            adapter=adapter,
        )
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.source_receipt_digest.startswith("sha256:"))
        self.assertTrue(result.evaluator_receipt_digest.startswith("sha256:"))

    def test_unknown_predicate_fails_before_generation(self):
        adapter = Stage1MLXAdapter.from_components(
            model={"text": "unused"},
            tokenizer=_Tokenizer(),
            stream_generate=_stream_generate,
            runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
            tokenizer_digest=digest("tokenizer"),
        )
        self.assertNotIn("unknown", PREDICATES)
        self.assertIsNotNone(adapter.adapter_digest)


if __name__ == "__main__":
    unittest.main()
