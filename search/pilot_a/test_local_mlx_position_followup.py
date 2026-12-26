import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from search.engine.canonical import digest
from search.pilot_a import local_mlx_position_followup as followup


class _Tokenizer:
    bos_token = None

    @staticmethod
    def _continuation_ids(text):
        raw = hashlib.sha256(text.encode("utf-8")).digest()
        return [20 + raw[0] % 100, 140 + raw[1] % 100]

    def apply_chat_template(self, messages, *, add_generation_prompt, tokenize, enable_thinking=False):
        del add_generation_prompt, enable_thinking
        rendered = "<user>" + messages[0]["content"] + "</assistant>"
        return self.encode(rendered) if tokenize else rendered

    def encode(self, text, *, add_special_tokens=True):
        if text.startswith("<user>"):
            end = text.find("</assistant>")
            if end < 0:
                raise ValueError("missing assistant boundary")
            content = text[len("<user>"):end]
            suffix = text[end + len("</assistant>"):]
            prompt_ids = [10 + hashlib.sha256(content.encode()).digest()[0] % 100]
            ids = prompt_ids + (self._continuation_ids(suffix) if suffix else [])
        else:
            ids = self._continuation_ids(text)
        return ([1] + ids) if add_special_tokens else ids

    @staticmethod
    def decode(ids):
        return "".join(f"<{int(token_id)}>" for token_id in ids)


class _Array:
    def __init__(self, value):
        self.value = value

    def astype(self, _dtype):
        return self

    def __getitem__(self, index):
        value = self.value[index]
        return _Array(value) if isinstance(value, list) else value

    def tolist(self):
        return self.value


class _MX:
    float32 = object()

    @staticmethod
    def array(value):
        return _Array(value)


class _NN:
    @staticmethod
    def log_softmax(value, axis=-1):
        del axis
        return value


class _Model:
    def __call__(self, value):
        ids = value.tolist()[0]
        return _Array([[[0.0] * 512 for _ in ids]])


def _fake_manifest_context():
    paths = {name: Path("/tmp") / name.split("/")[-1] for name in followup.EXPECTED_MODELS}
    tokenizers = {name: _Tokenizer() for name in followup.EXPECTED_MODELS}
    snapshot_digest = digest([])

    def fake_identity(name, path):
        return {
            "modelName": name,
            "modelLocator": followup.MODEL_LOCATORS[name],
            "modelRevision": followup.mlx_adapter.PINNED_REVISION if name == followup.mlx_adapter.PINNED_MODEL else "local-path-unpinned",
            "snapshotFilesDigest": snapshot_digest,
            "snapshotFiles": [],
            "modelFileBytes": 1,
            "modelFileSha256": "sha256:" + "a" * 64,
        }

    return paths, tokenizers, snapshot_digest, fake_identity


def _make_manifest():
    paths, tokenizers, snapshot_digest, fake_identity = _fake_manifest_context()
    with (
        patch.object(followup, "EXPECTED_SNAPSHOT_DIGESTS", {name: snapshot_digest for name in followup.EXPECTED_MODELS}),
        patch.object(followup, "producer_source_identity", return_value={"files": [], "filesSha256": digest([])}),
        patch.object(followup, "_model_identity", side_effect=fake_identity),
    ):
        manifest = followup.prepare_manifest(tokenizers=tokenizers, model_paths=paths)
    return manifest, paths, tokenizers, snapshot_digest


def _fake_parts(_model, tokenizer, *, prompt, max_tokens, sampler):
    del sampler
    prompt_ids = followup.encode_rendered_prompt(tokenizer, prompt)
    del max_tokens
    return [SimpleNamespace(text="unmatched", token=2, prompt_tokens=len(prompt_ids), finish_reason="stop")]


def _failed_parts(*_args, **_kwargs):
    raise RuntimeError("synthetic generator failure")


def _make_receipts(manifest, paths):
    receipts = []
    snapshot_digest = manifest["models"][0]["snapshotFilesDigest"]
    for name in followup.EXPECTED_MODELS:
        model_spec = next(model for model in manifest["models"] if model["modelName"] == name)
        with (
            patch.object(followup, "MODEL_PATHS", paths),
            patch.object(followup, "EXPECTED_SNAPSHOT_DIGESTS", {key: snapshot_digest for key in followup.EXPECTED_MODELS}),
            patch.object(followup, "producer_source_identity", return_value=manifest["producerSource"]),
            patch.object(followup.mlx_adapter, "snapshot_files", return_value=[]),
            patch.object(followup.importlib.metadata, "version", side_effect=lambda package: "0.31.2" if package == "mlx" else "0.31.3"),
        ):
            artifact = followup.run_model_artifact(
                manifest=manifest,
                model_name=name,
                model=_Model(),
                tokenizer=_Tokenizer(),
                mx_module=_MX,
                nn_module=_NN,
                mlx_lm_module=SimpleNamespace(
                    make_sampler=lambda **_kwargs: object(),
                    stream_generate=_fake_parts,
                ),
            )
        receipts.append(artifact)
    return receipts


