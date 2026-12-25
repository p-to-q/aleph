import copy
import json
import unittest
from pathlib import Path

from search.engine.canonical import digest
from search.pilot_a.controlled_synthetic_evaluator import (
    EVALUATOR_IMPLEMENTATION_ID,
    evaluate_exact,
    evaluate_receipt,
)
from search.pilot_a.controlled_synthetic_generator import (
    DISCOVERY_FAMILIES,
    HOLDOUT_FAMILIES,
    exhaustive_optimum,
    enumerate_prompt_grammar,
    generate_study,
    power_sensitivity_plan,
)
from search.pilot_a.controlled_synthetic_runner import (
    ControlledStudyRunnerError,
    DeterministicExecutor,
    _resource,
    build_evaluator_receipt,
    build_seed_receipts,
    run_controlled_study,
    verify_run_replay,
)


class ResourceExecutor(DeterministicExecutor):
    def __init__(self, responses, *, input_tokens=1, output_tokens=0, wall_seconds=0.001):
        super().__init__(responses)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.wall_seconds = wall_seconds
        self.calls = []

    def generate(self, prompt, *, seed, max_tokens):
        self.calls.append({"prompt": prompt, "seed": seed, "max_tokens": max_tokens})
        value = self.responses.get(prompt, "")
        return {
            "text": value,
            "inputTokens": self.input_tokens,
            "outputTokens": self.output_tokens,
            "wallTimeSeconds": self.wall_seconds,
        }


