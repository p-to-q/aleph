import ast
import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest, digest_bytes
from search.pilot_a.synthetic_qwen3_interchange import (
    DONOR_CONDITIONS,
    InterchangeMatrixError,
    LAYER_INDICES,
    SCHEMA,
    TASK_VALUES,
    make_receipt,
    matrix_plan,
    run_matrix,
    task_spec,
    validate_task_tokenization,
    verify_receipt,
    write_receipt,
)


class FakeTokenizer:
    TOKEN_PATTERN = re.compile(r"<\|[^|]+\|>|[A-Za-z]+|\d+|[^\w\s]", re.UNICODE)

    def __init__(self):
        self.vocab = {}
        self.sequence_text = {}
        for digit in "0123456789":
            self.vocab[digit] = len(self.vocab) + 3

    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking=False):
        assert tokenize is False
        assert add_generation_prompt is True
        content = messages[0]["content"]
        return f"<|user|>\n{content}\n<|assistant|>\n"

    def encode(self, text):
        tokens = self.TOKEN_PATTERN.findall(text)
        ids = []
        for token in tokens:
            if token not in self.vocab:
                self.vocab[token] = len(self.vocab) + 3
            ids.append(self.vocab[token])
        self.sequence_text[tuple(ids)] = text
        return ids

    def token_id(self, text):
        return self.vocab[text]


class MultiTokenAnswerTokenizer(FakeTokenizer):
    def encode(self, text):
        if text == "3":
            return [991, 992]
        return super().encode(text)


class FakeBackend:
    def __init__(self, tokenizer, *, fail_at=None, corrupt_capture=False, corrupt_noop=False):
        self.tokenizer = tokenizer
        self.forward_count = 0
        self.fail_at = fail_at
        self.corrupt_capture = corrupt_capture
        self.corrupt_noop = corrupt_noop

    def _logits(self, token_ids):
        prompt = self.tokenizer.sequence_text[tuple(token_ids)]
        match = re.search(r"Compute (\d+) plus (\d+)", prompt)
        if match is None:
            raise AssertionError("fake backend received a non-task prompt")
        left, right = (int(value) for value in match.groups())
        answer_id = self.tokenizer.token_id(str(left + right))
        foil_id = self.tokenizer.token_id(str(left + right - 1))
        logits = [0.0] * (max(self.tokenizer.vocab.values()) + 5)
        logits[answer_id] = 3.0
        logits[foil_id] = 0.0
        return logits, answer_id

    def forward(self, token_ids, *, layer_index=None, position=None, donor=None):
        self.forward_count += 1
        if self.fail_at == self.forward_count:
            raise RuntimeError("injected fake backend failure")
        logits, answer_id = self._logits(token_ids)
        activation = [answer_id] if layer_index is not None and donor is None else None
        if layer_index is not None and donor is not None:
            donor_answer = int(donor[0])
            if donor_answer != answer_id:
                logits[answer_id] = 0.0
                logits[donor_answer] = 4.0
            elif self.corrupt_noop:
                logits[answer_id] += 0.25
        elif layer_index is not None and donor is None and self.corrupt_capture:
            logits[answer_id] += 0.25
        return {"logits": logits, "activation": activation}


