import json
import tempfile
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.local_mlx_mechanism_analysis import (
    ANALYSIS_SCHEMA,
    MechanismAnalysisError,
    build_analysis,
)


class LocalMlxMechanismAnalysisTests(unittest.TestCase):
    ROOT = Path(__file__).parent / "calibration"

    def test_builds_expected_descriptive_grids(self):
        analysis = build_analysis(self.ROOT)
        self.assertEqual(analysis["schema"], ANALYSIS_SCHEMA)
        self.assertEqual(analysis["design"]["models"], 6)
        self.assertEqual(analysis["design"]["joinedRows"], 288)
        self.assertEqual(analysis["design"]["promptConstruction"], "prefix + target")
        self.assertEqual(analysis["design"]["promptTargetVisibility"], "target-visible")
        self.assertFalse(analysis["design"]["targetBlind"])
        self.assertEqual(len(analysis["cells"]), 6 * 4 * 6)
        self.assertEqual(len(analysis["prefixSensitivity"]), 6 * 4 * 2)
        self.assertEqual(len(analysis["nllMatchedRelation"]), 6)
        self.assertEqual(
            analysis["analysisSha256"],
            digest({key: value for key, value in analysis.items() if key != "analysisSha256"}),
        )

    def test_relation_is_descriptive_and_keeps_empty_match_cells_null(self):
        analysis = build_analysis(self.ROOT)
        deepseek = next(row for row in analysis["nllMatchedRelation"] if row["modelName"] == "DeepSeek-R1-Distill-Qwen-1.5B-4bit")
        self.assertEqual(deepseek["matchedRows"], 0)
        self.assertIsNone(deepseek["matchedMeanTargetNll"])
        self.assertIn("descriptive", deepseek["interpretation"])

    def test_tampered_source_digest_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for dirname in ("local-mlx-mechanism-20261222", "local-mlx-logit-20261222"):
                target = root / dirname
                target.mkdir(parents=True)
                source = self.ROOT / dirname / sorted(p.name for p in (self.ROOT / dirname).glob("*.json"))[0]
                artifact = json.loads(source.read_text())
                artifact["modelName"] = "tampered"
                (target / source.name).write_text(json.dumps(artifact), encoding="utf-8")
            # Fill the rest so the loader reaches the digest check for the tampered file.
            for dirname in ("local-mlx-mechanism-20261222", "local-mlx-logit-20261222"):
                target = root / dirname
                for source in (self.ROOT / dirname).glob("*.json"):
                    if not (target / source.name).exists():
                        (target / source.name).write_bytes(source.read_bytes())
            with self.assertRaisesRegex(MechanismAnalysisError, "artifact digest mismatch"):
                build_analysis(root)


if __name__ == "__main__":
    unittest.main()
