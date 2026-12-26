import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from search.pilot_a.stage1_receipts import Stage1ReceiptError, validate_stage1_run_manifest


REAL_RECEIPT_ROOT = Path("/private/tmp/aleph-stage1-receipts/2026-12-22T0455Z-development16")


@unittest.skipUnless(REAL_RECEIPT_ROOT.is_dir(), "canonical Stage-1 receipt run is not present")
class Stage1RunManifestTests(unittest.TestCase):
    def _copy_run(self):
        temporary = TemporaryDirectory()
        root = Path(temporary.name) / "run"
        shutil.copytree(REAL_RECEIPT_ROOT, root)
        for name in ("run-manifest.json", "summary.json"):
            path = root / name
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["receiptRoot"] = str(root.resolve())
            for row in payload.get("rows", []):
                original = Path(row["bindingPath"])
                row["bindingPath"] = str((root / original.relative_to(REAL_RECEIPT_ROOT)).resolve())
            path.write_text(json.dumps(payload), encoding="utf-8")
        self.addCleanup(temporary.cleanup)
        return root

    def test_refreshed_manifest_and_summary_replay(self):
        root = self._copy_run()
        expected = json.loads((root / "summary.json").read_text(encoding="utf-8"))
        expected["targetIds"] = [row["targetId"] for row in expected["rows"]]
        (root / "run-manifest.json").write_text(json.dumps(expected), encoding="utf-8")
        validated = validate_stage1_run_manifest(root / "run-manifest.json", summary_path=root / "summary.json")
        self.assertEqual(validated["completed"], 16)
        self.assertEqual(validated["sidecarReplayPass"], 16)
        self.assertEqual(len(validated["rows"]), 16)

    def test_stale_zero_row_manifest_is_rejected(self):
        root = self._copy_run()
        with self.assertRaisesRegex(Stage1ReceiptError, "stale or inconsistent"):
            validate_stage1_run_manifest(root / "run-manifest.json", summary_path=root / "summary.json")

    def test_tampered_summary_row_is_rejected(self):
        root = self._copy_run()
        summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
        manifest = dict(summary)
        manifest["targetIds"] = [row["targetId"] for row in summary["rows"]]
        (root / "run-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        summary_path = root / "summary.json"
        summary["rows"][0]["outputDigest"] = "sha256:" + "0" * 64
        summary_path.write_text(json.dumps(summary), encoding="utf-8")
        with self.assertRaisesRegex(Stage1ReceiptError, "run summary"):
            validate_stage1_run_manifest(root / "run-manifest.json", summary_path=summary_path)


if __name__ == "__main__":
    unittest.main()
