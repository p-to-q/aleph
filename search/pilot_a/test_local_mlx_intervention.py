import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest, digest_bytes
from search.pilot_a.local_mlx_intervention import (
    InterventionProbeError,
    make_receipt,
    run_pair,
    synthetic_pair,
    validate_pair,
    verify_receipt,
    write_receipt,
)


class TinyTokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking=False):
        self.asserted = (tokenize, add_generation_prompt)
        return f"<user>{messages[0]['content']}<assistant>"

    def encode(self, text):
        if text == "3":
            return [7]
        if text == "5":
            return [9]
        if text.endswith("<assistant>3"):
            return [1, 2, 3, 6, 8, 7]
        if text.endswith("<assistant>5"):
            return [1, 2, 3, 7, 8, 9]
        # The changed operand is interior and the final token is a shared readout position.
        return [1, 2, 3, 6 if "to 2." in text else 7, 8]


class FakeBackend:
    def __init__(self, fail_at=None):
        self.forward_count = 0
        self.fail_at = fail_at

    @staticmethod
    def _baseline(marker):
        logits = [0.0] * 12
        if marker == 6:
            logits[7] = 3.0
            logits[9] = 0.0
        else:
            logits[7] = 0.0
            logits[9] = 3.0
        return logits

    def forward(self, token_ids, *, layer_index=None, position=None, donor=None):
        self.forward_count += 1
        if self.fail_at == self.forward_count:
            raise RuntimeError("injected fake backend failure")
        marker = token_ids[-2]
        logits = self._baseline(marker)
        activation = [marker] if layer_index is not None and donor is None else None
        if donor is not None and donor[0] != marker:
            logits[7] = 4.0 if donor[0] == 6 else 0.0
            logits[9] = 4.0 if donor[0] == 7 else 0.0
        return {"logits": logits, "activation": activation}


def _valid_pair():
    return validate_pair(TinyTokenizer(), synthetic_pair())


