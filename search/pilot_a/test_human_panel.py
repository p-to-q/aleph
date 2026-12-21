import unittest

from search.engine.canonical import digest
from search.pilot_a.human_panel import (
    AssignmentItem,
    HumanPanelArtifact,
    HumanPanelError,
    PanelItem,
    PanelRating,
    RaterAssignment,
    panel_from_canonical,
)


def make_panel():
    target_a = digest({"target": "a"})
    target_b = digest({"target": "b"})
    items = (
        PanelItem("surface-real", digest({"candidate": "surface-real"}), target_a, "development", "surface", "surface-pair", False, False),
        PanelItem("surface-decoy", digest({"candidate": "surface-decoy"}), target_a, "development", "surface", "surface-pair", True, False),
        PanelItem("link-real", digest({"candidate": "link-real"}), target_b, "held_out", "target_link", "link-pair", False, True),
        PanelItem("link-decoy", digest({"candidate": "link-decoy"}), target_b, "held_out", "target_link", "link-pair", True, True),
    )
    rater_a = digest({"rater": "a"})
    rater_b = digest({"rater": "b"})
    assignments = (
        RaterAssignment(rater_a, tuple(AssignmentItem(item.item_id, i) for i, item in enumerate(items))),
        RaterAssignment(rater_b, tuple(AssignmentItem(item.item_id, i) for i, item in enumerate(reversed(items)))),
    )
    ratings = tuple(
        PanelRating(rater_id, item.item_id, 4 if not item.is_decoy else 2, None, digest({"rater": rater_id, "item": item.item_id}))
        for rater_id in (rater_a, rater_b)
        for item in items
    )
    return HumanPanelArtifact(
        panel_id="panel-v0",
        version="0.1.0",
        created_at="2026-12-22T00:00:00Z",
        candidate_set_digest=digest({"candidates": "v0"}),
        target_set_digest=digest({"targets": "v0"}),
        target_blind=True,
        balanced_decoy=True,
        abstention_allowed=True,
        rater_id_scheme="sha256-pseudonym-v1",
        position_randomization="per-rater-position-v1",
        position_seed_digest=digest({"positionSeed": "v0"}),
        rubric_digest=digest({"rubric": "surface-target-link-v0"}),
        reliability_unit="item-ordinal-rating",
        reliability_min_raters=2,
        predictive_fit_splits=("development",),
        predictive_held_out_split="held_out",
        items=items,
        assignments=assignments,
        ratings=ratings,
    )


class HumanPanelTests(unittest.TestCase):
    def test_round_trip_and_digest(self):
        panel = make_panel()
        rebuilt = panel_from_canonical(panel.to_canonical())
        self.assertEqual(rebuilt.digest, panel.digest)
        self.assertEqual(len(rebuilt.ratings), 8)

    def test_surface_items_must_hide_targets(self):
        panel = make_panel()
        bad = list(panel.items)
        bad[0] = PanelItem("surface-real", bad[0].candidate_digest, bad[0].target_digest, "development", "surface", "surface-pair", False, True)
        with self.assertRaisesRegex(HumanPanelError, "target-blind"):
            HumanPanelArtifact(**{**panel.__dict__, "items": tuple(bad)})

    def test_balanced_decoy_and_assignment_positions_are_frozen(self):
        panel = make_panel()
        bad_items = list(panel.items)
        bad_items[1] = PanelItem("surface-decoy", bad_items[1].candidate_digest, bad_items[1].target_digest, "development", "surface", "other-pair", True, False)
        with self.assertRaisesRegex(HumanPanelError, "balanced"):
            HumanPanelArtifact(**{**panel.__dict__, "items": tuple(bad_items)})
        with self.assertRaisesRegex(HumanPanelError, "displayPosition"):
            RaterAssignment(panel.assignments[0].rater_id, (AssignmentItem("surface-real", 0), AssignmentItem("surface-decoy", 0), AssignmentItem("link-real", 2), AssignmentItem("link-decoy", 3)))

    def test_abstention_requires_design_permission_and_reason(self):
        panel = make_panel()
        abstain = list(panel.ratings)
        abstain[0] = PanelRating(abstain[0].rater_id, abstain[0].item_id, None, "unclear")
        with self.assertRaisesRegex(HumanPanelError, "abstention is disabled"):
            HumanPanelArtifact(**{**panel.__dict__, "abstention_allowed": False, "ratings": tuple(abstain)})
        with self.assertRaisesRegex(HumanPanelError, "AbstainReason|abstainReason|abstention"):
            PanelRating(abstain[0].rater_id, abstain[0].item_id, None, None)

    def test_parser_rejects_unknown_field_and_raw_rater_id(self):
        value = make_panel().to_canonical()
        value["unexpected"] = True
        with self.assertRaisesRegex(HumanPanelError, "unknown field"):
            panel_from_canonical(value)
        value = make_panel().to_canonical()
        value["assignments"][0]["raterId"] = "alice"
        with self.assertRaises(HumanPanelError):
            panel_from_canonical(value)

    def test_v01_schema_is_rejected_after_required_design_digests(self):
        value = make_panel().to_canonical()
        value["schema"] = "aleph-pilot-a-human-panel/0.1.0"
        with self.assertRaisesRegex(HumanPanelError, "schema"):
            panel_from_canonical(value)


if __name__ == "__main__":
    unittest.main()
