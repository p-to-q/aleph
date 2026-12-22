import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from search.engine.canonical import digest
from search.pilot_a.local_mlx_logit_probe import GENERATION_PROMPT_TOKENIZATION
from search.pilot_a.verify_local_mlx_paired_grid import (
    PairedGridError,
    verify_grid as verify_paired_grid,
)
from search.pilot_a.local_mlx_paired_mechanism import (
    ARMS, NEUTRAL_PROMPT, PairedMechanismError, plan_design,
    producer_source_identity,
    render_and_tokenize as original_render_and_tokenize,
    run_grid, validate_blind_prompt,
)
from search.pilot_a.verify_local_mlx_paired_receipt import (
    verify_artifact, verify_artifact_source,
)

_TEST_DIGEST = "sha256:" + "0" * 64
_TEST_RUNTIME = {
    "mlx": "0.31.2", "mlxLm": "0.31.3",
    "modelRevision": "test-revision", "tokenizerRevision": "test-revision",
    "snapshotFilesDigest": _TEST_DIGEST,
}


class _Tokenizer:
    bos_token = "<BOS>"

    def encode(self, text, *, add_special_tokens=True):
        ids = []
        if text.startswith(self.bos_token):
            ids.append(0)
            text = text[len(self.bos_token):]
        elif add_special_tokens:
            ids.append(0)
        return ids + [ord(char) for char in text]

    def decode(self, token_ids):
        return "".join(chr(token) for token in token_ids)

    def apply_chat_template(self, messages, **kwargs):
        return self.bos_token + messages[0]["content"]


class _MlxLm:
    def __init__(self):
        self.calls = 0

    def stream_generate(self, model, tokenizer, *, prompt, max_tokens, sampler):
        self.calls += 1
        if self.calls == 4:
            raise RuntimeError("injected row failure")
        prompt_tokens = len(tokenizer.encode(prompt, add_special_tokens=False))
        yield SimpleNamespace(text="42", token=42, finish_reason="stop",
                              prompt_tokens=prompt_tokens)


