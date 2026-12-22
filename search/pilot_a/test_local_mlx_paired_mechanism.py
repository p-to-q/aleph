import unittest
from types import SimpleNamespace
from unittest.mock import patch

from search.engine.canonical import digest
from search.pilot_a.local_mlx_paired_mechanism import (
    ARMS, NEUTRAL_PROMPTS, PairedMechanismError, plan_rows,
    run_grid, validate_blind_prompt,
)


class _Tokenizer:
    def encode(self, text):
        return [len(text) % 97 + 1]

    def decode(self, token_ids):
        return str(token_ids[0])

    def apply_chat_template(self, messages, **kwargs):
        return messages[0]["content"]


class _MlxLm:
    def __init__(self):
        self.calls = 0

    def stream_generate(self, model, tokenizer, *, prompt, max_tokens, sampler):
        self.calls += 1
        if self.calls == 4:
            raise RuntimeError("injected row failure")
        yield SimpleNamespace(text="42", token=42, finish_reason="stop")


class LocalMlxPairedMechanismTests(unittest.TestCase):
    def test_declared_grid_is_complete_and_balanced(self):
        rows = plan_rows()
        self.assertEqual(144, len(rows))
        self.assertEqual(set(ARMS), {row["arm"] for row in rows})
        self.assertEqual({48}, {sum(row["arm"] == arm for row in rows) for arm in ARMS})
        self.assertTrue(all(row["promptTargetVisibility"] == "target-blind"
                            for row in rows if row["arm"] != ARMS[0]))
        self.assertEqual(NEUTRAL_PROMPTS[0], rows[2]["candidatePrompt"])

    def test_blind_target_leakage_fails_closed(self):
        with self.assertRaisesRegex(PairedMechanismError, "leakage"):
            validate_blind_prompt("Return red only", ("red", "blue"))

    def test_runtime_receipt_retains_failure_and_binds_evaluator(self):
        score = {"targetTokenIds": [42], "targetTokens": ["42"],
                 "targetNll": [0.1], "meanTargetNll": 0.1,
                 "firstTokenRank": 1, "firstTokenTop5": []}
        with patch("search.pilot_a.local_mlx_paired_mechanism.score_target", return_value=score):
            artifact = run_grid(
                model=object(), tokenizer=_Tokenizer(), mx_module=object(), nn_module=object(),
                mlx_lm_module=_MlxLm(), model_name="test", model_path="pinned-test",
                model_file_sha256="sha256:test", model_file_bytes=1,
                runtime={"mlx": "0.31.2", "mlxLm": "0.31.3"},
                sampler_factory=lambda **kwargs: kwargs,
            )
        self.assertEqual(144, len(artifact["rows"]))
        self.assertEqual(1, sum(row["status"] == "failed" for row in artifact["rows"]))
        failed = next(row for row in artifact["rows"] if row["status"] == "failed")
        self.assertEqual("RuntimeError", failed["failure"]["type"])
        self.assertEqual("failure", failed["generationFinishReason"])
        self.assertEqual(1, failed["generationCallCount"])
        success = next(row for row in artifact["rows"] if row["status"] == "completed")
        self.assertEqual("stop", success["generationFinishReason"])
        self.assertEqual(2, success["modelPassCount"])
        self.assertEqual(success["targetId"], success["evaluatorReceipt"]["targetId"])
        self.assertEqual(artifact["receiptSha256"], digest({k: v for k, v in artifact.items()
                                                             if k != "receiptSha256"}))


if __name__ == "__main__":
    unittest.main()
