"""Regression checks for validated prerequisite and failed-review semantics."""
from copy import deepcopy
from datetime import date
import random
import unittest

from dalos.engine import (
    Curriculum, ProtocolError, assess, available, due_reviews, new_session,
    next_concept, validate_session,
)

TODAY = date(2026, 1, 2)
PASS = {"accuracy": 2, "reasoning": 2, "transfer": 1}
FAIL = {"accuracy": 2, "reasoning": 2, "transfer": 0}


def make_graph(seed, n=12):
    rng = random.Random(seed)
    ids = [f"n{i}" for i in range(n)]
    parents = {k: [p for p in ids[:i] if rng.random() < 0.25] for i, k in enumerate(ids)}
    rng.shuffle(ids)
    curriculum = Curriculum({"domain": "test", "concepts": [
        {"id": k, "title": k, "objective": "Apply " + k, "prerequisites": parents[k]}
        for k in ids
    ]})
    # Independent transitive closure from the known generated predecessors;
    # never use DALOS availability in the oracle.
    ancestors = {}
    for k in sorted(ids, key=lambda x: int(x[1:])):
        ancestors[k] = set(parents[k])
        for p in parents[k]:
            ancestors[k].update(ancestors[p])
    return curriculum, ancestors


def set_progress(state, keys, passed, rng):
    for k in keys:
        if k in passed:
            state["progress"][k] = {"passed": True, "review_stage": rng.randrange(5),
                                    "due": rng.choice(["2026-01-01", "2026-01-02", "2026-01-03"])}
        elif rng.choice([True, False]):
            state["progress"][k] = {"passed": False, "review_stage": 0, "due": None}


class EligibilityTests(unittest.TestCase):
    def test_arbitrary_and_closed_progress_match_independent_oracle(self):
        for seed in range(16):
            curriculum, ancestors = make_graph(seed)
            rng = random.Random(seed + 100)
            for i in range(20):
                passed = {k for k in curriculum.order if rng.random() < 0.55}
                if i % 2:
                    passed |= set().union(*(ancestors[k] for k in passed))
                state = new_session(curriculum, "Learn", "beginner")
                set_progress(state, curriculum.order, passed, rng)
                before = deepcopy(state)
                for k in curriculum.order:
                    self.assertEqual(available(state, curriculum, k), ancestors[k] <= passed)
                consistent = all(ancestors[k] <= passed for k in passed)
                with self.subTest(seed=seed, pattern=i, consistent=consistent):
                    if not consistent:
                        for func, args in ((validate_session, ()), (next_concept, ()),
                                           (due_reviews, (TODAY,))):
                            with self.assertRaisesRegex(ProtocolError, "Inconsistent mastery"):
                                func(state, *args)
                        self.assertEqual(state, before)
                        continue
                    self.assertEqual(validate_session(state).order, curriculum.order)
                    self.assertEqual(next_concept(state), next(
                        (k for k in curriculum.order if k not in passed and ancestors[k] <= passed), None))
                    self.assertEqual(due_reviews(state, TODAY), [
                        k for k in curriculum.order if k in passed
                        and date.fromisoformat(state["progress"][k]["due"]) <= TODAY])
                    self.assertEqual(state, before)

    def test_failed_review_cascade_independent_oracle(self):
        for seed in range(24):
            curriculum, ancestors = make_graph(seed)
            rng = random.Random(seed + 200)
            passed = {k for k in curriculum.order if rng.random() < 0.65}
            passed |= set().union(*(ancestors[k] for k in passed))
            state = new_session(curriculum, "Learn", "beginner")
            set_progress(state, curriculum.order, passed, rng)
            for failed in sorted(passed):
                with self.subTest(seed=seed, failed=failed):
                    trial = deepcopy(state)
                    self.assertFalse(assess(trial, failed, FAIL, "evidence", TODAY, review=True))
                    revoked = {k for k in passed if k == failed or failed in ancestors[k]}
                    expected = deepcopy(state["progress"])
                    for k in revoked:
                        expected[k] = {"passed": False, "review_stage": 0, "due": None}
                    self.assertEqual(trial["progress"], expected)
                    self.assertEqual(trial["attempts"], [
                        {"concept": failed, "scores": FAIL, "evidence": "evidence",
                         "date": TODAY.isoformat(), "review": True, "passed": False}])
                    validate_session(trial)

    def test_assessment_gate_eligible_and_ineligible(self):
        curriculum, ancestors = make_graph(172)
        state = new_session(curriculum, "Learn", "beginner")
        for k in curriculum.order:
            trial = deepcopy(state)
            if ancestors[k]:
                with self.assertRaisesRegex(ProtocolError, "Prerequisites are not mastered"):
                    assess(trial, k, PASS, "evidence", TODAY)
                self.assertEqual(trial, state)
        for k in curriculum.order:
            self.assertTrue(assess(state, k, PASS, "evidence", TODAY))
        self.assertIsNone(next_concept(state))
        self.assertFalse(due_reviews(state, TODAY))
        self.assertEqual(due_reviews(state, date(2026, 1, 3)), list(curriculum.order))


if __name__ == "__main__":
    unittest.main()
