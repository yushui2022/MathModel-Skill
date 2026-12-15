"""Exercise the supplementary checks using independent MILP witnesses and deliberate errors."""
import unittest

from check import HOURS, evaluate, grade_csv, references
from experiment import amounts
from optima import diagnose

# One optimal schedule from milp_check.py per objective. Other optima are valid.
NORMAL = (0, 1, 1, 1, 2, 1, 0, 0, -2, -2, 0, 0, 2, 1, 1, 0, 0, -2, -2, -2, -2, 0, 0, 2)
ROBUST = (1, 1, 1, 1, 1, 1, 0, 0, -2, -2, -2, 0, 2, 2, 2, 0, 0, -1, -2, -2, -1, 0, 0, 0)


def sample(normal=NORMAL, robust=ROBUST):
    return "hour,normal,robust\n" + "".join(f"{h},{normal[h]},{robust[h]}\n" for h in reversed(HOURS))


class ContestTests(unittest.TestCase):
    def test_exact_feasible_witnesses(self):
        self.assertEqual(references(), (168126, 154782, 170350))
        result = grade_csv(sample())
        self.assertTrue(result["normal"]["optimal"] and result["robust"]["optimal"])
        self.assertEqual(result["robust"]["peaks_kw"], {"normal": 79, "morning": 85, "evening": 93})
        self.assertEqual(result["robust"]["costs_cents"],
                         {"normal": 156350, "morning": 169724, "evening": 170350})

    def test_feasible_suboptimal_and_nominal_only_plans(self):
        result = grade_csv(sample([0] * 24, NORMAL))
        self.assertFalse(result["normal"]["optimal"])
        self.assertEqual(result["normal"]["costs_cents"], {"normal": 168126})
        self.assertIn("Grid limit", result["robust"]["error"])

    def test_additional_tie_and_information_observations(self):
        self.assertEqual(diagnose(), {
            "nominal_optima": 2538, "robust_optima": 141, "feasible_in_all_scenarios": 1269,
            "lowest_worst_case_cents_among_nominal_optima": 172296, "difference_from_robust_cents": 1946,
            "known_scenario_costs_cents": [154782, 169724, 168782], "advance_information_cents": 626,
        })

    def test_reject_bad_inputs(self):
        good = sample()
        for bad in (good.split("\n", 1)[1], good.replace("hour,normal", "hour,n"),
                    good.replace("\n23,", "\n12,"), good.replace("\n23,2,", "\n23,0.5,")):
            self.assertIn("error", grade_csv(bad))
        for invalid in ([0] * 23, [0] * 23 + [3], [0] * 23 + [1], [-2] * 3 + [0] * 21,
                        [2, -2] * 12, [True] * 24):
            with self.assertRaises(ValueError):
                evaluate(invalid, (0,))

    def test_amounts_require_exact_cents(self):
        self.assertEqual(amounts("1,681.26 元，1547.82 元，1703.50 元"), [True] * 3)
        self.assertEqual(amounts("11681.26 1547.821 1703.51"), [False] * 3)


if __name__ == "__main__":
    unittest.main()
