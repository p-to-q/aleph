import hashlib
import json
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.controlled_synthetic_runner import verify_run_replay


ROOT = Path(__file__).resolve().parent
RUN_PATH = ROOT / "controlled-synthetic" / "receipt-v3-live-qwen-budget128-probeOK-20261222.json"
WRAPPER_PATH = ROOT / "controlled-synthetic" / "execution-v3-live-qwen-budget128-probeOK-20261222.json"
SOURCE_COMMIT = "463a57ef75bc9a777d6e234fb943ea3fed7dd286"


class ControlledSyntheticArtifactTests(unittest.TestCase):
    def test_v3_run_and_execution_wrapper_are_bound(self):
        run = json.loads(RUN_PATH.read_text())
        wrapper = json.loads(WRAPPER_PATH.read_text())
        self.assertEqual(wrapper["receiptDigest"], digest({k: v for k, v in wrapper.items() if k != "receiptDigest"}))
        self.assertEqual(wrapper["sourceCommit"], SOURCE_COMMIT)
        self.assertEqual(wrapper["runDigest"], run["runDigest"])
        self.assertEqual(wrapper["runArtifact"]["runDigest"], run["runDigest"])
        self.assertEqual(wrapper["runArtifact"]["schema"], run["schema"])
        self.assertEqual(
            wrapper["runArtifact"]["rawSha256"],
            "sha256:" + hashlib.sha256(RUN_PATH.read_bytes()).hexdigest(),
        )
        self.assertEqual(wrapper["evaluatorReceiptDigest"], run["evaluatorReceiptDigest"])
        self.assertEqual(wrapper["seedReceiptDigests"], run["seedReceiptDigests"])
        self.assertEqual(wrapper["runtimeEvidence"], run["runtimeEvidence"])
        self.assertFalse(wrapper["protectedNaturalDataUsed"])
        self.assertTrue(wrapper["syntheticOnly"])
        self.assertEqual(verify_run_replay(run), run)
        self.assertTrue(all(wrapper["verification"].values()))


if __name__ == "__main__":
    unittest.main()