class LocalMlxPositionFollowupTests(unittest.TestCase):
    def test_teacher_forced_trace_records_both_positions_and_deterministic_ties(self):
        result = followup.score_position_trace(
            _Model(), _Tokenizer(), "answer one word only", "babe",
            mx_module=_MX, nn_module=_NN,
        )
        self.assertEqual(len(result["targetPositionTrace"]), 2)
        self.assertEqual(result["targetPositionTrace"][0]["conditioning"], "prompt")
        self.assertEqual(result["targetPositionTrace"][1]["conditioning"], "prompt-plus-teacher-forced-target-prefix")
        self.assertEqual([item["tokenId"] for item in result["targetPositionTrace"][0]["topK"]], [0, 1, 2, 3, 4])
        self.assertTrue(all(position["targetRankCompetitionTies"] == 1 for position in result["targetPositionTrace"]))

    def test_target_generation_is_seeded_tokenizer_only_and_boundary_stable(self):
        tokenizers = {name: _Tokenizer() for name in followup.EXPECTED_MODELS}
        first = followup.generate_target_map(tokenizers)
        second = followup.generate_target_map(tokenizers)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)
        self.assertEqual({family: sum(row["familyId"] == family for row in first) for family in followup.FAMILY_RECIPES}, {family: 16 for family in followup.FAMILY_RECIPES})
        self.assertEqual(len({row["target"] for row in first}), 64)
        for target in first:
            self.assertEqual(set(target["tokenizationByModel"]), set(followup.EXPECTED_MODELS))
            for model_tokens in target["tokenizationByModel"].values():
                self.assertEqual(len(model_tokens["targetTokenIds"]), 2)
                self.assertEqual(len(model_tokens["promptRows"]), 6)

    def test_manifest_contract_rejects_recomputed_family_and_payload_tampering(self):
        manifest, paths, tokenizers, snapshot_digest = _make_manifest()
        self.assertTrue(all("modelPath" not in model for model in manifest["models"]))
        self.assertTrue(all(model["modelLocator"] == followup.MODEL_LOCATORS[model["modelName"]] for model in manifest["models"]))
        with (
            patch.object(followup, "MODEL_PATHS", paths),
            patch.object(followup, "EXPECTED_SNAPSHOT_DIGESTS", {name: snapshot_digest for name in followup.EXPECTED_MODELS}),
            patch.object(followup, "producer_source_identity", return_value=manifest["producerSource"]),
        ):
            self.assertTrue(followup.validate_manifest(manifest, model_paths=paths, tokenizers=tokenizers)["valid"])
            replacement = next(
                first + second
                for first in followup._cv_syllables()
                for second in followup._cv_syllables()
                if first + second not in {target["target"] for target in manifest["targets"]}
            )
            for field, value in (("familyId", "cv_cv_x"), ("target", replacement)):
                tampered = copy.deepcopy(manifest)
                tampered["targets"][0][field] = value
                if field == "target":
                    tampered["targets"][0]["targetId"] = digest({
                        "generator": followup.TARGET_SEED,
                        "family": tampered["targets"][0]["familyId"],
                        "ordinal": tampered["targets"][0]["familyOrdinal"],
                        "target": value,
                    })
                tampered["manifestSha256"] = digest({key: item for key, item in tampered.items() if key != "manifestSha256"})
                with self.assertRaises(followup.PositionFollowupError):
                    followup.validate_manifest(tampered, model_paths=paths, tokenizers=tokenizers)
            tampered = copy.deepcopy(manifest)
            tampered["models"][0]["modelLocator"] = "/Users/example/private-model-store"
            tampered["manifestSha256"] = digest({key: item for key, item in tampered.items() if key != "manifestSha256"})
            with self.assertRaisesRegex(followup.PositionFollowupError, "portable model locator"):
                followup.validate_manifest(tampered, model_paths=paths, tokenizers=tokenizers)

    def test_six_model_receipts_and_paired_analysis_are_failure_inclusive(self):
        manifest, paths, _tokenizers, snapshot_digest = _make_manifest()
        with (
            patch.object(followup, "MODEL_PATHS", paths),
            patch.object(followup, "EXPECTED_SNAPSHOT_DIGESTS", {name: snapshot_digest for name in followup.EXPECTED_MODELS}),
            patch.object(followup, "producer_source_identity", return_value=manifest["producerSource"]),
        ):
            receipts = _make_receipts(manifest, paths)
            self.assertEqual(len(receipts), 6)
            for receipt in receipts:
                self.assertEqual(len(receipt["rows"]), 384)
                self.assertEqual(receipt["summary"]["generationCalls"], 384)
                self.assertEqual(receipt["summary"]["teacherForcedCalls"], 384)
                self.assertEqual(receipt["summary"]["completedRows"], 384)
                self.assertEqual(receipt["summary"]["failedRows"], 0)
                self.assertEqual(receipt["summary"]["exactMatches"], 0)
                self.assertEqual(receipt["summary"]["exactEvaluatedNonmatches"], 384)
                self.assertEqual(receipt["summary"]["generationOutputTokens"], 384)
                self.assertTrue(all(len(row["targetPositionTrace"]) == 2 for row in receipt["rows"]))
                self.assertTrue(followup._verify_model_artifact(receipt, manifest=manifest)["valid"])
            analysis = followup.build_analysis(manifest, receipts)
            self.assertFalse(analysis["scientificUse"])
            self.assertEqual(len(analysis["receiptDigests"]), 6)
            self.assertEqual(len(analysis["models"]), 6)
            with tempfile.TemporaryDirectory() as temp:
                receipt_paths = []
                for index, receipt in enumerate(receipts):
                    path = Path(temp) / f"model-{index}.json"
                    followup._write_json(path, receipt, "receiptSha256")
                    receipt_paths.append(path)
                replayed = followup.build_analysis_from_receipt_files(manifest, receipt_paths)
                analysis_path = Path(temp) / "analysis.json"
                followup._write_json(analysis_path, replayed, "analysisSha256")
                self.assertTrue(followup.verify_analysis_receipt(analysis_path, manifest=manifest, receipt_paths=receipt_paths)["valid"])
                with self.assertRaises(FileExistsError):
                    followup._write_json(analysis_path, replayed, "analysisSha256")
                analysis_path.with_suffix(".json.sha256").write_text("sha256:" + "0" * 64 + "\n")
                with self.assertRaisesRegex(followup.PositionFollowupError, "sidecar"):
                    followup.verify_analysis_receipt(analysis_path, manifest=manifest, receipt_paths=receipt_paths)
            with self.assertRaisesRegex(followup.PositionFollowupError, "exactly one receipt"):
                followup.build_analysis(manifest, receipts[:-1])

    def test_receipt_rejects_recomputed_row_and_summary_tampering(self):
        manifest, paths, _tokenizers, snapshot_digest = _make_manifest()
        with (
            patch.object(followup, "MODEL_PATHS", paths),
            patch.object(followup, "EXPECTED_SNAPSHOT_DIGESTS", {name: snapshot_digest for name in followup.EXPECTED_MODELS}),
            patch.object(followup, "producer_source_identity", return_value=manifest["producerSource"]),
        ):
            receipt = _make_receipts(manifest, paths)[0]
            changed = copy.deepcopy(receipt)
            changed["rows"][0]["target"] = "not-the-manifest-target"
            changed["receiptSha256"] = digest({key: value for key, value in changed.items() if key != "receiptSha256"})
            with self.assertRaisesRegex(followup.PositionFollowupError, "target/family binding"):
                followup._verify_model_artifact(changed, manifest=manifest)
            changed = copy.deepcopy(receipt)
            changed["summary"]["failedRows"] -= 1
            changed["receiptSha256"] = digest({key: value for key, value in changed.items() if key != "receiptSha256"})
            with self.assertRaisesRegex(followup.PositionFollowupError, "summary differs"):
                followup._verify_model_artifact(changed, manifest=manifest)

    def test_failed_generation_rows_remain_in_receipt_and_token_ledger(self):
        manifest, paths, _tokenizers, snapshot_digest = _make_manifest()
        name = followup.EXPECTED_MODELS[0]
        with (
            patch.object(followup, "MODEL_PATHS", paths),
            patch.object(followup, "EXPECTED_SNAPSHOT_DIGESTS", {model: snapshot_digest for model in followup.EXPECTED_MODELS}),
            patch.object(followup, "producer_source_identity", return_value=manifest["producerSource"]),
            patch.object(followup.mlx_adapter, "snapshot_files", return_value=[]),
            patch.object(followup.importlib.metadata, "version", side_effect=lambda package: "0.31.2" if package == "mlx" else "0.31.3"),
        ):
            receipt = followup.run_model_artifact(
                manifest=manifest,
                model_name=name,
                model=_Model(),
                tokenizer=_Tokenizer(),
                mx_module=_MX,
                nn_module=_NN,
                mlx_lm_module=SimpleNamespace(make_sampler=lambda **_kwargs: object(), stream_generate=_failed_parts),
            )
            summary = receipt["summary"]
            self.assertEqual(summary["plannedRows"], 384)
            self.assertEqual(summary["failedRows"], 384)
            self.assertEqual(summary["generationFailures"], 384)
            self.assertEqual(summary["diagnosticsCompleted"], 384)
            self.assertEqual(summary["exactUnevaluatedRows"], 384)
            self.assertEqual(summary["generationCalls"], 384)
            self.assertEqual(summary["generationInputTokens"], sum(len(row["promptTokenIds"]) for row in receipt["rows"]))
            self.assertEqual(summary["generationOutputTokens"], 0)
            self.assertTrue(followup._verify_model_artifact(receipt, manifest=manifest)["valid"])


if __name__ == "__main__":
    unittest.main()