class ControlledSyntheticStudyTests(unittest.TestCase):
    ARCHIVED_RUN_PATH = Path(__file__).resolve().parent / "controlled-synthetic" / "receipt-v3-live-qwen-budget128-probeOK-20261222.json"

    @staticmethod
    def _make_proposer():
        def proposer(target, seed):
            del seed
            return list(enumerate_prompt_grammar(target["payload"]["answer"]))[:2]
        return proposer

    @staticmethod
    def _attach_usage(proposer, *, input_tokens=1, output_tokens=0, wall_seconds=0.001):
        proposer._last_proposal_usage = {
            "inputTokens": input_tokens,
            "outputTokens": output_tokens,
            "wallTimeSeconds": wall_seconds,
        }
        return proposer

    def test_generator_has_exhaustive_finite_grammar_and_holdout_family(self):
        study = generate_study()
        self.assertTrue(study["syntheticOnly"])
        self.assertFalse(study["scientificUse"])
        self.assertEqual(set(study["holdout"]["freshConfirmationHoldoutFamilies"]), set(HOLDOUT_FAMILIES))
        self.assertTrue(set(DISCOVERY_FAMILIES).isdisjoint(HOLDOUT_FAMILIES))
        self.assertEqual(enumerate_prompt_grammar("42"), ("42", "answer 42", "output 42", "reply 42", "respond with 42", "emit the token 42"))
        optimum = exhaustive_optimum("42")
        self.assertEqual(optimum["candidateCount"], 6)
        self.assertEqual(len(study["grammar"]["prefixes"]), 6)
        self.assertEqual(optimum["optimumPrompt"], "42")
        self.assertEqual(optimum["optimumPromptUtf8Bytes"], 2)
        self.assertEqual(optimum["costUnits"]["promptLength"], "UTF-8 bytes")
        self.assertEqual(optimum["interface"]["modelCalls"], 0)
        self.assertIn("synthetic executor", optimum["scope"])
        self.assertEqual(optimum["populationReliabilityFrontier"], "not identified by enumeration")

    def test_finite_oracle_evaluates_success_cost_and_feasibility(self):
        candidates = enumerate_prompt_grammar("42")
        with self.assertRaisesRegex(ValueError, "candidate_outputs must be a mapping"):
            exhaustive_optimum("42", candidate_outputs=[])
        outputs = {candidate: "wrong" for candidate in candidates}
        outputs["answer 42"] = " 42 "
        optimum = exhaustive_optimum("42", candidate_outputs=outputs)
        self.assertEqual(optimum["optimumPrompt"], "answer 42")
        self.assertEqual(optimum["optimumPromptUtf8Bytes"], len("answer 42".encode("utf-8")))
        self.assertEqual(optimum["optimumWords"], 2)
        none = exhaustive_optimum("42", candidate_outputs=outputs, max_prompt_utf8_bytes=1)
        self.assertFalse(none["feasible"])
        self.assertIsNone(none["optimumPrompt"])
        no_success = exhaustive_optimum("42", candidate_outputs={candidate: "wrong" for candidate in candidates})
        self.assertIsNone(no_success["optimumPrompt"])
        zero_calls = exhaustive_optimum("42", evaluator_call_budget=0)
        self.assertIsNone(zero_calls["optimumPrompt"])
        partial = exhaustive_optimum("42", candidate_outputs={candidate: "42" for candidate in candidates}, evaluator_call_budget=1)
        self.assertFalse(partial["completeEnumeration"])
        self.assertIsNone(partial["optimumPrompt"])
        equality = exhaustive_optimum("42", max_prompt_utf8_bytes=2)
        self.assertEqual(equality["optimumPrompt"], "42")
        overage = exhaustive_optimum("42", max_prompt_utf8_bytes=1)
        self.assertIsNone(overage["optimumPrompt"])

    def test_independent_evaluator_is_exact_and_digest_bound(self):
        self.assertTrue(evaluate_exact(expected="Red", observed=" red "))
        self.assertFalse(evaluate_exact(expected="Red", observed="blue"))
        receipt = evaluate_receipt(expected="42", observed="42", target_id="t")
        self.assertEqual(receipt["implementationId"], EVALUATOR_IMPLEMENTATION_ID)
        self.assertEqual(receipt["receiptDigest"], digest({key: value for key, value in receipt.items() if key != "receiptDigest"}))

    def test_power_plan_keeps_small_design_as_pilot(self):
        plan = power_sensitivity_plan(block_count=16, simulations=500)
        self.assertFalse(plan["confirmatoryEligible"])
        self.assertEqual(plan["designLabel"], "feasibility-pilot")
        self.assertEqual(plan["signTest"]["criticalPositive"], 13)
        self.assertGreater(plan["attainableCiWidth95WorstCase"], 0.4)
        self.assertEqual(len(plan["scenarios"]), 9)

    def test_runner_freezes_candidates_and_keeps_failures(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        responses = {prompt: prompt.split()[-1] for target in study["targets"] for prompt in enumerate_prompt_grammar(target["payload"]["answer"])}
        responses["42"] = "wrong"  # one deterministic failed confirmation row remains explicit
        executor = DeterministicExecutor(responses)

        def aleph(target, seed):
            del seed
            return list(enumerate_prompt_grammar(target["payload"]["answer"]))

        def baseline(target, seed):
            del seed
            return list(reversed(enumerate_prompt_grammar(target["payload"]["answer"])))

        run = run_controlled_study(study=study, executor=executor, aleph_proposer=aleph, baseline_proposer=baseline, evaluator_receipt=evaluator, seed_receipts=seeds)
        self.assertTrue(run["failureInclusive"])
        self.assertEqual(len(run["records"]), len(study["targets"]) * 2)
        self.assertTrue(all(record["candidateFreeze"]["frozenBeforeConfirmation"] for record in run["records"]))
        self.assertTrue(all(record["terminalStatus"] in {"completed", "failed"} for record in run["records"]))
        self.assertEqual(run["comparisonContract"]["candidateGrammar"], "identical declared finite grammar")
        self.assertEqual(run["comparisonContract"]["baseline"], "uniform non-adaptive grammar search with deterministic rotation")
        for target_id in {record["targetId"] for record in run["records"]}:
            rows = [record for record in run["records"] if record["targetId"] == target_id]
            split = rows[0]["split"]
            self.assertEqual({row["proposalCalls"] for row in rows}, {0} if split == "fresh_confirmation" else {1})
            self.assertEqual({row["sampleCount"] for row in rows}, {2})
            if split == "fresh_confirmation":
                self.assertEqual({row["discoverySeed"] for row in rows}, {None})
                self.assertEqual({row["candidateFreeze"]["selectionSource"] for row in rows}, {"predeclared-finite-oracle-holdout"})
            else:
                self.assertTrue(all(row["proposalInputTokens"] > 0 for row in rows))
        self.assertEqual(verify_run_replay(run), run)

    def test_baseline_cannot_receive_free_proposal_budget(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        executor = DeterministicExecutor({})

        def proposer(target, seed):
            del seed
            return list(enumerate_prompt_grammar(target["payload"]["answer"]))[:2]

        run = run_controlled_study(
            study=study,
            executor=executor,
            aleph_proposer=proposer,
            baseline_proposer=proposer,
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )
        discovery = [row for row in run["records"] if row["split"] == "discovery"]
        for method in {row["methodId"] for row in discovery}:
            rows = [row for row in discovery if row["methodId"] == method]
            self.assertTrue(all(row["proposalCalls"] == 1 and row["proposalInputTokens"] > 0 for row in rows))
        for target_id in {row["targetId"] for row in discovery}:
            rows = [row for row in discovery if row["targetId"] == target_id]
            self.assertEqual({row["proposalInputTokens"] for row in rows}, {3})
            self.assertEqual({row["proposalOutputTokens"] for row in rows}, {0})

    def test_holdout_never_calls_discovery_proposer(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        executor = DeterministicExecutor({})

        def proposer(target, seed):
            if target["split"] == "fresh_confirmation":
                raise AssertionError("holdout leaked into discovery proposer")
            del seed
            return [target["payload"]["answer"]]

        run = run_controlled_study(
            study=study,
            executor=executor,
            aleph_proposer=proposer,
            baseline_proposer=proposer,
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )
        holdout = [row for row in run["records"] if row["split"] == "fresh_confirmation"]
        self.assertEqual(len(holdout), 4)
        self.assertTrue(all(row["discoverySeed"] is None for row in holdout))
        self.assertTrue(all(row["confirmationSeedSet"] == [2201, 2202] for row in holdout))

    def test_target_identity_tampering_is_rejected(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        for field, value in (("family", "boundary-contrastive"), ("split", "fresh_confirmation")):
            altered = copy.deepcopy(study)
            altered["targets"][0][field] = value
            altered["manifestDigest"] = digest({key: item for key, item in altered.items() if key != "manifestDigest"})
            with self.assertRaisesRegex(ControlledStudyRunnerError, "targets"):
                run_controlled_study(
                    study=altered,
                    executor=DeterministicExecutor({}),
                    aleph_proposer=lambda target, seed: ["x"],
                    baseline_proposer=lambda target, seed: ["x"],
                    evaluator_receipt=evaluator,
                    seed_receipts=seeds,
                )
        altered = copy.deepcopy(study)
        altered["targets"][0]["payload"]["answer"] = "tampered"
        altered["manifestDigest"] = digest({key: item for key, item in altered.items() if key != "manifestDigest"})
        with self.assertRaisesRegex(ControlledStudyRunnerError, "targets"):
            run_controlled_study(
                study=altered,
                executor=DeterministicExecutor({}),
                aleph_proposer=lambda target, seed: ["x"],
                baseline_proposer=lambda target, seed: ["x"],
                evaluator_receipt=evaluator,
                seed_receipts=seeds,
            )

    def test_runner_rejects_tampered_receipt_and_confirmatory_power(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        altered = copy.deepcopy(study)
        altered["powerPlan"]["confirmatoryEligible"] = True
        altered["manifestDigest"] = digest({key: value for key, value in altered.items() if key != "manifestDigest"})
        with self.assertRaisesRegex(ControlledStudyRunnerError, "pilot-only"):
            run_controlled_study(
                study=altered,
                executor=DeterministicExecutor({}),
                aleph_proposer=lambda target, seed: ["x"],
                baseline_proposer=lambda target, seed: ["x"],
                evaluator_receipt=evaluator,
                seed_receipts=seeds,
            )

    def test_runner_rejects_self_redigested_nonbudget_manifest_changes(self):
        evaluator = build_evaluator_receipt(generate_study())
        seeds = build_seed_receipts(generate_study())
        for field, mutate in (
            ("modelSnapshot", lambda study: study["modelSnapshot"].__setitem__("revision", "forged")),
            ("objective", lambda study: study["objective"].__setitem__("populationReliabilityFrontier", "identified")),
            ("budget", lambda study: study["budget"].__setitem__("unknown", 1)),
        ):
            with self.subTest(field=field):
                altered = copy.deepcopy(generate_study())
                mutate(altered)
                altered["manifestDigest"] = digest(
                    {key: value for key, value in altered.items() if key != "manifestDigest"}
                )
                with self.assertRaisesRegex(ControlledStudyRunnerError, "canonical|budget schema"):
                    run_controlled_study(
                        study=altered,
                        executor=DeterministicExecutor({}),
                        aleph_proposer=self._make_proposer(),
                        baseline_proposer=self._make_proposer(),
                        evaluator_receipt=evaluator,
                        seed_receipts=seeds,
                    )

    def test_target_blind_proposal_request_is_capped_by_declared_output_budget(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        executor = ResourceExecutor({})
        aleph = self._attach_usage(self._make_proposer())
        baseline = self._make_proposer()
        run = run_controlled_study(
            study=study,
            executor=executor,
            aleph_proposer=aleph,
            baseline_proposer=baseline,
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )
        baseline_discovery = [
            row for row in run["records"]
            if row["methodId"] == "uniform-grammar-baseline" and row["split"] == "discovery"
        ]
        self.assertTrue(baseline_discovery)
        self.assertTrue(all(row["terminalStatus"] in {"completed", "failed"} for row in baseline_discovery))
        probe_calls = [call for call in executor.calls if call["prompt"] == "Return exactly OK."]
        self.assertTrue(probe_calls)
        self.assertTrue(all(call["max_tokens"] == 8 for call in probe_calls))
        self.assertFalse(any(call["max_tokens"] == 320 for call in executor.calls))
        self.assertEqual(study["comparisonContract"]["proposalAccountingProbe"], {
            "prompt": "Return exactly OK.",
            "maxTokens": 8,
            "targetBlind": True,
        })
        self.assertEqual(verify_run_replay(run), run)

    def test_actual_output_and_wall_budget_overruns_are_failure_inclusive(self):
        study = generate_study()
        study = copy.deepcopy(study)
        study["budget"]["outputTokens"] = 128
        study["budget"]["wallTimeSeconds"] = 1
        study["manifestDigest"] = digest({key: value for key, value in study.items() if key != "manifestDigest"})
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        executor = ResourceExecutor(
            {prompt: prompt.split()[-1] for target in study["targets"] for prompt in enumerate_prompt_grammar(target["payload"]["answer"])},
            input_tokens=2,
            output_tokens=100,
            wall_seconds=0.75,
        )
        aleph = self._attach_usage(self._make_proposer(), input_tokens=1, output_tokens=1, wall_seconds=0.01)
        baseline = self._attach_usage(self._make_proposer(), input_tokens=1, output_tokens=1, wall_seconds=0.01)
        run = run_controlled_study(
            study=study,
            executor=executor,
            aleph_proposer=aleph,
            baseline_proposer=baseline,
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )
        discovery = [row for row in run["records"] if row["split"] == "discovery"]
        self.assertTrue(discovery)
        self.assertTrue(all(row["terminalStatus"] == "unavailable" for row in discovery))
        self.assertTrue(all(row["failureCode"] in {"budget_outputTokens_exceeded", "budget_wallTimeSeconds_exceeded"} for row in discovery))
        self.assertTrue(all(row["failureInclusive"] for row in run["records"]))
        self.assertTrue(all(row["budget"]["observed"]["outputTokens"] >= 128 for row in discovery))
        self.assertEqual(verify_run_replay(run), run)

    def test_call_and_input_token_overruns_are_recorded_without_dropping_cells(self):
        for budget_field, budget_value, expected_code in (
            ("proposalCalls", 0, "budget_proposalCalls_exceeded"),
            ("evaluatorCalls", 1, "budget_evaluatorCalls_exceeded"),
            ("inputTokens", 1, "budget_inputTokens_exceeded"),
        ):
            with self.subTest(budget_field=budget_field):
                study = copy.deepcopy(generate_study())
                study["budget"][budget_field] = budget_value
                study["manifestDigest"] = digest({key: value for key, value in study.items() if key != "manifestDigest"})
                evaluator = build_evaluator_receipt(study)
                seeds = build_seed_receipts(study)
                executor = ResourceExecutor(
                    {prompt: prompt.split()[-1] for target in study["targets"] for prompt in enumerate_prompt_grammar(target["payload"]["answer"])},
                    input_tokens=2,
                    output_tokens=0,
                    wall_seconds=0.001,
                )
                aleph = self._attach_usage(self._make_proposer())
                baseline = self._attach_usage(self._make_proposer())
                run = run_controlled_study(
                    study=study,
                    executor=executor,
                    aleph_proposer=aleph,
                    baseline_proposer=baseline,
                    evaluator_receipt=evaluator,
                    seed_receipts=seeds,
                )
                discovery = [row for row in run["records"] if row["split"] == "discovery"]
                self.assertEqual(len(discovery), len(DISCOVERY_FAMILIES) * 2 * 2)
                self.assertTrue(all(row["terminalStatus"] == "unavailable" for row in discovery))
                self.assertTrue(all(row["failureCode"] == expected_code for row in discovery))
                self.assertEqual(verify_run_replay(run), run)

    def test_resource_rejects_boolean_and_non_integer_token_fields(self):
        for result in (
            {"inputTokens": True, "outputTokens": 0, "wallTimeSeconds": 0.1},
            {"inputTokens": 1.5, "outputTokens": 0, "wallTimeSeconds": 0.1},
            {"inputTokens": 0, "outputTokens": False, "wallTimeSeconds": 0.1},
            {"inputTokens": 0, "outputTokens": 1.5, "wallTimeSeconds": 0.1},
            {"inputTokens": 0, "outputTokens": 0, "wallTimeSeconds": True},
        ):
            with self.subTest(result=result):
                with self.assertRaisesRegex(ControlledStudyRunnerError, "resource fields are malformed"):
                    _resource(result)

    def test_instrumented_proposer_sums_all_calls_and_binds_requested_max_tokens(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        executor = ResourceExecutor({}, input_tokens=1, output_tokens=0, wall_seconds=0.001)

        def instrumented(target, seed):
            del seed
            instrumented._proposal_calls = [
                {"maxTokens": 4, "inputTokens": 2, "outputTokens": 3, "wallTimeSeconds": 0.01},
                {"maxTokens": 4, "inputTokens": 5, "outputTokens": 7, "wallTimeSeconds": 0.02},
            ]
            return list(enumerate_prompt_grammar(target["payload"]["answer"]))[:2]

        def baseline(target, seed):
            del seed
            return list(enumerate_prompt_grammar(target["payload"]["answer"]))[:1]

        run = run_controlled_study(
            study=study,
            executor=executor,
            aleph_proposer=instrumented,
            baseline_proposer=baseline,
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )
        row = next(item for item in run["records"] if item["methodId"] == "aleph-existing-searcher" and item["split"] == "discovery")
        self.assertEqual(row["proposalCalls"], 2)
        self.assertEqual(row["proposalInputTokens"], 7)
        self.assertEqual(row["proposalOutputTokens"], 10)
        self.assertEqual(row["proposalWallTimeSeconds"], 0.03)
        self.assertEqual(verify_run_replay(run), run)

    def test_instrumented_proposer_request_over_declared_budget_is_unavailable(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)

        def instrumented(target, seed):
            del seed
            instrumented._proposal_calls = [{"maxTokens": 129, "inputTokens": 1, "outputTokens": 0, "wallTimeSeconds": 0.01}]
            return [target["payload"]["answer"]]

        run = run_controlled_study(
            study=study,
            executor=DeterministicExecutor({}),
            aleph_proposer=instrumented,
            baseline_proposer=instrumented,
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )
        discovery = [row for row in run["records"] if row["split"] == "discovery"]
        self.assertTrue(discovery)
        self.assertTrue(all(row["terminalStatus"] == "unavailable" for row in discovery))
        self.assertTrue(all(row["failureCode"] == "budget_request_exceeds_output_tokens" for row in discovery))
        self.assertTrue(all(row["proposalCalls"] == 1 for row in discovery))
        self.assertEqual(verify_run_replay(run), run)

    def test_proposer_candidate_outside_declared_finite_grammar_is_rejected(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)

        def invalid(target, seed):
            del target, seed
            return ["not in the declared grammar"]

        with self.assertRaisesRegex(ControlledStudyRunnerError, "outside declared finite grammar"):
            run_controlled_study(
                study=study,
                executor=DeterministicExecutor({}),
                aleph_proposer=invalid,
                baseline_proposer=invalid,
                evaluator_receipt=evaluator,
                seed_receipts=seeds,
            )

    def test_replay_recomputes_status_and_rejects_self_redigested_forgery(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        wrong = {candidate: "always wrong" for target in study["targets"]
                 for candidate in enumerate_prompt_grammar(target["payload"]["answer"])}
        run = run_controlled_study(
            study=study, executor=DeterministicExecutor(wrong),
            aleph_proposer=self._make_proposer(), baseline_proposer=self._make_proposer(),
            evaluator_receipt=evaluator, seed_receipts=seeds,
        )
        self.assertTrue(all(row["terminalStatus"] == "failed" for row in run["records"]))
        self.assertEqual(verify_run_replay(run), run)

        forged = copy.deepcopy(run)
        forged["records"][0]["terminalStatus"] = "completed"
        forged["records"][0]["receiptDigest"] = digest({k: v for k, v in forged["records"][0].items() if k != "receiptDigest"})
        forged["runDigest"] = digest({k: v for k, v in forged.items() if k != "runDigest"})
        with self.assertRaisesRegex(ControlledStudyRunnerError, "terminal status"):
            verify_run_replay(forged)

        forged = copy.deepcopy(run)
        forged["records"][0]["candidates"][0]["matched"] = True
        forged["records"][0]["receiptDigest"] = digest({k: v for k, v in forged["records"][0].items() if k != "receiptDigest"})
        forged["runDigest"] = digest({k: v for k, v in forged.items() if k != "runDigest"})
        with self.assertRaisesRegex(ControlledStudyRunnerError, "archived evaluator"):
            verify_run_replay({**forged, "evaluatorReceiptDigest": "sha256:" + "0" * 64,
                               "runDigest": digest({k: v for k, v in {**forged, "evaluatorReceiptDigest": "sha256:" + "0" * 64}.items() if k != "runDigest"})})
        with self.assertRaisesRegex(ControlledStudyRunnerError, "candidate match status"):
            verify_run_replay(forged)

    def test_replay_rejects_self_redigested_identity_and_protocol_forgery(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        run = run_controlled_study(
            study=study,
            executor=DeterministicExecutor({}),
            aleph_proposer=self._make_proposer(),
            baseline_proposer=self._make_proposer(),
            evaluator_receipt=evaluator,
            seed_receipts=seeds,
        )

        for label, mutate_record, expected_error in (
            (
                "confirmation seed",
                lambda record: record.__setitem__("confirmationSeed", 9999),
                "confirmation seed",
            ),
            (
                "freeze target",
                lambda record: record["candidateFreeze"].__setitem__("targetId", "forged-target"),
                "candidate freeze identity",
            ),
        ):
            with self.subTest(label=label):
                forged = copy.deepcopy(run)
                mutate_record(forged["records"][0])
                forged["records"][0]["receiptDigest"] = digest(
                    {key: value for key, value in forged["records"][0].items() if key != "receiptDigest"}
                )
                forged["runDigest"] = digest(
                    {key: value for key, value in forged.items() if key != "runDigest"}
                )
                with self.assertRaisesRegex(ControlledStudyRunnerError, expected_error):
                    verify_run_replay(forged)

    def test_replay_rejects_self_redigested_receipt_summary_forgery(self):
        study = generate_study()
        run = run_controlled_study(
            study=study,
            executor=DeterministicExecutor({}),
            aleph_proposer=self._make_proposer(),
            baseline_proposer=self._make_proposer(),
            evaluator_receipt=build_evaluator_receipt(study),
            seed_receipts=build_seed_receipts(study),
        )

        mutations = (
            ("run finite oracle", lambda value: value["finiteOracleUpperBound"].__setitem__(
                next(iter(value["finiteOracleUpperBound"])), {"prompt": "forged"}), "run finite oracle result"),
            ("run status", lambda value: value.__setitem__("status", "failed"), "run status"),
            ("run failure accounting", lambda value: value.__setitem__("failureInclusive", False), "run is not failure-inclusive"),
            ("row comparison", lambda value: value["records"][0]["comparisonContract"].__setitem__("baseline", "forged"), "comparison contract"),
            ("row objective", lambda value: value["records"][0]["objective"].__setitem__("populationReliabilityFrontier", "identified"), "objective"),
            ("row decoder", lambda value: value["records"][0]["decoder"].__setitem__("temperature", 9), "decoder"),
            ("row oracle", lambda value: value["records"][0]["finiteOracleUpperBound"].__setitem__("prompt", "forged"), "finite oracle"),
            ("row proposal calls", lambda value: value["records"][0].__setitem__("proposalCalls", 999), "proposal call count"),
            ("row input tokens", lambda value: value["records"][0].__setitem__("inputTokens", 0), "input token count"),
            ("row output tokens", lambda value: value["records"][0]["candidates"][0].__setitem__("outputTokens", 777), "output token count"),
            ("budget probe", lambda value: value["records"][0]["budget"]["accountingProbe"].__setitem__("targetBlind", False), "accounting probe"),
            ("request failure flag", lambda value: value["records"][0]["budget"].__setitem__("requestFailure", True), "request-failure flag"),
        )
        for label, mutate, error in mutations:
            with self.subTest(label=label):
                forged = copy.deepcopy(run)
                mutate(forged)
                first = forged["records"][0]
                first["receiptDigest"] = digest(
                    {key: item for key, item in first.items() if key != "receiptDigest"}
                )
                forged["runDigest"] = digest(
                    {key: item for key, item in forged.items() if key != "runDigest"}
                )
                with self.assertRaisesRegex(ControlledStudyRunnerError, error):
                    verify_run_replay(forged)

        for label, field, value, expected_error in (
            ("seed receipt", "seedReceiptDigests", {"discovery": ["sha256:" + "0" * 64]}, "seed receipts"),
            ("comparison contract", "comparisonContract", {"baseline": "forged"}, "comparison contract"),
        ):
            with self.subTest(label=label):
                forged = copy.deepcopy(run)
                if field == "seedReceiptDigests":
                    forged[field]["discovery"] = value["discovery"]
                else:
                    forged[field] = value
                forged["runDigest"] = digest(
                    {key: item for key, item in forged.items() if key != "runDigest"}
                )
                with self.assertRaisesRegex(ControlledStudyRunnerError, expected_error):
                    verify_run_replay(forged)

    def test_duplicate_candidates_and_ties_are_deterministic(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        def duplicate(target, seed):
            del seed
            return ["answer " + target["payload"]["answer"], target["payload"]["answer"], target["payload"]["answer"]]
        outputs = {candidate: candidate.split()[-1] for target in study["targets"]
                   for candidate in enumerate_prompt_grammar(target["payload"]["answer"])}
        run = run_controlled_study(
            study=study, executor=DeterministicExecutor(outputs), aleph_proposer=duplicate,
            baseline_proposer=duplicate, evaluator_receipt=evaluator, seed_receipts=seeds,
        )
        self.assertEqual(verify_run_replay(run), run)
        self.assertEqual(run["records"][0]["candidateFreeze"]["candidate"], run["records"][0]["candidates"][1]["prompt"])

    def test_replay_budget_equality_is_allowed_and_overage_is_rejected(self):
        study = generate_study()
        evaluator = build_evaluator_receipt(study)
        seeds = build_seed_receipts(study)
        outputs = {candidate: candidate.split()[-1] for target in study["targets"]
                   for candidate in enumerate_prompt_grammar(target["payload"]["answer"])}
        run = run_controlled_study(
            study=study, executor=DeterministicExecutor(outputs),
            aleph_proposer=self._make_proposer(), baseline_proposer=self._make_proposer(),
            evaluator_receipt=evaluator, seed_receipts=seeds,
        )
        input_limit = max(record["budget"]["observed"]["inputTokens"] for record in run["records"])
        equality_study = copy.deepcopy(study)
        equality_study["budget"]["inputTokens"] = input_limit
        equality_study["manifestDigest"] = digest(
            {key: value for key, value in equality_study.items() if key != "manifestDigest"}
        )
        equality = run_controlled_study(
            study=equality_study,
            executor=DeterministicExecutor(outputs),
            aleph_proposer=self._make_proposer(),
            baseline_proposer=self._make_proposer(),
            evaluator_receipt=build_evaluator_receipt(equality_study),
            seed_receipts=build_seed_receipts(equality_study),
        )
        self.assertEqual(verify_run_replay(equality), equality)

        overage = copy.deepcopy(equality)
        overage_record = next(
            item for item in overage["records"]
            if item["budget"]["observed"]["inputTokens"] == input_limit
        )
        overage_record["candidates"][0]["inputTokens"] += 1
        overage_record["inputTokens"] += 1
        overage_record["budget"]["observed"]["inputTokens"] += 1
        overage_record["receiptDigest"] = digest(
            {key: value for key, value in overage_record.items() if key != "receiptDigest"}
        )
        overage["runDigest"] = digest({k: v for k, v in overage.items() if k != "runDigest"})
        with self.assertRaisesRegex(ControlledStudyRunnerError, "exceeds declared budget"):
            verify_run_replay(overage)

    def test_current_and_historical_v3_receipts_replay(self):
        study = generate_study()
        current = run_controlled_study(
            study=study,
            executor=DeterministicExecutor({}),
            aleph_proposer=self._make_proposer(),
            baseline_proposer=self._make_proposer(),
            evaluator_receipt=build_evaluator_receipt(study),
            seed_receipts=build_seed_receipts(study),
        )
        self.assertEqual(verify_run_replay(current), current)
        archived = json.loads(self.ARCHIVED_RUN_PATH.read_text())
        self.assertEqual(verify_run_replay(archived), archived)

    def test_archived_v3_budget_is_bound_to_historical_values(self):
        archived = json.loads(self.ARCHIVED_RUN_PATH.read_text())
        for key in archived["records"][0]["budget"]["declared"]:
            with self.subTest(key=key):
                forged = copy.deepcopy(archived)
                forged["declaredBudget"] = copy.deepcopy(forged["records"][0]["budget"]["declared"])
                forged["declaredBudget"][key] += 1
                for record in forged["records"]:
                    record["budget"]["declared"] = copy.deepcopy(forged["declaredBudget"])
                    record["receiptDigest"] = digest(
                        {field: value for field, value in record.items() if field != "receiptDigest"}
                    )
                forged["runDigest"] = digest(
                    {field: value for field, value in forged.items() if field != "runDigest"}
                )
                with self.assertRaisesRegex(ControlledStudyRunnerError, "archived v3 declared budget"):
                    verify_run_replay(forged)

    def test_malformed_replay_rows_raise_controlled_errors(self):
        with self.assertRaisesRegex(ControlledStudyRunnerError, "run artifact schema"):
            verify_run_replay([])
        study = generate_study()
        run = run_controlled_study(
            study=study,
            executor=DeterministicExecutor({}),
            aleph_proposer=self._make_proposer(),
            baseline_proposer=self._make_proposer(),
            evaluator_receipt=build_evaluator_receipt(study),
            seed_receipts=build_seed_receipts(study),
        )

        malformed = copy.deepcopy(run)
        malformed["records"][0] = None
        malformed["runDigest"] = digest(
            {field: value for field, value in malformed.items() if field != "runDigest"}
        )
        with self.assertRaisesRegex(ControlledStudyRunnerError, "run receipt is malformed"):
            verify_run_replay(malformed)

        malformed = copy.deepcopy(run)
        malformed["declaredBudget"]["wallTimeSeconds"] = 10**1000
        with self.assertRaisesRegex(ControlledStudyRunnerError, "declared budget wallTimeSeconds is malformed"):
            verify_run_replay(malformed)

        for label, mutate, expected_error in (
            ("candidate prompt", lambda record: record["candidates"][0].__setitem__("prompt", []), "candidate is malformed"),
            ("confirmation resource", lambda record: record["confirmation"][0].__setitem__("wallTimeSeconds", []), "wallTimeSeconds is malformed"),
            ("receipt arithmetic", lambda record: record.__setitem__("proposalInputTokens", []), "proposalInputTokens is malformed"),
        ):
            with self.subTest(label=label):
                forged = copy.deepcopy(run)
                mutate(forged["records"][0])
                record = forged["records"][0]
                record["receiptDigest"] = digest(
                    {field: value for field, value in record.items() if field != "receiptDigest"}
                )
                forged["runDigest"] = digest(
                    {field: value for field, value in forged.items() if field != "runDigest"}
                )
                with self.assertRaisesRegex(ControlledStudyRunnerError, expected_error):
                    verify_run_replay(forged)


if __name__ == "__main__":
    unittest.main()
