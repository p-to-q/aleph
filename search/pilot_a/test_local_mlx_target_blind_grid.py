import tempfile
import unittest
from pathlib import Path

from search.pilot_a.local_mlx_target_blind_grid import (
    TargetBlindGridError,
    validate_model_manifest,
)


class LocalMlxTargetBlindGridTests(unittest.TestCase):
    def test_manifest_is_canonicalized(self):
        result = validate_model_manifest(
            [{"modelName": "one", "modelPath": "/tmp/one"}, {"modelName": "two", "modelPath": "/tmp/two"}]
        )
        self.assertEqual(result[0]["modelName"], "one")

    def test_duplicate_model_names_fail_closed(self):
        with self.assertRaisesRegex(TargetBlindGridError, "duplicate"):
            validate_model_manifest(
                [{"modelName": "one", "modelPath": "/tmp/one"}, {"modelName": "one", "modelPath": "/tmp/two"}]
            )

    def test_empty_manifest_fails_closed(self):
        with self.assertRaisesRegex(TargetBlindGridError, "at least one"):
            validate_model_manifest([])

    def test_non_object_fails_closed(self):
        with self.assertRaisesRegex(TargetBlindGridError, "object"):
            validate_model_manifest(["bad"])


if __name__ == "__main__":
    unittest.main()
