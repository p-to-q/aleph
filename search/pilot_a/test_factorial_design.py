import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.factorial_design import (
    COORDINATE_MODES,
    CRITERION_FAMILIES,
    SOURCE_ROLES,
    FactorialDesign,
    FactorialDesignError,
    FactorialUnit,
    factorial_design_from_canonical,
)


def _design() -> FactorialDesign:
    target_digest = digest({"target": "fixture"})
    evaluator_digest = digest({"evaluator": "fixture"})
    units = []
    for role in SOURCE_ROLES:
        for mode in COORDINATE_MODES:
            for criterion in CRITERION_FAMILIES:
                units.append(FactorialUnit(
                    unit_id=f"u-{role}-{mode}-{criterion}",
                    tetrad_id="tetrad-0",
                    target_id=f"target-{role}",
                    target_digest=target_digest,
                    source_group="group-0",
                    source_role=role,
                    coordinate_mode=mode,
                    criterion_family=criterion,
                    split="development",
                    evaluator_protocol_digest=evaluator_digest,
                    copy_policy="copy_restricted",
                ))
    return FactorialDesign("fixture-design", "0.1.0", "development", False, tuple(units))


class FactorialDesignTests(unittest.TestCase):
    def test_complete_design_round_trips_and_is_non_scientific_fixture(self):
        design = _design()
        artifact = design.to_canonical()
        parsed = factorial_design_from_canonical(artifact)
        self.assertEqual(parsed.digest, design.digest)
        self.assertFalse(artifact["scientificUse"])
        self.assertEqual(len(artifact["units"]), 24)

    def test_missing_factor_cell_fails_closed(self):
        units = list(_design().units[:-1])
        with self.assertRaisesRegex(FactorialDesignError, "full 4x3x2"):
            FactorialDesign("fixture-design", "0.1.0", "development", False, tuple(units))

    def test_digest_and_canonical_form_are_bound(self):
        artifact = _design().to_canonical()
        bad = copy.deepcopy(artifact)
        bad["designDigest"] = digest({"tampered": True})
        with self.assertRaisesRegex(FactorialDesignError, "designDigest"):
            factorial_design_from_canonical(bad)

        bad = copy.deepcopy(artifact)
        bad["units"][0]["coordinateMode"] = "readable"
        bad["designDigest"] = digest({k: v for k, v in bad.items() if k != "designDigest"})
        with self.assertRaisesRegex(FactorialDesignError, "duplicate factorial cell"):
            factorial_design_from_canonical(bad)


if __name__ == "__main__":
    unittest.main()
