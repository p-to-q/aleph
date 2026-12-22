import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from search.engine.canonical import digest
from search.pilot_a.local_mlx_target_blind_control import (
    GENERIC_CANDIDATE_PROMPTS,
    TARGET_BLIND_SCHEMA,
    producer_source_identity,
    run_control,
)
from search.pilot_a.local_mlx_target_blind_grid import (
    GRID_PRODUCER_SOURCE_FILES,
    GRID_SCHEMA,
    TargetBlindGridError,
    verify_grid_receipts,
)
from search.pilot_a.local_mlx_logit_probe import (
    GENERATION_PROMPT_TOKENIZATION,
    TARGET_CONTINUATION_ENCODING,
)


class LocalMlxTargetBlindGridReceiptTests(unittest.TestCase):
    BASE = Path(__file__).parent / "calibration" / "local-mlx-target-blind-grid-20261222"
    TARGETS = ("42", "17", "red", "blue", "stop", "continue", "north", "south")

    def test_checked_in_grid_receipts_are_complete_and_bound(self):
        manifest = json.loads((self.BASE / "model-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["models"]), 6)
        aggregate = json.loads(
            (self.BASE / "receipts" / "grid.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            aggregate["gridSha256"],
            digest({key: value for key, value in aggregate.items() if key != "gridSha256"}),
        )
        receipts = sorted(self.BASE.joinpath("receipts").glob("*.json"))
        receipts = [path for path in receipts if path.name != "grid.json"]
        self.assertEqual(len(receipts), 6)
        self.assertEqual(aggregate["modelCount"], len(receipts))
        self.assertEqual(sum(len(json.loads(path.read_text())["rows"]) for path in receipts), 288)
        verified = verify_grid_receipts(
            aggregate,
            receipts_dir=self.BASE / "receipts",
            repository_root=Path(__file__).resolve().parents[2],
            expected_model_names=[item["modelName"] for item in manifest["models"]],
            expected_prompts=GENERIC_CANDIDATE_PROMPTS,
            expected_targets=self.TARGETS,
        )
        self.assertEqual(len(verified), 6)
        for path in receipts:
            artifact = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(artifact["schema"], "aleph-local-mlx-target-blind-control/0.1.0")
            self.assertNotIn("producerSource", artifact)
            self.assertEqual(
                artifact["receiptSha256"],
                digest({key: value for key, value in artifact.items() if key != "receiptSha256"}),
                path.name,
            )
            self.assertFalse(artifact["scientificUse"])
            self.assertTrue(artifact["syntheticOnly"])
            self.assertFalse(artifact["countsTowardScientificDenominator"])
            self.assertEqual(len(artifact["rows"]), 48)
            self.assertEqual(len({row["candidatePrompt"] for row in artifact["rows"]}), 6)
            self.assertEqual(
                len({(row["target"], row["candidatePrompt"]) for row in artifact["rows"]}),
                48,
            )
            outputs_by_prompt = {
                prompt: {row["generatedText"] for row in artifact["rows"] if row["candidatePrompt"] == prompt}
                for prompt in GENERIC_CANDIDATE_PROMPTS
            }
            self.assertTrue(all(len(outputs) == 1 for outputs in outputs_by_prompt.values()))
            for row in artifact["rows"]:
                self.assertEqual(row["status"], "completed")
                self.assertEqual(row["promptTargetVisibility"], "target-blind")
                self.assertNotIn(row["target"].lower(), row["candidatePrompt"].lower())
                self.assertIn(row["target"], self.TARGETS)

    def test_current_v020_six_model_run_and_repeatability_receipt(self):
        root = Path(__file__).resolve().parents[2]
        manifest = json.loads((self.BASE / "model-manifest.json").read_text(encoding="utf-8"))
        expected_names = [item["modelName"] for item in manifest["models"]]
        current_dir = root / "search/pilot_a/calibration/local-mlx-target-blind-grid-20261223-v020/receipts"
        current_grid = json.loads((current_dir / "grid.json").read_text(encoding="utf-8"))
        current = verify_grid_receipts(
            current_grid,
            receipts_dir=current_dir,
            repository_root=root,
            expected_model_names=expected_names,
            expected_prompts=GENERIC_CANDIDATE_PROMPTS,
            expected_targets=self.TARGETS,
        )
        self.assertEqual(len(current), 6)
        self.assertEqual(sum(len(artifact["rows"]) for artifact in current), 288)
        self.assertTrue(all(artifact["schema"] == "aleph-local-mlx-target-blind-control/0.2.0"
                            for artifact in current))
        self.assertTrue(all(artifact["design"]["generationInvocationCount"] == 48 for artifact in current))
        self.assertTrue(all(artifact["design"]["uniqueGenerationInputCount"] == 6 for artifact in current))

        repeat_dir = root / "search/pilot_a/calibration/local-mlx-target-blind-grid-20261223-v020-repeatability/receipts"
        repeat_grid = json.loads((repeat_dir / "grid.json").read_text(encoding="utf-8"))
        repeated = verify_grid_receipts(
            repeat_grid,
            receipts_dir=repeat_dir,
            repository_root=root,
            expected_model_names=("mlx-community/Llama-3.2-3B-Instruct-4bit",),
            expected_prompts=GENERIC_CANDIDATE_PROMPTS,
            expected_targets=self.TARGETS,
        )[0]
        current_llama = next(
            artifact for artifact in current
            if artifact["modelName"] == "mlx-community/Llama-3.2-3B-Instruct-4bit"
        )
        self.assertEqual(repeated["runtime"]["snapshotFilesDigest"], current_llama["runtime"]["snapshotFilesDigest"])
        self.assertEqual(repeated["modelFileSha256"], current_llama["modelFileSha256"])
        self.assertEqual(len(repeated["rows"]), 48)
        for original, replay in zip(current_llama["rows"], repeated["rows"]):
            for field in (
                "target", "candidatePrompt", "generatedText", "outputTokenIds",
                "targetTokenIds", "targetNll", "meanTargetNll", "firstTokenRank",
                "firstTokenTop5", "promptTokens",
            ):
                self.assertEqual(original[field], replay[field], field)

    def test_current_v030_grid_has_corrected_generation_and_continuation_tokenization(self):
        root = Path(__file__).resolve().parents[2]
        manifest = json.loads((self.BASE / "model-manifest.json").read_text(encoding="utf-8"))
        receipt_dir = root / "search/pilot_a/calibration/local-mlx-target-blind-grid-20261223-v030/receipts"
        aggregate = json.loads((receipt_dir / "grid.json").read_text(encoding="utf-8"))
        artifacts = verify_grid_receipts(
            aggregate,
            receipts_dir=receipt_dir,
            repository_root=root,
            expected_model_names=[item["modelName"] for item in manifest["models"]],
            expected_prompts=GENERIC_CANDIDATE_PROMPTS,
            expected_targets=self.TARGETS,
        )
        self.assertEqual(aggregate["schema"], GRID_SCHEMA)
        self.assertEqual(6, len(artifacts))
        self.assertEqual(288, sum(len(item["rows"]) for item in artifacts))
        self.assertTrue(all(item["design"]["promptTokenization"] == GENERATION_PROMPT_TOKENIZATION
                            for item in artifacts))
        self.assertTrue(all(item["design"]["targetContinuationEncoding"] == TARGET_CONTINUATION_ENCODING
                            for item in artifacts))
        self.assertTrue(all(item["design"]["outputTextTokenization"] ==
                            "tokenizer.encode(generatedText, add_special_tokens=False)"
                            for item in artifacts))
        self.assertTrue(all(row["status"] == "completed" for artifact in artifacts for row in artifact["rows"]))
        self.assertEqual(0, sum(bool(row.get("matched")) for artifact in artifacts for row in artifact["rows"]))
        expected_snapshot_digests = {
            "mlx-community/Qwen3-1.7B-4bit": "sha256:56e652258999ec2bc54f1af527e448a5582fd16163e716d9f23694742bbeab61",
            "mlx-community/Qwen3-4B-4bit": "sha256:02e9223bb02124e83481eade5d5908d777519d1a158a5ead40a0922b273ecdea",
            "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-4bit": "sha256:7d89cf5653235fa6efcdb9af0d59abdb48974b6196f153cfc0b6153399dae851",
            "mlx-community/DeepSeek-R1-Distill-Qwen-1.5B-8bit": "sha256:99786f5c102130a43298492af822006823015c59fd2058ae30ef5c7550e73034",
            "mlx-community/Llama-3.2-1B-Instruct-4bit": "sha256:ae060c8253213c541157e53ad3d0d14481042fde41f405bc525b541a3aa7bfb7",
            "mlx-community/Llama-3.2-3B-Instruct-4bit": "sha256:32cd6e9ecdf24f11051c694186f4e19f25bc21e5db8820b4758b40ce9a6755e4",
        }
        self.assertEqual({item["modelName"]: item["runtime"]["snapshotFilesDigest"] for item in artifacts},
                         expected_snapshot_digests)

    def _copy_fixture_to_temp(self, root: Path):
        receipt_dir = root / "receipts"
        receipt_dir.mkdir(parents=True)
        aggregate = json.loads((self.BASE / "receipts" / "grid.json").read_text(encoding="utf-8"))
        for entry in aggregate["receipts"]:
            source = Path(__file__).resolve().parents[2] / entry["output"]
            artifact = json.loads(source.read_text(encoding="utf-8"))
            destination = receipt_dir / source.name
            destination.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
            entry["output"] = destination.relative_to(root).as_posix()
        aggregate["gridSha256"] = digest(
            {key: value for key, value in aggregate.items() if key != "gridSha256"}
        )
        return aggregate, receipt_dir

    def _verify_temp(self, aggregate, receipt_dir: Path, root: Path):
        names = [item["modelName"] for item in json.loads(
            (self.BASE / "model-manifest.json").read_text(encoding="utf-8")
        )["models"]]
        return verify_grid_receipts(
            aggregate,
            receipts_dir=receipt_dir,
            repository_root=root,
            expected_model_names=names,
            expected_prompts=GENERIC_CANDIDATE_PROMPTS,
            expected_targets=self.TARGETS,
        )

    def test_duplicate_row_with_recomputed_receipt_digest_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            aggregate, receipt_dir = self._copy_fixture_to_temp(root)
            entry = aggregate["receipts"][0]
            path = root / entry["output"]
            artifact = json.loads(path.read_text(encoding="utf-8"))
            artifact["rows"][1] = copy.deepcopy(artifact["rows"][0])
            artifact["receiptSha256"] = digest(
                {key: value for key, value in artifact.items() if key != "receiptSha256"}
            )
            path.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
            entry["receiptSha256"] = artifact["receiptSha256"]
            aggregate["gridSha256"] = digest(
                {key: value for key, value in aggregate.items() if key != "gridSha256"}
            )
            with self.assertRaisesRegex(TargetBlindGridError, "duplicate target/prompt pair"):
                self._verify_temp(aggregate, receipt_dir, root)

    def test_aggregate_tampering_and_missing_receipts_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            aggregate, receipt_dir = self._copy_fixture_to_temp(root)
            aggregate["receipts"][0]["receiptSha256"] = "sha256:" + "0" * 64
            aggregate["gridSha256"] = digest(
                {key: value for key, value in aggregate.items() if key != "gridSha256"}
            )
            with self.assertRaisesRegex(TargetBlindGridError, "aggregate receipt digest mismatch"):
                self._verify_temp(aggregate, receipt_dir, root)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            aggregate, receipt_dir = self._copy_fixture_to_temp(root)
            (receipt_dir / Path(aggregate["receipts"][0]["output"]).name).unlink()
            with self.assertRaisesRegex(TargetBlindGridError, "receipt file is missing"):
                self._verify_temp(aggregate, receipt_dir, root)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            aggregate, receipt_dir = self._copy_fixture_to_temp(root)
            aggregate["receipts"].pop()
            aggregate["modelCount"] -= 1
            aggregate["gridSha256"] = digest(
                {key: value for key, value in aggregate.items() if key != "gridSha256"}
            )
            with self.assertRaisesRegex(TargetBlindGridError, "exact model set"):
                self._verify_temp(aggregate, receipt_dir, root)

    def test_new_receipts_pin_producer_source_and_source_digest(self):
        root = Path(__file__).resolve().parents[2]
        source = producer_source_identity(GRID_PRODUCER_SOURCE_FILES, repo_root=root)
        records = []
        for relative in GRID_PRODUCER_SOURCE_FILES:
            content = (root / relative).read_bytes()
            records.append({
                "path": relative,
                "bytes": len(content),
                "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
            })
        self.assertEqual(source["files"], records)
        self.assertEqual(source["filesSha256"], digest(records))
        self.assertEqual(source["filesSha256"], "sha256:55f131c79c9947b034bab08014223a72b812d54d2d68d4981bf4f4d2c9a2c428")

        fake_tokenizer = SimpleNamespace(encode=lambda _text, *, add_special_tokens=True: [1])
        fake_lm = SimpleNamespace(generate=lambda *_args, **_kwargs: "token")
        fake_score = {
            "targetTokenIds": [1],
            "targetTokens": ["42"],
            "targetNll": [0.25],
            "meanTargetNll": 0.25,
            "firstTokenRank": 1,
            "firstTokenTop5": [{"token": "token", "tokenId": 1, "logProb": -0.25}],
        }
        with patch("search.pilot_a.local_mlx_target_blind_control.render_and_tokenize", return_value=("prompt", [1])), \
             patch("search.pilot_a.local_mlx_target_blind_control.score_target", return_value=fake_score):
            artifact = run_control(
                model=object(), tokenizer=fake_tokenizer, mx_module=object(), nn_module=object(),
                mlx_lm_module=fake_lm, model_name="synthetic/test", model_path="/tmp/model",
                model_file_sha256="sha256:" + "1" * 64, model_file_bytes=1,
                runtime={"modelRevision": "local-path-unpinned", "tokenizerRevision": "local-path-unpinned"},
                targets=(("synthetic", "42"),), producer_source=source,
            )
        self.assertEqual(artifact["schema"], TARGET_BLIND_SCHEMA)
        self.assertEqual(TARGET_BLIND_SCHEMA, "aleph-local-mlx-target-blind-control/0.3.0")
        self.assertEqual(artifact["producerSource"], source)
        self.assertEqual(artifact["runtime"]["modelRevision"], "local-path-unpinned")
        self.assertEqual(artifact["runtime"]["tokenizerRevision"], "local-path-unpinned")
        self.assertEqual(artifact["design"]["uniqueGenerationInputCount"], 6)
        self.assertEqual(artifact["design"]["generationInvocationCount"], 6)
        self.assertEqual(artifact["design"]["targetContinuationEncoding"],
                         "tokenizer.encode(target, add_special_tokens=False)")
        self.assertEqual(
            artifact["design"]["rowUnit"],
            "target-prompt scoring pair; generation is invoked once per row",
        )
        self.assertEqual(
            artifact["receiptSha256"],
            digest({key: value for key, value in artifact.items() if key != "receiptSha256"}),
        )

        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            receipt_dir = temp_root / "receipts"
            receipt_dir.mkdir()
            path = receipt_dir / "synthetic-test.json"
            path.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
            aggregate = {
                "schema": GRID_SCHEMA,
                "scientificUse": False,
                "syntheticOnly": True,
                "countsTowardScientificDenominator": False,
                "purpose": "target-blind negative-control grid; mechanism/calibration only",
                "modelCount": 1,
                "receipts": [{
                    "modelName": artifact["modelName"],
                    "output": "receipts/synthetic-test.json",
                    "receiptSha256": artifact["receiptSha256"],
                }],
            }
            aggregate["gridSha256"] = digest(aggregate)
            verified = verify_grid_receipts(
                aggregate,
                receipts_dir=receipt_dir,
                repository_root=temp_root,
                expected_model_names=(artifact["modelName"],),
                expected_prompts=GENERIC_CANDIDATE_PROMPTS,
                expected_targets=("42",),
            )
            self.assertEqual(len(verified), 1)

            tampered = copy.deepcopy(artifact)
            tampered["producerSource"]["filesSha256"] = "sha256:" + "0" * 64
            tampered["receiptSha256"] = digest(
                {key: value for key, value in tampered.items() if key != "receiptSha256"}
            )
            path.write_text(json.dumps(tampered, indent=2) + "\n", encoding="utf-8")
            aggregate["receipts"][0]["receiptSha256"] = tampered["receiptSha256"]
            aggregate["gridSha256"] = digest(
                {key: value for key, value in aggregate.items() if key != "gridSha256"}
            )
            with self.assertRaisesRegex(TargetBlindGridError, "producer source identity mismatch"):
                verify_grid_receipts(
                    aggregate,
                    receipts_dir=receipt_dir,
                    repository_root=temp_root,
                    expected_model_names=(artifact["modelName"],),
                    expected_prompts=GENERIC_CANDIDATE_PROMPTS,
                    expected_targets=("42",),
                )


if __name__ == "__main__":
    unittest.main()