class SyntheticQwen3InterchangeTests(unittest.TestCase):
    def test_frozen_task_grid_and_prompt_roles(self):
        self.assertEqual(TASK_VALUES, (2, 3, 4, 5, 6, 7))
        self.assertEqual(LAYER_INDICES, (3, 13))
        self.assertEqual(DONOR_CONDITIONS, ("same_answer", "wrong_answer"))
        planned = matrix_plan()
        self.assertEqual(len(planned), 24)
        self.assertEqual(len({row["rowId"] for row in planned}), 24)
        task = task_spec(4)
        self.assertEqual(task["recipient"]["prompt"], "Compute 4 plus 1. Reply with the integer only.")
        self.assertEqual(task["sameAnswerDonor"]["prompt"], "Compute 1 plus 4. Reply with the integer only.")
        self.assertEqual(task["wrongAnswerDonor"]["prompt"], "Compute 4 plus 2. Reply with the integer only.")
        self.assertEqual(task["recipient"]["answer"], task["sameAnswerDonor"]["answer"])
        self.assertEqual(task["foil"], task["wrongAnswerDonor"]["answer"])

    def test_task_tokenization_binds_single_token_answer_and_foil(self):
        tokenizer = FakeTokenizer()
        task = validate_task_tokenization(tokenizer, 5)
        self.assertEqual(task["position"], len(task["prompts"]["recipient"]["tokenIds"]) - 1)
        self.assertEqual(
            len({len(prompt["tokenIds"]) for prompt in task["prompts"].values()}),
            1,
        )
        self.assertEqual(task["answerTokenIds"]["recipient"], tokenizer.token_id("6"))
        self.assertEqual(task["answerTokenIds"]["foil"], tokenizer.token_id("7"))
        self.assertEqual(task["answerTokenIds"]["sameAnswerDonor"], task["answerTokenIds"]["recipient"])
        self.assertEqual(task["answerTokenIds"]["wrongAnswerDonor"], task["answerTokenIds"]["foil"])

    def test_multi_token_label_rejects_task_and_keeps_all_four_rows(self):
        tokenizer = MultiTokenAnswerTokenizer()
        with self.assertRaisesRegex(InterchangeMatrixError, "exactly one token"):
            validate_task_tokenization(tokenizer, 2)
        planned, rows = run_matrix(FakeBackend(tokenizer), tokenizer)
        self.assertEqual(len(planned), 24)
        failed = [row for row in rows if row["a"] == 2]
        self.assertEqual(len(failed), 4)
        self.assertTrue(all(row["status"] == "failed" for row in failed))
        self.assertTrue(all(row["failure"]["phase"] == "tokenizerValidation" for row in failed))
        self.assertEqual(sum(row["status"] == "completed" for row in rows), 20)

    def test_complete_fake_matrix_checks_capture_noop_and_records_margins(self):
        tokenizer = FakeTokenizer()
        backend = FakeBackend(tokenizer)
        planned, rows = run_matrix(backend, tokenizer)
        self.assertEqual(len(planned), 24)
        self.assertEqual(len(rows), 24)
        self.assertTrue(all(row["status"] == "completed" for row in rows))
        self.assertTrue(all(row["forwardCalls"] == 7 for row in rows))
        self.assertTrue(all(row["forwardCallsByPhase"] == {
            "ordinaryForward": 2,
            "captureOnly": 2,
            "noOpReplacement": 2,
            "interchange": 1,
        } for row in rows))
        self.assertEqual(backend.forward_count, 24 * 7)
        self.assertTrue(all(row["controls"]["captureOnlyPassed"] for row in rows))
        self.assertTrue(all(row["controls"]["noOpPassed"] for row in rows))
        same = next(row for row in rows if row["a"] == 2 and row["layerIndex"] == 3 and row["donorCondition"] == "same_answer")
        wrong = next(row for row in rows if row["a"] == 2 and row["layerIndex"] == 3 and row["donorCondition"] == "wrong_answer")
        self.assertEqual(same["logitMargins"]["recipientTargetMinusFoil"]["delta"], 0.0)
        self.assertLess(wrong["logitMargins"]["recipientTargetMinusFoil"]["delta"], 0.0)
        self.assertTrue(same["activations"]["donor"]["sha256"].startswith("sha256:"))
        self.assertTrue(same["logitDigests"]["recipientPatched"].startswith("sha256:"))

    def test_backend_failures_and_control_failures_are_retained(self):
        tokenizer = FakeTokenizer()
        planned, rows = run_matrix(FakeBackend(tokenizer, fail_at=1), tokenizer)
        self.assertEqual(rows[0]["status"], "failed")
        self.assertEqual(rows[0]["forwardCalls"], 1)
        self.assertEqual(len(rows), len(planned))
        self.assertEqual(sum(row["status"] == "failed" for row in rows), 1)

        tokenizer = FakeTokenizer()
        _, rows = run_matrix(FakeBackend(tokenizer, corrupt_capture=True), tokenizer)
        self.assertEqual(rows[0]["status"], "failed")
        self.assertEqual(rows[0]["failure"]["phase"], "captureOnly")
        self.assertEqual(rows[0]["forwardCalls"], 4)

        tokenizer = FakeTokenizer()
        _, rows = run_matrix(FakeBackend(tokenizer, corrupt_noop=True), tokenizer)
        self.assertEqual(rows[0]["status"], "failed")
        self.assertEqual(rows[0]["failure"]["phase"], "noOpReplacement")
        self.assertEqual(rows[0]["forwardCalls"], 6)

    def test_receipt_digest_replay_and_raw_file_binding(self):
        tokenizer = FakeTokenizer()
        planned, rows = run_matrix(FakeBackend(tokenizer), tokenizer)
        receipt = make_receipt(
            metadata={"backendKind": "fake_test_double", "modelCallMade": False},
            planned_rows=planned,
            rows=rows,
        )
        self.assertEqual(receipt["schema"], SCHEMA)
        self.assertFalse(receipt["scientificUse"])
        self.assertEqual(receipt["summary"]["plannedRows"], 24)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "interchange.json"
            canonical_digest, raw_digest = write_receipt(receipt, path)
            replay = verify_receipt(path)
            self.assertEqual(replay["receiptDigest"], canonical_digest)
            self.assertEqual(replay["rawFileSha256"], raw_digest)
            self.assertEqual(replay["completedRows"], 24)
            value = json.loads(path.read_text(encoding="utf-8"))
            value["rows"][0]["logitMargins"]["recipientTargetMinusFoil"]["delta"] += 1.0
            value["receiptDigest"] = digest({key: item for key, item in value.items() if key != "receiptDigest"})
            serialized = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
            path.write_text(serialized, encoding="utf-8")
            path.with_suffix(path.suffix + ".sha256").write_text(digest_bytes(serialized.encode("utf-8")) + "\n", encoding="ascii")
            with self.assertRaisesRegex(InterchangeMatrixError, "margin delta is inconsistent"):
                verify_receipt(path)

    def test_receipt_rejects_patch_position_that_is_not_final_prompt_token(self):
        tokenizer = FakeTokenizer()
        planned, rows = run_matrix(FakeBackend(tokenizer), tokenizer)
        mutated = copy.deepcopy(rows)
        mutated[0]["position"] -= 1
        with self.assertRaisesRegex(InterchangeMatrixError, "final aligned prompt token"):
            make_receipt(metadata={"backendKind": "fake_test_double", "modelCallMade": False}, planned_rows=planned, rows=mutated)

    def test_receipt_rejects_prompt_token_count_not_bound_by_token_ids(self):
        tokenizer = FakeTokenizer()
        planned, rows = run_matrix(FakeBackend(tokenizer), tokenizer)
        mutated = copy.deepcopy(rows)
        mutated[0]["promptTokenCounts"]["recipient"] += 1
        mutated[0]["promptTokenCounts"]["donor"] += 1
        with self.assertRaisesRegex(InterchangeMatrixError, "token count differs from the bound token-ID sequence"):
            make_receipt(metadata={"backendKind": "fake_test_double", "modelCallMade": False}, planned_rows=planned, rows=mutated)

    def test_receipt_rejects_donor_comparison_token_outside_frozen_condition(self):
        tokenizer = FakeTokenizer()
        planned, rows = run_matrix(FakeBackend(tokenizer), tokenizer)
        mutated = copy.deepcopy(rows)
        mutated[0]["tokenBindings"]["donorComparisonTokenId"] = mutated[0]["tokenBindings"]["recipientAnswerTokenId"]
        mutated[0]["logitMargins"]["donorAnswerMinusComparison"]["comparisonTokenId"] = mutated[0]["tokenBindings"]["recipientAnswerTokenId"]
        with self.assertRaisesRegex(InterchangeMatrixError, "frozen donor condition"):
            make_receipt(metadata={"backendKind": "fake_test_double", "modelCallMade": False}, planned_rows=planned, rows=mutated)

    def test_runner_module_has_no_mlx_import(self):
        source = Path(__file__).with_name("synthetic_qwen3_interchange.py").read_text(encoding="utf-8")
        imports = [node for node in ast.walk(ast.parse(source)) if isinstance(node, (ast.Import, ast.ImportFrom))]
        imported = []
        for node in imports:
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif node.module:
                imported.append(node.module)
        self.assertFalse(any(name == "mlx" or name.startswith("mlx.") for name in imported))

    def test_live_wrapper_import_does_not_load_mlx(self):
        root = Path(__file__).resolve().parents[2]
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; import search.pilot_a.local_mlx_qwen3_interchange; "
                "assert not any(name == 'mlx' or name.startswith('mlx.') or name == 'mlx_lm' "
                "or name.startswith('mlx_lm.') for name in sys.modules)",
            ],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
