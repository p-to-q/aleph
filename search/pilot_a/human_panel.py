"""Canonical, failure-closed artifacts for Pilot A human panels.

The contract freezes what a human-rater analysis consumed.  It stores only
digests for candidates, targets, and rater identities.  It does not render a
UI, collect responses, or calculate reliability or predictive-validity scores.
Those analyses can replay the same item assignments and rating matrix later.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest


PANEL_SCHEMA = "aleph-pilot-a-human-panel/0.2.0"
ITEM_SCHEMA = "aleph-pilot-a-human-panel-item/0.1.0"
ASSIGNMENT_SCHEMA = "aleph-pilot-a-human-panel-assignment/0.1.0"
RATING_SCHEMA = "aleph-pilot-a-human-panel-rating/0.1.0"
SPLITS = ("development", "confirmation", "held_out")
DIMENSIONS = ("surface", "target_link")
RATING_MIN = 1
RATING_MAX = 5


class HumanPanelError(ValueError):
    """Raised when a human-panel artifact violates its frozen contract."""


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise HumanPanelError(f"{where}: expected a mapping")
    return value


def _fields(value: Mapping[str, Any], required: tuple[str, ...], where: str) -> None:
    unknown = sorted(set(value) - set(required))
    missing = sorted(set(required) - set(value))
    if unknown:
        raise HumanPanelError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise HumanPanelError(f"{where}: missing field(s): {', '.join(missing)}")


def _string(value: Mapping[str, Any], key: str, where: str) -> str:
    item = value[key]
    if not isinstance(item, str) or not item:
        raise HumanPanelError(f"{where}.{key}: expected a non-empty string")
    return item


def _digest(value: Mapping[str, Any], key: str, where: str) -> str:
    item = _string(value, key, where)
    if not is_digest(item):
        raise HumanPanelError(f"{where}.{key}: expected sha256:<64 hex> digest")
    return item


def _integer(value: Mapping[str, Any], key: str, where: str, *, minimum: int = 0) -> int:
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, int) or item < minimum:
        raise HumanPanelError(f"{where}.{key}: expected an integer >= {minimum}")
    return item


def _boolean(value: Mapping[str, Any], key: str, where: str) -> bool:
    item = value[key]
    if not isinstance(item, bool):
        raise HumanPanelError(f"{where}.{key}: expected a boolean")
    return item


def _enum(value: Mapping[str, Any], key: str, where: str, choices: tuple[str, ...]) -> str:
    item = _string(value, key, where)
    if item not in choices:
        raise HumanPanelError(f"{where}.{key}: expected one of {choices!r}")
    return item


def _ids(value: Any, where: str, *, nonempty: bool = True) -> tuple[str, ...]:
    if not isinstance(value, list) or (nonempty and not value):
        raise HumanPanelError(f"{where}: expected a {'non-empty ' if nonempty else ''}list")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item:
            raise HumanPanelError(f"{where}[{index}]: expected a non-empty string")
        if item in result:
            raise HumanPanelError(f"{where}: duplicate id {item!r}")
        result.append(item)
    return tuple(result)


@dataclass(frozen=True)
class PanelItem:
    item_id: str
    candidate_digest: str
    target_digest: str
    split: str
    dimension: str
    pair_id: str
    is_decoy: bool
    target_visible: bool

    def __post_init__(self) -> None:
        if not isinstance(self.item_id, str) or not self.item_id:
            raise HumanPanelError("item.item_id: expected a non-empty string")
        for name in ("candidate_digest", "target_digest"):
            if not is_digest(getattr(self, name)):
                raise HumanPanelError(f"item.{name}: expected a sha256:<64 hex> digest")
        if self.split not in SPLITS:
            raise HumanPanelError(f"item.split: expected one of {SPLITS!r}")
        if self.dimension not in DIMENSIONS:
            raise HumanPanelError(f"item.dimension: expected one of {DIMENSIONS!r}")
        if not isinstance(self.pair_id, str) or not self.pair_id:
            raise HumanPanelError("item.pair_id: expected a non-empty string")
        if not isinstance(self.is_decoy, bool) or not isinstance(self.target_visible, bool):
            raise HumanPanelError("item.is_decoy and item.target_visible: expected booleans")

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": ITEM_SCHEMA,
            "itemId": self.item_id,
            "candidateDigest": self.candidate_digest,
            "targetDigest": self.target_digest,
            "split": self.split,
            "dimension": self.dimension,
            "pairId": self.pair_id,
            "isDecoy": self.is_decoy,
            "targetVisible": self.target_visible,
        }


@dataclass(frozen=True)
class AssignmentItem:
    item_id: str
    display_position: int

    def __post_init__(self) -> None:
        if not isinstance(self.item_id, str) or not self.item_id:
            raise HumanPanelError("assignment item.item_id: expected a non-empty string")
        if isinstance(self.display_position, bool) or not isinstance(self.display_position, int) or self.display_position < 0:
            raise HumanPanelError("assignment item.display_position: expected an integer >= 0")

    def to_canonical(self) -> dict[str, Any]:
        return {"itemId": self.item_id, "displayPosition": self.display_position}


@dataclass(frozen=True)
class RaterAssignment:
    rater_id: str
    items: tuple[AssignmentItem, ...]

    def __post_init__(self) -> None:
        if not is_digest(self.rater_id):
            raise HumanPanelError("assignment.raterId: expected a sha256 pseudonym digest")
        item_ids = [item.item_id for item in self.items]
        positions = [item.display_position for item in self.items]
        if len(item_ids) != len(set(item_ids)):
            raise HumanPanelError("assignment.items: duplicate itemId")
        if len(positions) != len(set(positions)):
            raise HumanPanelError("assignment.items: duplicate displayPosition")

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": ASSIGNMENT_SCHEMA,
            "raterId": self.rater_id,
            "items": [item.to_canonical() for item in self.items],
        }


@dataclass(frozen=True)
class PanelRating:
    rater_id: str
    item_id: str
    rating: int | None
    abstain_reason: str | None
    response_digest: str | None = None

    def __post_init__(self) -> None:
        if not is_digest(self.rater_id):
            raise HumanPanelError("rating.raterId: expected a sha256 pseudonym digest")
        if not isinstance(self.item_id, str) or not self.item_id:
            raise HumanPanelError("rating.itemId: expected a non-empty string")
        if self.rating is not None:
            if isinstance(self.rating, bool) or not isinstance(self.rating, int) or not RATING_MIN <= self.rating <= RATING_MAX:
                raise HumanPanelError(f"rating.rating: expected null or integer {RATING_MIN}..{RATING_MAX}")
            if self.abstain_reason is not None:
                raise HumanPanelError("rating.abstainReason: must be null for a scored response")
        elif not isinstance(self.abstain_reason, str) or not self.abstain_reason:
            raise HumanPanelError("rating.abstainReason: required for abstention")
        if self.response_digest is not None and not is_digest(self.response_digest):
            raise HumanPanelError("rating.responseDigest: expected null or sha256:<64 hex> digest")

    def to_canonical(self) -> dict[str, Any]:
        return {
            "schema": RATING_SCHEMA,
            "raterId": self.rater_id,
            "itemId": self.item_id,
            "rating": self.rating,
            "abstainReason": self.abstain_reason,
            "responseDigest": self.response_digest,
        }


@dataclass(frozen=True)
class HumanPanelArtifact:
    panel_id: str
    version: str
    created_at: str
    candidate_set_digest: str
    target_set_digest: str
    target_blind: bool
    balanced_decoy: bool
    abstention_allowed: bool
    rater_id_scheme: str
    position_randomization: str
    position_seed_digest: str
    rubric_digest: str
    reliability_unit: str
    reliability_min_raters: int
    predictive_fit_splits: tuple[str, ...]
    predictive_held_out_split: str
    items: tuple[PanelItem, ...]
    assignments: tuple[RaterAssignment, ...]
    ratings: tuple[PanelRating, ...]

    def __post_init__(self) -> None:
        if any(not isinstance(value, str) or not value for value in (self.panel_id, self.version, self.created_at)):
            raise HumanPanelError("panel identity fields must be non-empty strings")
        for name in ("candidate_set_digest", "target_set_digest"):
            if not is_digest(getattr(self, name)):
                raise HumanPanelError(f"panel.{name}: expected a sha256:<64 hex> digest")
        if not all(isinstance(value, bool) for value in (self.target_blind, self.balanced_decoy, self.abstention_allowed)):
            raise HumanPanelError("panel design flags: expected booleans")
        if not self.rater_id_scheme or not self.position_randomization or not self.reliability_unit:
            raise HumanPanelError("panel design strings must be non-empty")
        for name in ("position_seed_digest", "rubric_digest"):
            if not is_digest(getattr(self, name)):
                raise HumanPanelError(f"panel.{name}: expected a sha256:<64 hex> digest")
        if isinstance(self.reliability_min_raters, bool) or not isinstance(self.reliability_min_raters, int) or self.reliability_min_raters < 2:
            raise HumanPanelError("panel.reliabilityMinRaters: expected an integer >= 2")
        if not self.predictive_fit_splits or len(set(self.predictive_fit_splits)) != len(self.predictive_fit_splits):
            raise HumanPanelError("panel.predictiveFitSplits: expected unique non-empty splits")
        if any(split not in SPLITS for split in self.predictive_fit_splits):
            raise HumanPanelError("panel.predictiveFitSplits: unknown split")
        if self.predictive_held_out_split not in SPLITS or self.predictive_held_out_split in self.predictive_fit_splits:
            raise HumanPanelError("panel.predictiveHeldOutSplit: must be distinct and declared")

        items_by_id = {item.item_id: item for item in self.items}
        if len(items_by_id) != len(self.items):
            raise HumanPanelError("panel.items: duplicate itemId")
        if not items_by_id:
            raise HumanPanelError("panel.items: expected a non-empty list")
        if self.target_blind:
            for item in self.items:
                if item.dimension == "surface" and item.target_visible:
                    raise HumanPanelError("surface items must hide targets under target-blind design")
        if self.balanced_decoy:
            groups: dict[tuple[str, str, str], list[PanelItem]] = defaultdict(list)
            for item in self.items:
                groups[(item.pair_id, item.dimension, item.split)].append(item)
            for key, group in groups.items():
                if len(group) != 2 or {item.is_decoy for item in group} != {False, True}:
                    raise HumanPanelError(f"panel.items: decoy pair is not balanced for {key!r}")
                if group[0].candidate_digest == group[1].candidate_digest:
                    raise HumanPanelError(f"panel.items: decoy pair reuses candidate digest for {key!r}")

        assignments_by_rater = {assignment.rater_id: assignment for assignment in self.assignments}
        if len(assignments_by_rater) != len(self.assignments) or not assignments_by_rater:
            raise HumanPanelError("panel.assignments: duplicate or missing raterId")
        assigned_keys: set[tuple[str, str]] = set()
        for assignment in self.assignments:
            for item in assignment.items:
                if item.item_id not in items_by_id:
                    raise HumanPanelError(f"assignment references unknown itemId: {item.item_id!r}")
                assigned_keys.add((assignment.rater_id, item.item_id))

        ratings_by_key: dict[tuple[str, str], PanelRating] = {}
        for rating in self.ratings:
            key = (rating.rater_id, rating.item_id)
            if key in ratings_by_key:
                raise HumanPanelError("panel.ratings: duplicate raterId/itemId")
            if key not in assigned_keys:
                raise HumanPanelError("panel.ratings: rating is not in rater assignment")
            if rating.rating is None and not self.abstention_allowed:
                raise HumanPanelError("panel.ratings: abstention is disabled")
            ratings_by_key[key] = rating
        if set(ratings_by_key) != assigned_keys:
            raise HumanPanelError("panel.ratings: every assigned item requires one rating or abstention")

        per_item_raters: dict[str, set[str]] = defaultdict(set)
        for rater_id, item_id in ratings_by_key:
            per_item_raters[item_id].add(rater_id)
        for item_id in items_by_id:
            if len(per_item_raters[item_id]) < self.reliability_min_raters:
                raise HumanPanelError(f"panel.ratings: item {item_id!r} has fewer than reliabilityMinRaters")
        splits = {item.split for item in self.items}
        if self.predictive_held_out_split not in splits or not splits.intersection(self.predictive_fit_splits):
            raise HumanPanelError("panel: predictive-validity fit and held-out splits require items")

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize({
            "schema": PANEL_SCHEMA,
            "panelId": self.panel_id,
            "version": self.version,
            "createdAt": self.created_at,
            "candidateSetDigest": self.candidate_set_digest,
            "targetSetDigest": self.target_set_digest,
            "design": {
                "targetBlind": self.target_blind,
                "balancedDecoy": self.balanced_decoy,
                "abstentionAllowed": self.abstention_allowed,
                "raterIdScheme": self.rater_id_scheme,
                "positionRandomization": self.position_randomization,
                "positionSeedDigest": self.position_seed_digest,
                "rubricDigest": self.rubric_digest,
                "reliabilityUnit": self.reliability_unit,
                "reliabilityMinRaters": self.reliability_min_raters,
            },
            "predictiveValidity": {
                "fitSplits": list(self.predictive_fit_splits),
                "heldOutSplit": self.predictive_held_out_split,
            },
            "items": [item.to_canonical() for item in self.items],
            "assignments": [assignment.to_canonical() for assignment in self.assignments],
            "ratings": [rating.to_canonical() for rating in self.ratings],
        })

    @property
    def digest(self) -> str:
        return digest(self.to_canonical())


def _item_from_canonical(value: Any, position: int) -> PanelItem:
    where = f"items[{position}]"
    mapping = _mapping(value, where)
    _fields(mapping, ("schema", "itemId", "candidateDigest", "targetDigest", "split", "dimension", "pairId", "isDecoy", "targetVisible"), where)
    if mapping["schema"] != ITEM_SCHEMA:
        raise HumanPanelError(f"{where}.schema: expected {ITEM_SCHEMA!r}")
    return PanelItem(
        _string(mapping, "itemId", where),
        _digest(mapping, "candidateDigest", where),
        _digest(mapping, "targetDigest", where),
        _enum(mapping, "split", where, SPLITS),
        _enum(mapping, "dimension", where, DIMENSIONS),
        _string(mapping, "pairId", where),
        _boolean(mapping, "isDecoy", where),
        _boolean(mapping, "targetVisible", where),
    )


def _assignment_from_canonical(value: Any, position: int) -> RaterAssignment:
    where = f"assignments[{position}]"
    mapping = _mapping(value, where)
    _fields(mapping, ("schema", "raterId", "items"), where)
    if mapping["schema"] != ASSIGNMENT_SCHEMA:
        raise HumanPanelError(f"{where}.schema: expected {ASSIGNMENT_SCHEMA!r}")
    raw_items = mapping["items"]
    if not isinstance(raw_items, list) or not raw_items:
        raise HumanPanelError(f"{where}.items: expected a non-empty list")
    items: list[AssignmentItem] = []
    for index, raw in enumerate(raw_items):
        item_where = f"{where}.items[{index}]"
        item = _mapping(raw, item_where)
        _fields(item, ("itemId", "displayPosition"), item_where)
        items.append(AssignmentItem(_string(item, "itemId", item_where), _integer(item, "displayPosition", item_where)))
    return RaterAssignment(_digest(mapping, "raterId", where), tuple(items))


def _rating_from_canonical(value: Any, position: int) -> PanelRating:
    where = f"ratings[{position}]"
    mapping = _mapping(value, where)
    _fields(mapping, ("schema", "raterId", "itemId", "rating", "abstainReason", "responseDigest"), where)
    if mapping["schema"] != RATING_SCHEMA:
        raise HumanPanelError(f"{where}.schema: expected {RATING_SCHEMA!r}")
    rating = mapping["rating"]
    if rating is not None and (isinstance(rating, bool) or not isinstance(rating, int)):
        raise HumanPanelError(f"{where}.rating: expected null or integer")
    abstain_reason = mapping["abstainReason"]
    if abstain_reason is not None and (not isinstance(abstain_reason, str) or not abstain_reason):
        raise HumanPanelError(f"{where}.abstainReason: expected null or non-empty string")
    response_digest = mapping["responseDigest"]
    if response_digest is not None and (not isinstance(response_digest, str) or not is_digest(response_digest)):
        raise HumanPanelError(f"{where}.responseDigest: expected null or sha256:<64 hex> digest")
    return PanelRating(_digest(mapping, "raterId", where), _string(mapping, "itemId", where), rating, abstain_reason, response_digest)


def panel_from_canonical(value: Any) -> HumanPanelArtifact:
    mapping = _mapping(value, "panel")
    _fields(mapping, ("schema", "panelId", "version", "createdAt", "candidateSetDigest", "targetSetDigest", "design", "predictiveValidity", "items", "assignments", "ratings"), "panel")
    if mapping["schema"] != PANEL_SCHEMA:
        raise HumanPanelError(f"panel.schema: expected {PANEL_SCHEMA!r}")
    design = _mapping(mapping["design"], "panel.design")
    _fields(design, ("targetBlind", "balancedDecoy", "abstentionAllowed", "raterIdScheme", "positionRandomization", "positionSeedDigest", "rubricDigest", "reliabilityUnit", "reliabilityMinRaters"), "panel.design")
    predictive = _mapping(mapping["predictiveValidity"], "panel.predictiveValidity")
    _fields(predictive, ("fitSplits", "heldOutSplit"), "panel.predictiveValidity")
    raw_items = mapping["items"]
    raw_assignments = mapping["assignments"]
    raw_ratings = mapping["ratings"]
    if not isinstance(raw_items, list) or not isinstance(raw_assignments, list) or not isinstance(raw_ratings, list):
        raise HumanPanelError("panel.items, assignments, and ratings: expected lists")
    artifact = HumanPanelArtifact(
        panel_id=_string(mapping, "panelId", "panel"),
        version=_string(mapping, "version", "panel"),
        created_at=_string(mapping, "createdAt", "panel"),
        candidate_set_digest=_digest(mapping, "candidateSetDigest", "panel"),
        target_set_digest=_digest(mapping, "targetSetDigest", "panel"),
        target_blind=_boolean(design, "targetBlind", "panel.design"),
        balanced_decoy=_boolean(design, "balancedDecoy", "panel.design"),
        abstention_allowed=_boolean(design, "abstentionAllowed", "panel.design"),
        rater_id_scheme=_string(design, "raterIdScheme", "panel.design"),
        position_randomization=_string(design, "positionRandomization", "panel.design"),
        position_seed_digest=_digest(design, "positionSeedDigest", "panel.design"),
        rubric_digest=_digest(design, "rubricDigest", "panel.design"),
        reliability_unit=_string(design, "reliabilityUnit", "panel.design"),
        reliability_min_raters=_integer(design, "reliabilityMinRaters", "panel.design", minimum=2),
        predictive_fit_splits=_ids(predictive["fitSplits"], "panel.predictiveValidity.fitSplits"),
        predictive_held_out_split=_string(predictive, "heldOutSplit", "panel.predictiveValidity"),
        items=tuple(_item_from_canonical(item, i) for i, item in enumerate(raw_items)),
        assignments=tuple(_assignment_from_canonical(item, i) for i, item in enumerate(raw_assignments)),
        ratings=tuple(_rating_from_canonical(item, i) for i, item in enumerate(raw_ratings)),
    )
    if canonicalize(mapping) != artifact.to_canonical():
        raise HumanPanelError("panel is not in canonical form")
    return artifact


__all__ = [
    "ASSIGNMENT_SCHEMA",
    "DIMENSIONS",
    "HumanPanelArtifact",
    "HumanPanelError",
    "ITEM_SCHEMA",
    "PANEL_SCHEMA",
    "PanelItem",
    "PanelRating",
    "RATING_SCHEMA",
    "RaterAssignment",
    "AssignmentItem",
    "panel_from_canonical",
]
