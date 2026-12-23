from datetime import date
import random
import unittest

from dalos.engine import (Curriculum, ProtocolError, assess, due_reviews,
                          mastered, new_session, next_concept, validate_session)

TODAY = date(2026, 1, 1)
PASS = {"accuracy": 2, "reasoning": 2, "transfer": 1}
FAIL = {"accuracy": 2, "reasoning": 2, "transfer": 0}


def node(key, parents=()):
    return {"id": key, "title": key, "objective": "Apply " + key, "prerequisites": list(parents)}


def curriculum(*nodes):
    return Curriculum({"domain": "example", "concepts": list(nodes)})


class CurriculumTests(unittest.TestCase):
    def test_topological_order(self):
        self.assertEqual(curriculum(node("b", ["a"]), node("a")).order, ("a", "b"))

    def test_newly_ready_earlier_item_takes_priority(self):
        self.assertEqual(curriculum(node("b", ["a"]), node("a"), node("c")).order,
                         ("a", "b", "c"))

    def test_cycle_with_independent_ready_component(self):
        with self.assertRaisesRegex(ProtocolError, "prerequisite cycle"):
            curriculum(node("root"), node("a", ["b"]), node("b", ["a"]))

    def test_matches_scan_reference_on_permuted_dags(self):
        rng = random.Random(1729)
        for n in range(1, 13):
            for _ in range(25):
                keys = [f"node{i}" for i in range(n)]
                parents = {key: [parent for parent in keys[:i] if rng.random() < 0.4]
                           for i, key in enumerate(keys)}
                rng.shuffle(keys)
                expected = []
                while len(expected) < n:
                    expected.append(next(key for key in keys if key not in expected
                                         and all(p in expected for p in parents[key])))
                self.assertEqual(curriculum(*(node(k, parents[k]) for k in keys)).order,
                                 tuple(expected))

    def test_large_reverse_order_chain(self):
        keys = [f"node{i}" for i in range(1200)]
        nodes = [node(k, keys[i-1:i]) if i else node(k)
                 for i, k in enumerate(keys)]
        self.assertEqual(curriculum(*reversed(nodes)).order, tuple(keys))

    def test_unknown_prerequisite(self):
        with self.assertRaises(ProtocolError):
            curriculum(node("a", ["missing"]))

    def test_duplicate(self):
        with self.assertRaises(ProtocolError):
            curriculum(node("a"), node("a"))

    def test_cycle(self):
        with self.assertRaises(ProtocolError):
            curriculum(node("a", ["b"]), node("b", ["a"]))

    def test_self_cycle(self):
        with self.assertRaises(ProtocolError):
            curriculum(node("a", ["a"]))

    def test_missing_objective(self):
        with self.assertRaises(ProtocolError):
            curriculum({"id": "a", "title": "A"})


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.state = new_session(curriculum(node("a"), node("b", ["a"]), node("c", ["b"]), node("independent")), "Learn", "beginner")

    def record(self, key, scores=PASS, when=TODAY, review=False):
        return assess(self.state, key, scores, "Independent explanation", when, review=review)

    def test_prerequisite_gate(self):
        self.assertEqual(next_concept(self.state), "a")
        with self.assertRaises(ProtocolError):
            self.record("b")
        self.assertTrue(self.record("a"))
        self.assertEqual(next_concept(self.state), "b")

    def test_failure_does_not_unlock(self):
        self.assertFalse(self.record("a", FAIL))
        self.assertEqual(next_concept(self.state), "a")
        self.assertFalse(mastered(self.state, "a"))
        self.assertEqual(len(self.state["attempts"]), 1)

    def test_no_zero_and_minimum(self):
        self.assertFalse(self.record("a", {"accuracy": 2, "reasoning": 1, "transfer": 1}))
        self.assertTrue(self.record("a"))

    def test_invalid_scores(self):
        with self.assertRaises(ProtocolError):
            self.record("a", {"accuracy": True, "reasoning": 2, "transfer": 2})
        self.assertFalse(self.state["attempts"])

    def test_evidence_required(self):
        with self.assertRaises(ProtocolError):
            assess(self.state, "a", PASS, " ", TODAY)

    def test_review_schedule(self):
        self.record("a")
        self.assertEqual(due_reviews(self.state, TODAY), [])
        self.assertEqual(due_reviews(self.state, date(2026, 1, 2)), ["a"])
        self.record("a", when=date(2026, 1, 2), review=True)
        self.assertEqual(self.state["progress"]["a"]["due"], "2026-01-05")

    def test_failed_review_invalidates_transitive_dependents_only(self):
        for k in ("a", "b", "c", "independent"):
            self.record(k)
        self.assertFalse(self.record("a", FAIL, review=True))
        self.assertFalse(mastered(self.state, "b"))
        self.assertFalse(mastered(self.state, "c"))
        self.assertTrue(mastered(self.state, "independent"))
        self.assertEqual(len(self.state["attempts"]), 5)
        self.assertEqual(next_concept(self.state), "a")
        self.record("a")
        self.assertEqual(next_concept(self.state), "b")

    def test_wrong_assessment_mode(self):
        with self.assertRaises(ProtocolError):
            self.record("a", review=True)
        self.record("a")
        with self.assertRaises(ProtocolError):
            self.record("a")

    def test_completed(self):
        for k in ("a", "b", "c", "independent"):
            self.record(k)
        self.assertIsNone(next_concept(self.state))

    def test_invalid_state_version(self):
        self.state["version"] = 99
        with self.assertRaises(ProtocolError):
            validate_session(self.state)

    def test_inconsistent_state(self):
        self.state["progress"]["b"] = {"passed": True, "review_stage": 0, "due": "2026-01-02"}
        with self.assertRaises(ProtocolError):
            validate_session(self.state)


if __name__ == "__main__":
    unittest.main()