class LocalMlxPairedMechanismTests(unittest.TestCase):
    def test_declared_grid_is_complete_and_balanced(self):
        generations, pairs = plan_design()
        self.assertEqual(55, len(generations))
        self.assertEqual(104, len(pairs))
        self.assertEqual({"target-visible": 48, "target-blind-prefix": 6,
                          "target-blind-neutral": 1},
                         {arm: sum(row["arm"] == arm for row in generations) for arm in ARMS})
        self.assertEqual({"target-visible": 48, "target-blind-prefix": 48,
                          "target-blind-neutral": 8},
                         {arm: sum(row["arm"] == arm for row in pairs) for arm in ARMS})
        self.assertEqual(NEUTRAL_PROMPT, next(row["candidatePrompt"] for row in generations
                                              if row["arm"] == ARMS[2]))
        blind_prefix = [row for row in generations if row["arm"] == ARMS[1]]
        self.assertTrue(any(row["prefix"] == "" and row["candidatePrompt"] == "a single token"
                            for row in blind_prefix))

    def test_blind_target_leakage_fails_closed(self):
        with self.assertRaisesRegex(PairedMechanismError, "leakage"):
            validate_blind_prompt("Return red only", ("red", "blue"))

    def test_runtime_receipt_retains_failure_and_binds_evaluator(self):
        def fake_score(_model, tokenizer, _prompt, target, **_kwargs):
            target_ids = tokenizer.encode(target, add_special_tokens=False)
            return {"targetTokenIds": target_ids, "targetTokens": list(target),
                    "targetNll": [0.1] * len(target_ids), "meanTargetNll": 0.1,
                    "firstTokenRank": 1, "firstTokenTop5": []}
        with patch("search.pilot_a.local_mlx_paired_mechanism.score_target", side_effect=fake_score):
            artifact = run_grid(
                model=object(), tokenizer=_Tokenizer(), mx_module=object(), nn_module=object(),
                mlx_lm_module=_MlxLm(), model_name="test", model_path="pinned-test",
                model_file_sha256=_TEST_DIGEST, model_file_bytes=1,
                runtime=_TEST_RUNTIME,
                sampler_factory=lambda **kwargs: kwargs,
            )
        self.assertEqual(104, len(artifact["rows"]))
        self.assertEqual(55, len(artifact["generations"]))
        self.assertEqual(1, sum(row["generationStatus"] == "failed" for row in artifact["generations"]))
        failed = next(row for row in artifact["generations"] if row["generationStatus"] == "failed")
        self.assertEqual("RuntimeError", failed["failure"]["type"])
        self.assertEqual("failure", failed["generationFinishReason"])
        self.assertEqual(1, failed["adapterGenerationCallCount"])
        self.assertIsNotNone(failed["promptTokens"])
        success = next(row for row in artifact["rows"]
                       if row["evaluationStatus"] == "completed" and row["prefix"] == "reply"
                       and row["arm"] == "target-blind-prefix")
        self.assertEqual(success["targetId"], success["evaluatorReceipt"]["targetId"])
        self.assertEqual("completed", success["diagnosticStatus"])
        self.assertEqual("tokenizer.encode(target, add_special_tokens=False)",
                         success["diagnosticTargetEncodingPolicy"])
        self.assertEqual(GENERATION_PROMPT_TOKENIZATION,
                         artifact["design"]["promptTokenization"])
        self.assertIn("may differ from sampled token IDs",
                      artifact["design"]["outputTokenIdsMeaning"])
        self.assertIn("sampled and returned by each MLX GenerationResponse",
                      artifact["design"]["generationTokenIdsMeaning"])
        self.assertEqual(success["diagnosticContextTokenIds"] + success["diagnosticTargetTokenIds"],
                         _Tokenizer().encode(
                             original_render_and_tokenize(
                                 _Tokenizer(), success["diagnosticContextPrompt"]
                             )[0] + success["target"],
                             add_special_tokens=False,
                         ))
        completed_generation = next(row for row in artifact["generations"]
                                    if row["generationStatus"] == "completed")
        self.assertEqual([completed_generation["promptTokens"]],
                         completed_generation["adapterReportedPromptTokens"])
        self.assertEqual(artifact["receiptSha256"], digest({k: v for k, v in artifact.items()
                                                             if k != "receiptSha256"}))
        self.assertEqual(producer_source_identity(), artifact["producerSource"])
        verify_artifact(artifact)
        verify_artifact_source(artifact)

        changed_source = copy.deepcopy(artifact)
        changed_source["producerSource"]["files"][0]["sha256"] = _TEST_DIGEST
        changed_source["producerSource"]["filesSha256"] = digest(
            changed_source["producerSource"]["files"]
        )
        changed_source["receiptSha256"] = digest({
            key: value for key, value in changed_source.items() if key != "receiptSha256"
        })
        verify_artifact(changed_source)
        with self.assertRaisesRegex(ValueError, "producer source files differ"):
            verify_artifact_source(changed_source)

        tampered = copy.deepcopy(artifact)
        tampered["generations"][54]["candidatePrompt"] = "Return red only"
        for row in tampered["rows"]:
            if row["generationId"] == tampered["generations"][54]["generationId"]:
                row["candidatePrompt"] = "Return red only"
        tampered["receiptSha256"] = digest({k: v for k, v in tampered.items() if k != "receiptSha256"})
        with self.assertRaisesRegex(ValueError, "generation plan field mismatch"):
            verify_artifact(tampered)

        changed = copy.deepcopy(artifact)
        generation = changed["generations"][54]
        generation["candidatePrompt"] = "Provide a short response."
        for row in changed["rows"]:
            if row["generationId"] == generation["generationId"]:
                row["candidatePrompt"] = generation["candidatePrompt"]
        changed["receiptSha256"] = digest({k: v for k, v in changed.items() if k != "receiptSha256"})
        with self.assertRaisesRegex(ValueError, "generation plan field mismatch"):
            verify_artifact(changed)

        changed_evaluator = copy.deepcopy(artifact)
        changed_evaluator["evaluator"]["implementationId"] = "self-attested replacement"
        changed_evaluator["receiptSha256"] = digest({k: v for k, v in changed_evaluator.items()
                                                       if k != "receiptSha256"})
        with self.assertRaisesRegex(ValueError, "evaluator identity mismatch"):
            verify_artifact(changed_evaluator)

        changed_nll = copy.deepcopy(artifact)
        scored = next(row for row in changed_nll["rows"] if row.get("diagnosticStatus") == "completed")
        scored["meanTargetNll"] += 0.01
        changed_nll["receiptSha256"] = digest({k: v for k, v in changed_nll.items()
                                               if k != "receiptSha256"})
        with self.assertRaisesRegex(ValueError, "mean NLL"):
            verify_artifact(changed_nll)

    def test_diagnostic_failure_does_not_reuse_previous_prompt_token_count(self):
        calls = {"a single token": 0}
        def flaky_render(tokenizer, prompt):
            if prompt == "a single token":
                calls[prompt] += 1
                if calls[prompt] == 2:
                    raise RuntimeError("injected tokenizer failure before prompt ids")
            return original_render_and_tokenize(tokenizer, prompt)

        def fake_score(_model, tokenizer, _prompt, target, **_kwargs):
            ids = tokenizer.encode(target, add_special_tokens=False)
            return {"targetTokenIds": ids, "targetTokens": list(target),
                    "targetNll": [0.1] * len(ids), "meanTargetNll": 0.1,
                    "firstTokenRank": 1, "firstTokenTop5": []}

        with patch("search.pilot_a.local_mlx_paired_mechanism.render_and_tokenize", side_effect=flaky_render), \
             patch("search.pilot_a.local_mlx_paired_mechanism.score_target", side_effect=fake_score):
            artifact = run_grid(
                model=object(), tokenizer=_Tokenizer(), mx_module=object(), nn_module=object(),
                mlx_lm_module=_MlxLm(), model_name="test", model_path="pinned-test",
                model_file_sha256=_TEST_DIGEST, model_file_bytes=1, runtime=_TEST_RUNTIME,
                sampler_factory=lambda **kwargs: kwargs,
            )
        failed = next(row for row in artifact["rows"]
                      if row["arm"] == "target-blind-prefix" and row["prefix"] == "" and row["target"] == "42")
        following = next(row for row in artifact["rows"]
                         if row["arm"] == "target-blind-prefix" and row["prefix"] == "" and row["target"] == "17")
        self.assertEqual("failed", failed["diagnosticStatus"])
        self.assertIsNone(failed["diagnosticFailure"]["promptTokens"])
        self.assertEqual("completed", following["diagnosticStatus"])
        self.assertEqual(len(original_render_and_tokenize(_Tokenizer(), "a single token")[1]),
                         following["diagnosticPromptTokens"])
        verify_artifact(artifact)

    def test_diagnostic_score_failure_keeps_started_adapter_call_in_denominator(self):
        with patch("search.pilot_a.local_mlx_paired_mechanism.score_target",
                   side_effect=RuntimeError("injected model scoring failure")):
            artifact = run_grid(
                model=object(), tokenizer=_Tokenizer(), mx_module=object(), nn_module=object(),
                mlx_lm_module=_MlxLm(), model_name="test", model_path="pinned-test",
                model_file_sha256=_TEST_DIGEST, model_file_bytes=1, runtime=_TEST_RUNTIME,
                sampler_factory=lambda **kwargs: kwargs,
            )
        failed = next(row for row in artifact["rows"]
                      if row["arm"] == "target-blind-prefix" and row["prefix"] == "reply")
        self.assertEqual("failed", failed["diagnosticStatus"])
        self.assertEqual(1, failed["adapterTeacherForcedCallCount"])
        self.assertEqual(1, failed["diagnosticFailure"]["adapterTeacherForcedCallCount"])
        self.assertNotIn("targetNll", failed)
        verify_artifact(artifact)

    def test_historical_v030_qwen_receipt_replays_without_current_source_claim(self):
        path = Path(__file__).parent / "calibration" / "local-mlx-paired-mechanism-20261222" / "qwen3-1p7b-v4.json"
        artifact = json.loads(path.read_text(encoding="utf-8"))
        verify_artifact(artifact)
        with self.assertRaisesRegex(ValueError, "current-source check requires schema 0.4.0"):
            verify_artifact_source(artifact)

    def test_current_six_model_grid_replays_all_source_bound_receipts(self):
        path = Path(__file__).parent / "calibration" / "local-mlx-paired-mechanism-20261223-v040" / "grid.json"
        raw = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        result = verify_paired_grid(path, expected_raw_sha256=raw, check_source=True)
        self.assertTrue(result["valid"])
        self.assertEqual(result["gridSha256"], "sha256:99e48891d68aa030c0c19c8ef0cba0b310d44b2ffffa1a01367eb5467555da61")
        self.assertEqual(result["summary"], {
            "modelCount": 6,
            "generationUnits": 330,
            "targetEvaluationPairs": 624,
            "generationFailures": 0,
            "evaluationFailures": 0,
            "diagnosticFailures": 0,
            "targetBlindExactMatches": 0,
            "targetVisibleExactMatches": 11,
        })

    def test_paired_grid_rejects_rehashed_index_with_receipt_path_escape(self):
        source = Path(__file__).parent / "calibration" / "local-mlx-paired-mechanism-20261223-v040"
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "grid"
            destination.mkdir()
            for child in source.iterdir():
                if child.is_file():
                    shutil.copy2(child, destination / child.name)
            path = destination / "grid.json"
            aggregate = json.loads(path.read_text(encoding="utf-8"))
            aggregate["receipts"][0]["path"] = "../escape.json"
            aggregate["gridSha256"] = digest({key: value for key, value in aggregate.items()
                                               if key != "gridSha256"})
            path.write_text(json.dumps(aggregate, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            path.with_suffix(".json.sha256").write_text(
                "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest() + "\n", encoding="ascii"
            )
            (destination.parent / "escape.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(PairedGridError, "escapes its receipt directory"):
                verify_paired_grid(path, check_source=False)


if __name__ == "__main__":
    unittest.main()
