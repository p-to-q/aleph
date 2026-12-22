import copy
import unittest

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
    build_evaluator_receipt,
    build_seed_receipts,
    run_controlled_study,
    verify_run_replay,
)


class ControlledSyntheticStudyTests(unittest.TestCase):
    def test_generator_has_exhaustive_finite_grammar_and_holdout_family(self):
        study = generate_study()
        self.assertTrue(study["syntheticOnly"])
        self.assertTrue(study["scientificUse"])
        self.assertEqual(set(study["holdout"]["freshConfirmationHoldoutFamilies"]), set(HOLDOUT_FAMILIES))
        self.assertTrue(set(DISCOVERY_FAMILIES).isdisjoint(HOLDOUT_FAMILIES))
        self.assertEqual(enumerate_prompt_grammar("42"), ("42", "answer 42", "output 42", "reply 42", "respond with 42", "emit the token 42"))
        optimum = exhaustive_optimum("42")
        self.assertEqual(optimum["candidateCount"], 6)
        self.assertEqual(optimum["optimumPrompt"], "42")
        self.assertIn("finite grammar exact optimum", optimum["scope"])
        self.assertEqual(optimum["populationReliabilityFrontier"], "not identified by enumeration")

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
            self.assertEqual({row["proposalCalls"] for row in rows}, {1})
            self.assertEqual({row["sampleCount"] for row in rows}, {2})
        self.assertEqual(verify_run_replay(run), run)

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


if __name__ == "__main__":
    unittest.main()
