from fractions import Fraction
from itertools import combinations, permutations
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

from pair import CONDITIONS, pair

FIXTURE = Path(__file__).with_name("synthetic.json")


def score(rows, tolerances):
    return (-len(rows), sum(Fraction(abs(row[field]), tolerances[field])
                            for row in rows for field in CONDITIONS))


def brute_force(model):
    scores = [(0, 0)]
    for size in range(1, min(len(model["baseline"]), len(model["candidate"])) + 1):
        for left in combinations(model["baseline"], size):
            for right in permutations(model["candidate"], size):
                deltas = [{key: b[key] - a[key] for key in CONDITIONS} for a, b in zip(left, right)]
                if all(abs(delta[key]) <= model["tolerances"][key] for delta in deltas for key in CONDITIONS):
                    scores.append(score(deltas, model["tolerances"]))
    return min(scores)


class PairTests(unittest.TestCase):
    def test_nearest_first_can_lose_a_comparison(self):
        result = pair(json.loads(FIXTURE.read_text()))
        self.assertEqual([(row["baseline"], row["candidate"], row["downforce_delta_mn"])
                          for row in result["pairs"]], [("A", "Y", 4000), ("B", "X", 10000)])
        self.assertEqual(result["unmatched"]["baseline"], [{"id": "C", "reason": "outside_tolerance"}])

    def test_feasible_run_competes_for_only_one_candidate(self):
        model = json.loads(FIXTURE.read_text())
        model["candidate"].pop()
        model["candidate"][0]["ride_um"] += model["tolerances"]["ride_um"]
        result = pair(model)
        self.assertEqual(result["pairs"][0]["baseline"], "A")
        self.assertIn({"id": "B", "reason": "competing_match"}, result["unmatched"]["baseline"])

    def test_against_exhaustive_optimal_matching(self):
        rng = random.Random(512)
        for _ in range(150):
            model = {
                side: [dict(id=str(i), speed_mm_s=rng.randrange(10, 25), yaw_mdeg=rng.randrange(-8, 8),
                            ride_um=rng.randrange(10, 25), downforce_mn=300)
                       for i in range(rng.randrange(1, 5))]
                for side in ("baseline", "candidate")
            }
            model["tolerances"] = {key: rng.randrange(3, 15) for key in CONDITIONS}
            with self.subTest(model=model):
                result = pair(model)
                actual = score([row["conditions_delta"] for row in result["pairs"]], model["tolerances"])
                self.assertEqual(actual, brute_force(model))
                model["baseline"].reverse()
                model["candidate"].reverse()
                self.assertEqual(result, pair(model))

    def test_duplicate_id_rejected(self):
        model = json.loads(FIXTURE.read_text())
        model["candidate"].append(model["candidate"][0])
        with self.assertRaises(ValueError):
            pair(model)

    def test_fixture_runs_through_cli(self):
        result = subprocess.run([sys.executable, "pair.py", str(FIXTURE)],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)["pairs"]), 2)