class LocalMlxInterventionTests(unittest.TestCase):
    def test_archived_qwen_single_pair_replay_is_identical_but_not_independent(self):
        root = Path(__file__).parent / "calibration" / "local-mlx-intervention-feasibility-20261223"
        original_path = root / "receipt.json"
        repeat_path = root / "receipt-repeat.json"
        original = json.loads(original_path.read_text(encoding="utf-8"))
        repeat = json.loads(repeat_path.read_text(encoding="utf-8"))
        self.assertTrue(verify_receipt(original_path)["valid"])
        self.assertTrue(verify_receipt(repeat_path)["valid"])
        self.assertEqual(original["plannedPairs"], repeat["plannedPairs"])
        self.assertEqual(original["rows"], repeat["rows"])
        self.assertEqual(original["summary"], repeat["summary"])
        self.assertEqual(original["metadata"]["model"], repeat["metadata"]["model"])
        self.assertEqual(original["summary"]["actualForwardCalls"], 8)
        self.assertEqual(original["rows"][0]["interchange"]["sourceToDestination"]["delta"], 0.375)
        self.assertEqual(original["rows"][0]["interchange"]["destinationToSource"]["delta"], 0.375)

    def test_pair_is_equal_length_answer_free_and_single_token(self):
        pair = validate_pair(TinyTokenizer(), synthetic_pair())
        self.assertEqual(pair["changedPromptPositions"], [3])
        self.assertEqual(pair["interventionPosition"], 4)
        self.assertEqual(len(pair["source"]["promptTokenIds"]), len(pair["destination"]["promptTokenIds"]))
        self.assertEqual(pair["source"]["answerTokenId"], 7)
        self.assertEqual(pair["destination"]["answerTokenId"], 9)
        self.assertEqual(pair["source"]["answerContinuationTokenIds"], [7])
        self.assertEqual(pair["oracleReceipt"]["checks"], 2)
        self.assertTrue(pair["oracleReceipt"]["digest"].startswith("sha256:"))
        self.assertNotIn("3", pair["source"]["renderedPrompt"])
        self.assertNotIn("5", pair["destination"]["renderedPrompt"])

    def test_success_checks_capture_noop_and_bidirectional_interchange(self):
        backend = FakeBackend()
        row = run_pair(backend, _valid_pair(), layer_index=3)
        self.assertEqual(row["status"], "completed")
        self.assertTrue(row["checks"]["captureOnlyPassed"])
        self.assertTrue(row["checks"]["noOpPassed"])
        self.assertEqual(row["forwardCalls"], 8)
        self.assertEqual(row["forwardCallsByPhase"], {
            "ordinaryForward": 2,
            "captureOnly": 2,
            "noOpReplacement": 2,
            "bidirectionalInterchange": 2,
        })
        self.assertEqual(backend.forward_count, 8)
        self.assertGreater(row["interchange"]["sourceToDestination"]["delta"], 0)
        self.assertGreater(row["interchange"]["destinationToSource"]["delta"], 0)
        donor = row["interchange"]["sourceToDestination"]["donorActivation"]
        self.assertEqual(donor["shape"], [1])
        self.assertEqual(donor["dtype"], "python-numeric")
        self.assertTrue(donor["sha256"].startswith("sha256:"))

    def test_backend_failure_is_a_terminal_row(self):
        row = run_pair(FakeBackend(fail_at=3), _valid_pair(), layer_index=3)
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["forwardCalls"], 3)
        self.assertEqual(row["failure"]["code"], "intervention_feasibility_error")

    def test_receipt_canonical_and_raw_digests_replay_without_mlx(self):
        pair = _valid_pair()
        row = run_pair(FakeBackend(), pair, layer_index=3)
        receipt = make_receipt(metadata={"model": {"id": "toy"}}, planned_pairs=[pair], rows=[row])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            canonical, raw = write_receipt(receipt, path)
            checked = verify_receipt(path)
            self.assertEqual(checked["receiptDigest"], canonical)
            self.assertEqual(checked["rawFileSha256"], raw)
            self.assertEqual(checked["completedRows"], 1)

    def test_checked_in_live_receipt_replays_and_binds_this_probe_source(self):
        source_path = Path(__file__).parent / "local_mlx_intervention.py"
        receipt_path = (
            Path(__file__).parent
            / "calibration"
            / "local-mlx-intervention-feasibility-20261223"
            / "receipt.json"
        )
        checked = verify_receipt(receipt_path)
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(checked["completedRows"], 1)
        self.assertEqual(checked["failedRows"], 0)
        self.assertEqual(receipt["metadata"]["probeSourceDigest"], digest_bytes(source_path.read_bytes()))
        self.assertEqual(receipt["summary"]["actualForwardCalls"], 8)
        self.assertEqual(receipt["rows"][0]["forwardCallsByPhase"], {
            "ordinaryForward": 2,
            "captureOnly": 2,
            "noOpReplacement": 2,
            "bidirectionalInterchange": 2,
        })
        self.assertEqual(receipt["plannedPairs"][0]["source"]["answerContinuationTokenIds"], [18])
        self.assertEqual(receipt["plannedPairs"][0]["destination"]["answerContinuationTokenIds"], [20])

    def test_failure_inclusive_receipt_and_tamper_detection(self):
        pair = _valid_pair()
        row = run_pair(FakeBackend(fail_at=1), pair, layer_index=3)
        receipt = make_receipt(metadata={}, planned_pairs=[pair], rows=[row])
        self.assertEqual(receipt["summary"]["failedRows"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            write_receipt(receipt, path)
            self.assertEqual(verify_receipt(path)["failedRows"], 1)
            value = json.loads(path.read_text())
            value["rows"][0]["status"] = "completed"
            path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(InterventionProbeError, "canonical receipt digest mismatch"):
                verify_receipt(path)

    def test_recomputed_digest_cannot_hide_forward_accounting_mismatch(self):
        pair = _valid_pair()
        row = run_pair(FakeBackend(), pair, layer_index=3)
        receipt = make_receipt(metadata={}, planned_pairs=[pair], rows=[row])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            write_receipt(receipt, path)
            value = json.loads(path.read_text())
            value["rows"][0]["forwardCallsByPhase"]["ordinaryForward"] = 3
            value["receiptDigest"] = digest({key: item for key, item in value.items() if key != "receiptDigest"})
            serialized = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
            path.write_text(serialized, encoding="utf-8")
            path.with_suffix(path.suffix + ".sha256").write_text(digest_bytes(serialized.encode("utf-8")) + "\n", encoding="ascii")
            with self.assertRaisesRegex(InterventionProbeError, "per-phase forward-call total"):
                verify_receipt(path)

    def test_rejects_answer_leak_and_multi_token_answer(self):
        cross_leak = synthetic_pair()
        cross_leak["destination"] = {
            "operand": 3,
            "prompt": "Add 1 to 3. Reply with the integer only.",
            "answer": "4",
        }

        class CrossLeakTokenizer(TinyTokenizer):
            def encode(self, text):
                if text == "4":
                    return [10]
                if text.endswith("<assistant>4"):
                    return [1, 2, 3, 7, 8, 10]
                return super().encode(text)

        with self.assertRaisesRegex(InterventionProbeError, "paired answer string appears"):
            validate_pair(CrossLeakTokenizer(), cross_leak)

        class MultiTokenTokenizer(TinyTokenizer):
            def encode(self, text):
                if text == "3":
                    return [7, 8]
                return super().encode(text)

        with self.assertRaisesRegex(InterventionProbeError, "exactly one token"):
            validate_pair(MultiTokenTokenizer(), synthetic_pair())

        class ContextMergeTokenizer(TinyTokenizer):
            def encode(self, text):
                if text.endswith("<assistant>3"):
                    return [1, 2, 3, 6, 8, 11]
                return super().encode(text)

        with self.assertRaisesRegex(InterventionProbeError, "append unchanged"):
            validate_pair(ContextMergeTokenizer(), synthetic_pair())

        wrong_answer = synthetic_pair()
        wrong_answer["source"]["answer"] = "4"
        with self.assertRaisesRegex(InterventionProbeError, "independent addition oracle"):
            validate_pair(TinyTokenizer(), wrong_answer)

        wrong_prompt = synthetic_pair()
        wrong_prompt["source"]["prompt"] = "Add 1 to 8. Reply with the integer only."
        with self.assertRaisesRegex(InterventionProbeError, "frozen task renderer"):
            validate_pair(TinyTokenizer(), wrong_prompt)


if __name__ == "__main__":
    unittest.main()
