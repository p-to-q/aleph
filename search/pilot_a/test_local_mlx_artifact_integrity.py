import json
import unittest
from pathlib import Path

from search.engine.canonical import digest


class LocalMlxArtifactIntegrityTests(unittest.TestCase):
    def test_all_checked_in_mechanism_and_logit_artifacts_recompute(self):
        root = Path(__file__).parent / "calibration"
        paths = sorted(root.glob("local-mlx-mechanism-20261222/*.json")) + sorted(root.glob("local-mlx-logit-20261222/*.json"))
        self.assertEqual(len(paths), 12)
        for path in paths:
            with self.subTest(path=path.name):
                artifact = json.loads(path.read_text(encoding="utf-8"))
                declared = artifact.get("artifactSha256")
                self.assertIsInstance(declared, str)
                self.assertEqual(declared, digest({key: value for key, value in artifact.items() if key != "artifactSha256"}))
