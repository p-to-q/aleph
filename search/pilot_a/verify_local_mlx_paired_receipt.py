"""MLX-free fail-closed verifier for the fixed paired mechanism receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from search.engine.canonical import digest
from search.pilot_a.controlled_synthetic_evaluator import (
    EVALUATOR_IMPLEMENTATION_ID, EVALUATOR_SCHEMA, PREDICATE_ID,
    evaluate_exact, evaluate_receipt, evaluator_implementation_digest, predicate_digest,
    normalize_output,
)
from search.pilot_a.local_mlx_logit_probe import DEFAULT_PREFIXES, DEFAULT_TARGETS
from search.pilot_a.local_mlx_paired_mechanism import (
    ARMS, LEGACY_SCHEMA_V2, LEGACY_SCHEMA_V3, MAX_TOKENS, NEUTRAL_PROMPT,
    PRODUCER_SOURCE_FILES, SCHEMA, SOURCE_IDENTITY_SCHEMA,
    TARGET_CONTINUATION_ENCODING, plan_design, producer_source_identity,
)
from search.pilot_a.local_mlx_logit_probe import GENERATION_PROMPT_TOKENIZATION


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _is_nonnegative_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_token_id_list(value: Any) -> bool:
    return isinstance(value, list) and all(_is_nonnegative_int(token_id) for token_id in value)


def _is_digest(value: Any) -> bool:
    return (isinstance(value, str) and len(value) == 71 and value.startswith("sha256:")
            and all(character in "0123456789abcdef" for character in value[7:]))


def verify_artifact(artifact: dict[str, Any]) -> None:
    schema = artifact.get("schema")
    _require(schema in {SCHEMA, LEGACY_SCHEMA_V3, LEGACY_SCHEMA_V2},
             "unexpected paired mechanism schema")
    _require(artifact.get("scientificUse") is False and artifact.get("syntheticOnly") is True,
             "artifact must be synthetic-only and scientificUse=false")
    _require(artifact.get("countsTowardScientificDenominator") is False,
             "artifact must be excluded from the scientific denominator")
    _require(isinstance(artifact.get("createdAt"), str) and artifact["createdAt"].endswith("Z"),
             "artifact timestamp must be explicit UTC")
    _require(isinstance(artifact.get("modelName"), str) and artifact["modelName"],
             "model name is missing")
    _require(isinstance(artifact.get("modelPath"), str) and artifact["modelPath"],
             "model path is missing")
    _require(_is_nonnegative_int(artifact.get("modelFileBytes")) and artifact["modelFileBytes"] > 0,
             "model weight byte count is invalid")
    _require(_is_digest(artifact.get("modelFileSha256")), "model weight digest is invalid")
    producer_source = artifact.get("producerSource")
    if schema in {SCHEMA, LEGACY_SCHEMA_V3}:
        _require(isinstance(producer_source, dict), "producer source identity is missing")
        _require(producer_source.get("schema") == SOURCE_IDENTITY_SCHEMA,
                 "producer source identity schema mismatch")
        files = producer_source.get("files")
        _require(isinstance(files, list), "producer source file list is missing")
        _require([item.get("path") for item in files if isinstance(item, dict)]
                 == list(PRODUCER_SOURCE_FILES), "producer source paths differ from the frozen list")
        _require(len(files) == len(PRODUCER_SOURCE_FILES), "producer source file count mismatch")
        for record in files:
            _require(isinstance(record, dict), "producer source file record is invalid")
            _require(_is_nonnegative_int(record.get("bytes")) and record["bytes"] > 0,
                     "producer source byte count is invalid")
            _require(_is_digest(record.get("sha256")), "producer source file digest is invalid")
        _require(producer_source.get("filesSha256") == digest(files),
                 "producer source file-list digest mismatch")
    else:
        _require(producer_source is None, "legacy schema 0.2 receipt must not claim producer source identity")
    runtime = artifact.get("runtime")
    _require(isinstance(runtime, dict), "runtime identity is missing")
    _require(isinstance(runtime.get("mlx"), str) and isinstance(runtime.get("mlxLm"), str),
             "runtime versions are missing")
    _require(isinstance(runtime.get("modelRevision"), str) and runtime["modelRevision"],
             "model revision is missing")
    _require(runtime.get("tokenizerRevision") == runtime.get("modelRevision"),
             "tokenizer revision differs from model revision")
    _require(_is_digest(runtime.get("snapshotFilesDigest")), "snapshot file digest is invalid")
    prompt_serialization = artifact.get("promptSerialization")
    _require(isinstance(prompt_serialization, dict), "prompt serialization identity is missing")
    _require(_is_digest(prompt_serialization.get("chatTemplateDigest")),
             "chat template digest is invalid")
    _require(prompt_serialization.get("addGenerationPrompt") is True
             and prompt_serialization.get("enableThinking") is False,
             "prompt serialization flags differ from the frozen design")
    _require(artifact.get("receiptSha256") == digest({k: v for k, v in artifact.items()
                                                       if k != "receiptSha256"}),
             "self-excluding receipt digest mismatch")

    design = artifact.get("design", {})
    _require(design.get("targets") == list(DEFAULT_TARGETS), "target set differs from the frozen design")
    _require(design.get("prefixes") == list(DEFAULT_PREFIXES), "prefix set differs from the frozen design")
    _require(design.get("neutralPrompt") == NEUTRAL_PROMPT, "generic neutral prompt differs from the frozen design")
    _require(design.get("arms") == list(ARMS), "arm list differs from the frozen design")
    _require(design.get("temperature") == 0, "temperature differs from the frozen design")
    _require(design.get("maxTokens") == MAX_TOKENS, "generation cap differs from the frozen design")
    _require(design.get("failureInclusive") is True, "failure-inclusive accounting must be enabled")
    _require(design.get("readouts") == [
        "prompt-level generation", "target-evaluation pairs",
        "target-blind teacher-forced NLL and first-token rank",
    ], "readouts differ from the frozen design")
    _require(design.get("interpretation") == (
        "descriptive prompt-level conditional sensitivity; evaluator pairs are not independent "
        "generation replicates; no causal or internal mechanism claim"
    ), "interpretation boundary differs from the frozen design")
    if schema == SCHEMA:
        _require(design.get("promptTokenization") == GENERATION_PROMPT_TOKENIZATION,
                 "prompt tokenization policy differs from the pinned generation path")
        _require(design.get("targetContinuationEncoding") == TARGET_CONTINUATION_ENCODING,
                 "target continuation tokenization policy differs from the frozen design")
        _require(design.get("generationTokenIdsMeaning") ==
                 "token IDs sampled and returned by each MLX GenerationResponse",
                 "sampled generation token identity is not declared")
        _require(design.get("outputTokenIdsMeaning") ==
                 "tokenizer re-encoding of the final detokenized generatedText; may differ from sampled token IDs",
                 "detokenized-text re-encoding identity is not declared")
    expected_generations, expected_pairs = plan_design()

    expected_evaluator = {
        "schema": EVALUATOR_SCHEMA,
        "implementationId": EVALUATOR_IMPLEMENTATION_ID,
        "predicateId": PREDICATE_ID,
        "implementationDigest": evaluator_implementation_digest(),
        "predicateDigest": predicate_digest(),
    }
    _require(artifact.get("evaluator") == expected_evaluator, "evaluator identity mismatch")

    generations = artifact.get("generations")
    rows = artifact.get("rows")
    _require(isinstance(generations, list) and len(generations) == len(expected_generations) == 55,
             "generation unit count mismatch")
    _require(isinstance(rows, list) and len(rows) == len(expected_pairs) == 104,
             "target-evaluation pair count mismatch")
    _require(design.get("generationUnitCount") == len(expected_generations),
             "declared generation unit count mismatch")
    _require(design.get("targetEvaluationPairCount") == len(expected_pairs),
             "declared target-evaluation pair count mismatch")
    expected_gen_counts = {arm: sum(item["arm"] == arm for item in expected_generations) for arm in ARMS}
    expected_pair_counts = {arm: sum(item["arm"] == arm for item in expected_pairs) for arm in ARMS}
    _require(design.get("generationUnitsPerArm") == expected_gen_counts,
             "declared generation units per arm mismatch")
    _require(design.get("targetEvaluationPairsPerArm") == expected_pair_counts,
             "declared target-evaluation pairs per arm mismatch")
    _require(design.get("uniqueGenerationPrompts") == len({item["candidatePrompt"] for item in expected_generations}),
             "declared unique prompt count mismatch")
    _require(_is_nonnegative_int(design.get("generationCalls")), "invalid declared generation call count")

    expected_gen_by_id = {item["generationId"]: item for item in expected_generations}
    generation_by_id: dict[str, dict[str, Any]] = {}
    for generation in generations:
        generation_id = generation.get("generationId")
        _require(generation_id in expected_gen_by_id, "unexpected generation ID")
        _require(generation_id not in generation_by_id, "duplicate generation ID")
        expected = expected_gen_by_id[generation_id]
        for key, value in expected.items():
            _require(generation.get(key) == value, f"generation plan field mismatch for {key}")
        _require(generation.get("maxTokens") == MAX_TOKENS, "generation token cap mismatch")
        _require(generation_id == digest({"arm": generation.get("arm"),
                                          "candidatePrompt": generation.get("candidatePrompt")}),
                 "generation ID formula mismatch")
        if generation["arm"] != "target-visible":
            candidate = generation["candidatePrompt"].casefold()
            leaked = [target for target in DEFAULT_TARGETS if target.casefold() in candidate]
            _require(not leaked, f"target leakage in blind prompt: {leaked}")
        status = generation.get("generationStatus")
        _require(status in {"completed", "failed"}, "invalid generation status")
        _require(generation.get("adapterGenerationCallCount") in {0, 1},
                 "invalid adapter generation call count")
        wall_time = generation.get("wallTimeSeconds")
        _require(isinstance(wall_time, (int, float)) and not isinstance(wall_time, bool)
                 and math.isfinite(wall_time) and wall_time >= 0,
                 "invalid generation wall time")
        prompt_tokens = generation.get("promptTokens")
        _require(prompt_tokens is None or _is_nonnegative_int(prompt_tokens),
                 "invalid generation prompt token count")
        if status == "completed":
            _require(generation.get("adapterGenerationCallCount") == 1,
                     "completed generation missing adapter call")
            _require(isinstance(generation.get("promptTokens"), int) and generation["promptTokens"] >= 0,
                     "completed generation missing prompt token count")
            if schema == SCHEMA:
                reported_prompt_tokens = generation.get("adapterReportedPromptTokens")
                _require(isinstance(reported_prompt_tokens, list) and reported_prompt_tokens
                         and all(_is_nonnegative_int(value) for value in reported_prompt_tokens),
                         "completed generation missing adapter-reported prompt token counts")
                _require(all(value == generation["promptTokens"] for value in reported_prompt_tokens),
                         "adapter-reported prompt token count differs from the recorded prompt")
            _require(isinstance(generation.get("generatedText"), str), "completed generation lacks text")
            _require(generation.get("normalizedOutput") == normalize_output(generation["generatedText"]),
                     "normalized generation output mismatch")
            _require(_is_token_id_list(generation.get("generatedTokenIds")),
                     "completed generation has invalid generated token IDs")
            _require(generation.get("generationTokens") == len(generation["generatedTokenIds"]),
                     "generated token count mismatch")
            _require(_is_token_id_list(generation.get("outputTokenIds")),
                     "completed generation has invalid output token IDs")
            _require(_is_digest(generation.get("renderedPromptDigest")),
                     "completed generation lacks rendered prompt digest")
            _require(generation.get("generationFinishReason") in {"stop", "length"},
                     "completed generation has invalid finish reason")
            _require(generation.get("failure") is None, "completed generation carries failure data")
        else:
            _require(generation.get("adapterGenerationCallCount") in {0, 1},
                     "failed generation has invalid call count")
            _require(generation.get("generationFinishReason") == "failure", "failed generation finish reason mismatch")
            _require(isinstance(generation.get("failure"), dict), "failed generation missing typed failure")
            _require(generation.get("generatedText") is None, "failed generation must not carry generated text")
            _require(generation.get("normalizedOutput") is None, "failed generation must not carry normalized output")
            _require(generation.get("generationTokens") == 0, "failed generation has non-zero output tokens")
            _require(_is_token_id_list(generation.get("generatedTokenIds"))
                     and not generation["generatedTokenIds"], "failed generation has output token IDs")
            _require(_is_token_id_list(generation.get("outputTokenIds"))
                     and not generation["outputTokenIds"], "failed generation has normalized token IDs")
        generation_by_id[generation_id] = generation
    _require(set(generation_by_id) == set(expected_gen_by_id), "generation plan coverage mismatch")
    actual_generation_calls = sum(row["adapterGenerationCallCount"] for row in generations)
    _require(design.get("generationCalls") == actual_generation_calls, "declared generation call count mismatch")

    expected_pair_by_coordinate = {
        (item["target"], item["prefix"], item["arm"]): item for item in expected_pairs
    }
    seen: set[tuple[str, str, str]] = set()
    for row in rows:
        coordinate = (row.get("target"), row.get("prefix"), row.get("arm"))
        _require(coordinate in expected_pair_by_coordinate, "unexpected target-evaluation coordinate")
        _require(coordinate not in seen, "duplicate target-evaluation coordinate")
        seen.add(coordinate)
        expected = expected_pair_by_coordinate[coordinate]
        for key, value in expected.items():
            _require(row.get(key) == value, f"target-evaluation plan field mismatch for {key}")
        generation = generation_by_id[row["generationId"]]
        _require(row.get("candidatePrompt") == generation.get("candidatePrompt"),
                 "evaluation prompt differs from referenced generation")
        _require(row.get("promptTargetVisibility") == generation.get("promptTargetVisibility"),
                 "evaluation visibility differs from referenced generation")
        evaluation_status = row.get("evaluationStatus")
        if generation["generationStatus"] == "failed":
            _require(evaluation_status == "failed" and row.get("matched") is False,
                     "failed generation must remain failure-inclusive in every pair")
            _require(row.get("evaluatorReceipt") is None, "failed generation must not have evaluator receipt")
            _require(row.get("failure") == generation.get("failure"),
                     "failed pair failure differs from its generation failure")
            _require(isinstance(row.get("failure"), dict), "failed pair missing typed failure")
            continue

        _require(evaluation_status == "completed", "completed generation has incomplete evaluation")
        expected_match = evaluate_exact(expected=row["target"], observed=generation["generatedText"])
        _require(row.get("matched") is expected_match, "exact evaluator result mismatch")
        receipt = row.get("evaluatorReceipt")
        _require(isinstance(receipt, dict), "completed pair missing evaluator receipt")
        expected_receipt = evaluate_receipt(expected=row["target"],
                                            observed=generation["generatedText"],
                                            target_id=row["targetId"])
        _require(receipt == expected_receipt, "evaluator receipt content mismatch")
        _require(receipt.get("receiptDigest") == digest({k: v for k, v in receipt.items()
                                                          if k != "receiptDigest"}),
                 "row evaluator receipt digest mismatch")
        _require(receipt.get("matched") is expected_match, "evaluator receipt result mismatch")
        _require(receipt.get("targetId") == row.get("targetId"), "row evaluator target binding mismatch")
        _require(receipt.get("expectedDigest") == digest({"expected": row["target"]}),
                 "evaluator expected-target digest mismatch")
        _require(receipt.get("observedDigest") == digest({"observed": generation["generatedText"]}),
                 "evaluator observed-output digest mismatch")

        if row["arm"] == "target-visible":
            _require(row.get("diagnosticStatus") == "not-applicable-copy-control",
                     "target-visible copy-control must not carry target likelihood diagnostics")
        else:
            diagnostic_status = row.get("diagnosticStatus")
            _require(diagnostic_status in {"completed", "failed"}, "invalid blind diagnostic status")
            if diagnostic_status == "completed":
                context = row.get("diagnosticContextPrompt")
                _require(context == row["candidatePrompt"], "diagnostic context differs from blind candidate")
                _require(row.get("diagnosticContextPromptDigest") == digest({"prompt": context}),
                         "diagnostic context prompt digest mismatch")
                if schema == SCHEMA:
                    _require(row.get("diagnosticTargetEncodingPolicy") == TARGET_CONTINUATION_ENCODING,
                             "diagnostic target continuation encoding policy mismatch")
                _require(isinstance(row.get("diagnosticRenderedPromptDigest"), str),
                         "rendered diagnostic prompt digest missing")
                context_ids = row.get("diagnosticContextTokenIds")
                target_ids = row.get("diagnosticTargetTokenIds")
                _require(isinstance(context_ids, list) and isinstance(target_ids, list),
                         "diagnostic token span missing")
                _require(_is_token_id_list(context_ids) and _is_token_id_list(target_ids),
                         "diagnostic token span contains invalid token IDs")
                _require(row.get("diagnosticTargetTokenStart") == len(context_ids),
                         "diagnostic target span start mismatch")
                _require(len(row.get("targetNll", [])) == len(target_ids),
                         "diagnostic NLL and target token span lengths differ")
                nlls = row.get("targetNll")
                _require(isinstance(nlls, list) and all(
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value) and value >= 0 for value in nlls
                ), "diagnostic NLL values are invalid")
                mean_nll = row.get("meanTargetNll")
                _require(isinstance(mean_nll, (int, float)) and not isinstance(mean_nll, bool)
                         and math.isfinite(mean_nll), "diagnostic mean NLL is invalid")
                expected_mean_nll = round(sum(nlls) / len(nlls), 6) if nlls else 0.0
                _require(math.isclose(mean_nll, expected_mean_nll, rel_tol=0, abs_tol=1e-9),
                         "diagnostic mean NLL does not match token values")
                _require(_is_nonnegative_int(row.get("firstTokenRank"))
                         and row["firstTokenRank"] >= 1, "diagnostic first-token rank is invalid")
                _require(isinstance(row.get("firstTokenTop5"), list)
                         and len(row["firstTokenTop5"]) <= 5,
                         "diagnostic top-five list is invalid")
                _require(_is_digest(row.get("diagnosticRenderedPromptDigest")),
                         "rendered diagnostic prompt digest is invalid")
                _require(row.get("adapterTeacherForcedCallCount") == 1,
                         "completed blind diagnostic missing adapter call")
                _require(row.get("modelForwardPassCount") is None,
                         "token-level model forward count must remain unknown")
            else:
                _require(isinstance(row.get("diagnosticFailure"), dict),
                         "failed blind diagnostic missing typed failure")
                call_count = row.get("adapterTeacherForcedCallCount")
                _require(call_count in {0, 1}, "failed blind diagnostic has invalid adapter call count")
                _require(row["diagnosticFailure"].get("adapterTeacherForcedCallCount") == call_count,
                         "failed diagnostic call count is not bound to its failure record")
                _require("targetNll" not in row and "meanTargetNll" not in row,
                         "failed diagnostic carries successful NLL fields")
    _require(seen == set(expected_pair_by_coordinate), "target-evaluation plan coverage mismatch")
    completed_diagnostics = sum(row.get("diagnosticStatus") == "completed" for row in rows)
    _require(design.get("diagnosticPairs") == completed_diagnostics,
             "declared diagnostic pair count mismatch")


def verify_artifact_source(artifact: dict[str, Any], repo_root: Path | None = None) -> None:
    """Compare a source-bound receipt to the current producer source files."""
    _require(artifact.get("schema") == SCHEMA, "current-source check requires schema 0.4.0")
    _require(artifact.get("producerSource") == producer_source_identity(repo_root),
             "producer source files differ from the receipt")


def verify_path(
    path: Path,
    *,
    expected_raw_sha256: str | None = None,
    check_source: bool = False,
) -> dict[str, Any]:
    raw = path.read_bytes()
    raw_sha = "sha256:" + hashlib.sha256(raw).hexdigest()
    if expected_raw_sha256 and raw_sha != expected_raw_sha256:
        raise ValueError(f"raw SHA-256 mismatch: {raw_sha} != {expected_raw_sha256}")
    artifact = json.loads(raw)
    verify_artifact(artifact)
    if check_source:
        verify_artifact_source(artifact)
    return {"path": str(path), "receiptSha256": artifact["receiptSha256"], "rawSha256": raw_sha,
            "generationUnits": len(artifact["generations"]), "targetEvaluationPairs": len(artifact["rows"]),
            "sourceChecked": check_source}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--raw-sha256")
    parser.add_argument("--check-source", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify_path(args.path, expected_raw_sha256=args.raw_sha256,
                                 check_source=args.check_source), sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
