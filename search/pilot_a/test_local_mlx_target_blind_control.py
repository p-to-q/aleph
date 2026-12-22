import unittest

from search.pilot_a.local_mlx_target_blind_control import (
    GENERIC_CANDIDATE_PROMPTS,
    TargetBlindControlError,
    validate_target_blind_prompts,
)


class LocalMlxTargetBlindControlTests(unittest.TestCase):
    TARGETS = ("42", "17", "red", "blue", "stop", "continue", "north", "south")

    def test_declared_candidates_are_target_blind(self):
        prompts = validate_target_blind_prompts(GENERIC_CANDIDATE_PROMPTS, self.TARGETS)
        self.assertEqual(len(prompts), 6)

    def test_target_leakage_fails_closed(self):
        with self.assertRaisesRegex(TargetBlindControlError, "target-visible"):
            validate_target_blind_prompts(
                ("Return 42 exactly",) + GENERIC_CANDIDATE_PROMPTS[1:], self.TARGETS,
            )

    def test_duplicate_prompt_fails_closed(self):
        with self.assertRaisesRegex(TargetBlindControlError, "six distinct"):
            validate_target_blind_prompts(
                (GENERIC_CANDIDATE_PROMPTS[0],) * 6, self.TARGETS,
            )


if __name__ == "__main__":
    unittest.main()
