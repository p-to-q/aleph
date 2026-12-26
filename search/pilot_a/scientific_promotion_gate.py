"""Read-only gate for promoting Pilot-A artifacts into a scientific run.

The gate is deliberately stricter than the public feasibility and renderer
contracts.  It does not run a model, evaluator, or replay and it never writes a
scientific row.  Instead it inspects the declarations needed before a scientific
denominator may be opened and returns typed, deterministic blocking reasons.

A public/synthetic fixture should therefore fail closed.  A future private
bundle can be promoted only after every identity and protocol boundary is
present and mutually bound.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from search.engine.canonical import canonicalize, digest, is_digest

from .archive_coverage import (
    ArchiveCoverageError,
    archive_coverage_from_canonical,
    validate_archive_coverage,
)
from .manifest import MANIFEST_SCHEMA_V2, PilotManifest, PilotManifestError, manifest_from_canonical
from .paired import PairedArchive, PairedArchiveError, paired_archive_from_canonical
from .structured_feasibility import StructuredFeasibilityError, structured_feasibility_from_canonical

PROMOTION_GATE_SCHEMA = "aleph-pilot-a-scientific-promotion-gate/0.1.0"
PROMOTION_RESULT_SCHEMA = "aleph-pilot-a-scientific-promotion-result/0.1.0"

BLOCK_REASON_CODES = (
    "missing_manifest",
    "invalid_manifest",
    "missing_bundle",
    "invalid_bundle",
    "scientific_use_false",
    "missing_private_material",
    "invalid_private_material",
    "missing_evaluator_protocol",
    "invalid_evaluator_protocol",
    "missing_candidate_freeze",
    "invalid_candidate_freeze",
    "missing_confirmation_sample_set",
    "invalid_confirmation_sample_set",
    "missing_randomness_identity",
    "invalid_randomness_identity",
    "missing_visibility_mapping",
    "invalid_visibility_mapping",
    "missing_renderer",
    "invalid_renderer",
    "missing_archive",
    "invalid_archive",
    "archive_manifest_mismatch",
    "missing_archive_coverage",
    "invalid_archive_coverage",
    "archive_coverage_incomplete",
    "missing_replay_boundary",
    "invalid_replay_boundary",
    "digest_binding_missing",
)


class ScientificPromotionGateError(ValueError):
    """Raised for malformed gate inputs, never for an ordinary blocked result."""


@dataclass(frozen=True)
class PromotionBlock:
    """One typed reason why scientific promotion is blocked."""

    code: str
    path: str
    detail: str

    def __post_init__(self) -> None:
        if self.code not in BLOCK_REASON_CODES:
            raise ScientificPromotionGateError(f"unknown promotion block code: {self.code!r}")
        if not self.path or not self.detail:
            raise ScientificPromotionGateError("promotion block path/detail must be non-empty")

    def to_canonical(self) -> dict[str, str]:
        return {"code": self.code, "path": self.path, "detail": self.detail}


@dataclass(frozen=True)
class ScientificPromotionResult:
    """Fail-closed result. ``eligible`` is true only when no blocks exist."""

    eligible: bool
    blocks: tuple[PromotionBlock, ...]
    checked: tuple[str, ...]
    artifact_digest: str

    def __post_init__(self) -> None:
        if self.eligible != (not self.blocks):
            raise ScientificPromotionGateError("eligible must agree with promotion blocks")
        if not is_digest(self.artifact_digest):
            raise ScientificPromotionGateError("artifact_digest must be a sha256 digest")

    @property
    def blocked(self) -> bool:
        return not self.eligible

    def to_canonical(self) -> dict[str, Any]:
        return canonicalize(
            {
                "schema": PROMOTION_RESULT_SCHEMA,
                "eligible": self.eligible,
                "status": "eligible" if self.eligible else "blocked",
                "blocks": [block.to_canonical() for block in self.blocks],
                "checked": list(self.checked),
                "artifactDigest": self.artifact_digest,
            }
        )


@dataclass(frozen=True)
class PromotionGateInput:
    """Declarations inspected by :func:`check_scientific_promotion_gate`.

    All fields are mappings from canonical artifacts.  ``None`` means the
    artifact was not supplied.  The checker treats every omission as a typed
    block rather than manufacturing a default or opening a denominator.
    """

    manifest: Mapping[str, Any] | None = None
    bundle: Mapping[str, Any] | None = None
    renderer: Mapping[str, Any] | None = None
    archive: Mapping[str, Any] | None = None
    coverage: Mapping[str, Any] | None = None
    replay: Mapping[str, Any] | None = None
    private_material: Mapping[str, Any] | None = None
    evaluator_protocol: Mapping[str, Any] | None = None
    candidate_freeze: Mapping[str, Any] | None = None
    confirmation_sample_set: Mapping[str, Any] | None = None
    randomness: Mapping[str, Any] | None = None
    visibility_mapping: Mapping[str, Any] | None = None


def _required_digest(value: Mapping[str, Any], key: str) -> bool:
    return isinstance(value.get(key), str) and is_digest(value[key])


def _self_digest_matches(value: Mapping[str, Any], key: str) -> bool:
    if not _required_digest(value, key):
        return False
    payload = dict(value)
    declared = payload.pop(key)
    return digest(payload) == declared


def _block(blocks: list[PromotionBlock], code: str, path: str, detail: str) -> None:
    blocks.append(PromotionBlock(code, path, detail))


def _check_presence_and_digest(
    value: Mapping[str, Any] | None,
    *,
    blocks: list[PromotionBlock],
    missing_code: str,
    invalid_code: str,
    path: str,
    digest_key: str,
) -> bool:
    if value is None:
        _block(blocks, missing_code, path, "required artifact was not supplied")
        return False
    if not _required_digest(value, digest_key):
        _block(blocks, invalid_code, f"{path}.{digest_key}", "expected a sha256 digest")
        return False
    return True


def check_scientific_promotion_gate(
    evidence: PromotionGateInput | None = None,
    **kwargs: Mapping[str, Any] | None,
) -> ScientificPromotionResult:
    """Inspect promotion declarations without running models or evaluators.

    ``kwargs`` is accepted for ergonomic call sites and is merged into a
    ``PromotionGateInput``.  Unknown keyword names are rejected so a misspelled
    boundary cannot silently pass as an omitted artifact.
    """

    if evidence is not None and kwargs:
        raise ScientificPromotionGateError("pass either evidence or keyword artifacts, not both")
    if evidence is None:
        try:
            evidence = PromotionGateInput(**kwargs)
        except TypeError as exc:
            raise ScientificPromotionGateError(str(exc)) from exc
    if not isinstance(evidence, PromotionGateInput):
        raise ScientificPromotionGateError("evidence must be a PromotionGateInput")

    blocks: list[PromotionBlock] = []
    checked: list[str] = []
    manifest: PilotManifest | None = None
    archive: PairedArchive | None = None
    coverage = None
    scientific_bundle = isinstance(evidence.bundle, Mapping) and evidence.bundle.get("scientificUse") is True

    if evidence.manifest is None:
        _block(blocks, "missing_manifest", "manifest", "manifest declaration is required")
    else:
        checked.append("manifest")
        try:
            manifest = manifest_from_canonical(evidence.manifest)
        except (PilotManifestError, TypeError, ValueError) as exc:
            _block(blocks, "invalid_manifest", "manifest", str(exc))

    if evidence.bundle is None:
        _block(blocks, "missing_bundle", "bundle", "scientific target bundle is required")
    else:
        checked.append("bundle")
        if not isinstance(evidence.bundle, Mapping):
            _block(blocks, "invalid_bundle", "bundle", "expected a mapping")
        elif evidence.bundle.get("scientificUse") is True:
            required = ("schema", "bundleId", "version", "scientificUse", "bundleDigest", "targetSetDigest", "records")
            missing = [key for key in required if key not in evidence.bundle]
            if missing:
                _block(blocks, "invalid_bundle", "bundle", "missing field(s): " + ", ".join(missing))
            elif not _self_digest_matches(evidence.bundle, "bundleDigest"):
                _block(blocks, "digest_binding_missing", "bundle.bundleDigest", "bundle digest does not bind canonical bundle")
            elif not _required_digest(evidence.bundle, "targetSetDigest"):
                _block(blocks, "digest_binding_missing", "bundle.targetSetDigest", "expected a sha256 targetSetDigest")
        else:
            try:
                bundle = structured_feasibility_from_canonical(evidence.bundle)
                # The checked-in public fixture intentionally cannot be promoted.
                _block(
                    blocks,
                    "scientific_use_false",
                    "bundle.scientificUse",
                    "bundle is explicitly excluded from the scientific denominator",
                )
                if evidence.bundle.get("bundleDigest") != bundle.digest:
                    _block(blocks, "digest_binding_missing", "bundle.bundleDigest", "bundle digest does not bind parsed records")
            except (StructuredFeasibilityError, TypeError, ValueError) as exc:
                # Keep a specific scientificUse block for a synthetically supplied
                # false value even when the public parser rejects the artifact.
                if evidence.bundle.get("scientificUse") is False:
                    _block(
                        blocks,
                        "scientific_use_false",
                        "bundle.scientificUse",
                        "bundle is explicitly excluded from the scientific denominator",
                    )
                _block(blocks, "invalid_bundle", "bundle", str(exc))

    # A scientific bundle must use the manifest schema that carries the
    # independent target-set identity.  Historical 0.1 manifests remain
    # replayable, but they cannot open a new scientific denominator because a
    # targetSetId alone is not an integrity binding.
    if scientific_bundle and manifest is not None:
        if manifest.schema_version != MANIFEST_SCHEMA_V2:
            _block(
                blocks,
                "digest_binding_missing",
                "manifest.targetSetDigest",
                "scientific promotion requires manifest schema 0.2.0 with targetSetDigest",
            )
        elif isinstance(evidence.bundle, Mapping) and _required_digest(evidence.bundle, "targetSetDigest"):
            if manifest.target_set_digest != evidence.bundle["targetSetDigest"]:
                _block(
                    blocks,
                    "digest_binding_missing",
                    "manifest.targetSetDigest",
                    "manifest and scientific bundle bind different target-set digests",
                )

    # Private target material must be explicit and digest-bound.  Public
    # feasibility payloads never satisfy this check by construction.
    material: Mapping[str, Any] | None = None
    if evidence.private_material is None:
        _block(blocks, "missing_private_material", "privateMaterial", "private target payload is required")
    else:
        checked.append("privateMaterial")
        if not isinstance(evidence.private_material, Mapping):
            _block(
                blocks,
                "invalid_private_material",
                "privateMaterial",
                "visibility=private and materialDigest are required",
            )
        else:
            material = evidence.private_material
            if material.get("visibility") != "private" or not _required_digest(material, "materialDigest"):
                _block(
                    blocks,
                    "invalid_private_material",
                    "privateMaterial",
                    "visibility=private and materialDigest are required",
                )

    # A scientific evaluator must have a protocol identity and a digest of its
    # canonical declaration.  No protocol is inferred from a renderer predicate.
    protocol: Mapping[str, Any] | None = None
    if evidence.evaluator_protocol is None:
        _block(blocks, "missing_evaluator_protocol", "evaluatorProtocol", "evaluator protocol is required")
    else:
        checked.append("evaluatorProtocol")
        if not isinstance(evidence.evaluator_protocol, Mapping):
            _block(
                blocks,
                "invalid_evaluator_protocol",
                "evaluatorProtocol",
                "expected a mapping with evaluatorProtocolDigest",
            )
        else:
            protocol = evidence.evaluator_protocol
            if not _required_digest(protocol, "evaluatorProtocolDigest"):
                _block(
                    blocks,
                    "invalid_evaluator_protocol",
                    "evaluatorProtocol.evaluatorProtocolDigest",
                    "expected a sha256 evaluatorProtocolDigest",
                )

    # Candidate freeze, confirmation sample set, and randomness are separate
    # identities.  A shared study/manifest digest cannot stand in for them.
    for value, label, missing_code, invalid_code, digest_key in (
        (evidence.candidate_freeze, "candidateFreeze", "missing_candidate_freeze", "invalid_candidate_freeze", "candidateSetDigest"),
        (evidence.confirmation_sample_set, "confirmationSampleSet", "missing_confirmation_sample_set", "invalid_confirmation_sample_set", "sampleSetDigest"),
        (evidence.randomness, "randomness", "missing_randomness_identity", "invalid_randomness_identity", "randomnessDigest"),
        (evidence.visibility_mapping, "visibilityMapping", "missing_visibility_mapping", "invalid_visibility_mapping", "mappingDigest"),
    ):
        if value is None:
            _block(blocks, missing_code, label, "required pre-registered identity was not supplied")
        else:
            checked.append(label)
            if not isinstance(value, Mapping) or not _required_digest(value, digest_key):
                _block(blocks, invalid_code, f"{label}.{digest_key}", "expected a sha256 digest")

    if evidence.renderer is None:
        _block(blocks, "missing_renderer", "renderer", "renderer envelope or declaration is required")
    else:
        checked.append("renderer")
        renderer = evidence.renderer
        if not isinstance(renderer, Mapping):
            _block(blocks, "invalid_renderer", "renderer", "expected a mapping")
            renderer = {}
        if renderer.get("scientificUse") is not True:
            _block(
                blocks,
                "scientific_use_false",
                "renderer.scientificUse",
                "renderer is explicitly marked non-scientific",
            )
        required_renderer_digests = ("promptDigest", "bundleDigest", "targetDigest", "materialDigest", "evaluatorProtocolDigest")
        for key in required_renderer_digests:
            if key not in renderer or not _required_digest(renderer, key):
                _block(blocks, "digest_binding_missing", f"renderer.{key}", "expected a sha256 digest")

        # Renderer declarations are only useful when their identities agree
        # with the independently supplied artifacts.  Presence of a digest is
        # insufficient because an arbitrary digest can otherwise pass the gate.
        if isinstance(evidence.bundle, Mapping) and _required_digest(evidence.bundle, "bundleDigest") and _required_digest(renderer, "bundleDigest"):
            if renderer["bundleDigest"] != evidence.bundle["bundleDigest"]:
                _block(blocks, "digest_binding_missing", "renderer.bundleDigest", "renderer is bound to a different bundle")
        if material is not None and _required_digest(material, "materialDigest") and _required_digest(renderer, "materialDigest"):
            if renderer["materialDigest"] != material["materialDigest"]:
                _block(blocks, "digest_binding_missing", "renderer.materialDigest", "renderer is bound to different private material")
        if protocol is not None and _required_digest(protocol, "evaluatorProtocolDigest") and _required_digest(renderer, "evaluatorProtocolDigest"):
            if renderer["evaluatorProtocolDigest"] != protocol["evaluatorProtocolDigest"]:
                _block(blocks, "digest_binding_missing", "renderer.evaluatorProtocolDigest", "renderer is bound to a different evaluator protocol")
        # When the private material or bundle declares a target identity, bind
        # the renderer to it.  Older declarations may omit this optional field.
        for source, label in ((material, "privateMaterial"), (evidence.bundle if isinstance(evidence.bundle, Mapping) else None, "bundle")):
            if source is not None and _required_digest(source, "targetDigest") and _required_digest(renderer, "targetDigest"):
                if renderer["targetDigest"] != source["targetDigest"]:
                    _block(blocks, "digest_binding_missing", "renderer.targetDigest", f"renderer is bound to a different target than {label}")

    # Pre-registered identities are themselves canonical declarations.  A
    # digest field without recomputation would allow silent substitution.
    for value, label, digest_key, invalid_code in (
        (evidence.candidate_freeze, "candidateFreeze", "candidateSetDigest", "invalid_candidate_freeze"),
        (evidence.confirmation_sample_set, "confirmationSampleSet", "sampleSetDigest", "invalid_confirmation_sample_set"),
        (evidence.randomness, "randomness", "randomnessDigest", "invalid_randomness_identity"),
        (evidence.visibility_mapping, "visibilityMapping", "mappingDigest", "invalid_visibility_mapping"),
    ):
        if isinstance(value, Mapping) and _required_digest(value, digest_key) and not _self_digest_matches(value, digest_key):
            _block(blocks, invalid_code, f"{label}.{digest_key}", "digest does not bind canonical declaration")

    if evidence.archive is None:
        _block(blocks, "missing_archive", "archive", "paired archive is required")
    else:
        checked.append("archive")
        try:
            archive = paired_archive_from_canonical(evidence.archive, manifest=manifest)
            if manifest is not None and archive.manifest_digest != manifest.digest:
                _block(blocks, "archive_manifest_mismatch", "archive.manifestDigest", "archive is bound to a different manifest")
        except (PairedArchiveError, TypeError, ValueError) as exc:
            _block(blocks, "invalid_archive", "archive", str(exc))

    # A scientific bundle must carry an explicit denominator declaration.  The
    # readiness path may omit it because no scientific denominator is opened.
    # When supplied, coverage is parsed and checked against the same manifest
    # and archive that the gate already validated.
    if scientific_bundle and evidence.coverage is None:
        _block(
            blocks,
            "missing_archive_coverage",
            "coverage",
            "scientific promotion requires an explicit method/target/seed denominator",
        )
    elif evidence.coverage is not None:
        checked.append("coverage")
        try:
            coverage = archive_coverage_from_canonical(evidence.coverage)
        except ArchiveCoverageError as exc:
            _block(blocks, "invalid_archive_coverage", "coverage", str(exc))
        else:
            if manifest is not None and archive is not None:
                try:
                    validate_archive_coverage(archive, manifest, coverage)
                except ArchiveCoverageError as exc:
                    _block(blocks, "archive_coverage_incomplete", "coverage", str(exc))

    if evidence.replay is None:
        _block(blocks, "missing_replay_boundary", "replay", "archive replay identity is required")
    else:
        checked.append("replay")
        replay = evidence.replay
        if not isinstance(replay, Mapping):
            _block(blocks, "invalid_replay_boundary", "replay", "expected a mapping")
            replay = {}
        if not _required_digest(replay, "archiveDigest"):
            _block(blocks, "invalid_replay_boundary", "replay.archiveDigest", "expected a sha256 archiveDigest")
        elif archive is not None and replay.get("archiveDigest") != archive.digest:
            _block(blocks, "digest_binding_missing", "replay.archiveDigest", "replay does not bind the parsed archive")

    # The gate's evidence digest is itself deterministic and useful for an
    # audit trail.  It does not certify that source payloads or evaluator
    # judgments are correct.
    artifact_digest = digest(
        {
            "schema": PROMOTION_GATE_SCHEMA,
            "manifest": evidence.manifest,
            "bundle": evidence.bundle,
            "renderer": evidence.renderer,
            "archive": evidence.archive,
            "coverage": evidence.coverage,
            "replay": evidence.replay,
            "privateMaterial": evidence.private_material,
            "evaluatorProtocol": evidence.evaluator_protocol,
            "candidateFreeze": evidence.candidate_freeze,
            "confirmationSampleSet": evidence.confirmation_sample_set,
            "randomness": evidence.randomness,
            "visibilityMapping": evidence.visibility_mapping,
        }
    )
    return ScientificPromotionResult(
        eligible=not blocks,
        blocks=tuple(blocks),
        checked=tuple(checked),
        artifact_digest=artifact_digest,
    )


__all__ = [
    "BLOCK_REASON_CODES",
    "PROMOTION_GATE_SCHEMA",
    "PROMOTION_RESULT_SCHEMA",
    "PromotionBlock",
    "PromotionGateInput",
    "ScientificPromotionGateError",
    "ScientificPromotionResult",
    "check_scientific_promotion_gate",
]
