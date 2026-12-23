"""Pure curriculum validation and evidence-based progression rules."""
from dataclasses import dataclass, asdict
from datetime import date, timedelta
import heapq
from typing import Any
import re


class ProtocolError(ValueError):
    """Invalid curriculum, state or assessment."""


@dataclass(frozen=True)
class Concept:
    id: str
    title: str
    objective: str
    prerequisites: tuple[str, ...] = ()


class Curriculum:
    def __init__(self, data: dict[str, Any]):
        if not isinstance(data, dict) or not isinstance(data.get("domain"), str) or not data["domain"].strip():
            raise ProtocolError("A nonempty domain is required.")
        self.domain = data["domain"]
        items = data.get("concepts")
        if not isinstance(items, list) or not items:
            raise ProtocolError("At least one concept is required.")
        self.concepts: dict[str, Concept] = {}
        for item in items:
            if not isinstance(item, dict):
                raise ProtocolError("Concept must be an object.")
            fields = [item.get(k) for k in ("id", "title", "objective")]
            if not all(isinstance(x, str) and x.strip() for x in fields):
                raise ProtocolError("Concept requires id, title, objective.")
            key, title, objective = fields
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", key) or key in self.concepts:
                raise ProtocolError(f"Invalid or duplicate concept id: {key}")
            parents = item.get("prerequisites", [])
            if not isinstance(parents, list) or not all(isinstance(x, str) for x in parents) or len(set(parents)) != len(parents):
                raise ProtocolError(f"Invalid prerequisites for {key}")
            self.concepts[key] = Concept(key, title, objective, tuple(parents))
        for node in self.concepts.values():
            if any(p not in self.concepts for p in node.prerequisites):
                raise ProtocolError(f"Unknown prerequisite for {node.id}")
        self.order = self._topological_order()

    def _topological_order(self) -> tuple[str, ...]:
        # Kahn's traversal with an input-position priority queue. Selecting
        # the earliest currently ready item preserves the original ordering,
        # even when it was unlocked after another item became ready.
        keys = tuple(self.concepts)
        priority = {k: i for i, k in enumerate(keys)}
        remaining = {k: len(self.concepts[k].prerequisites) for k in keys}
        dependents: dict[str, list[str]] = {k: [] for k in keys}
        for key, concept in self.concepts.items():
            for parent in concept.prerequisites:
                dependents[parent].append(key)
        ready = [priority[k] for k in keys if remaining[k] == 0]
        heapq.heapify(ready)
        ordered: list[str] = []
        while ready:
            key = keys[heapq.heappop(ready)]
            ordered.append(key)
            for child in dependents[key]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    heapq.heappush(ready, priority[child])
        if len(ordered) != len(keys):
            raise ProtocolError("Curriculum contains a prerequisite cycle.")
        return tuple(ordered)

    def to_dict(self) -> dict[str, Any]:
        return {"domain": self.domain, "concepts": [{**asdict(c), "prerequisites": list(c.prerequisites)} for c in self.concepts.values()]}


CRITERIA = ("accuracy", "reasoning", "transfer")
PACES = ("slow", "normal", "fast")
REVIEW_INTERVALS = (1, 3, 7, 14, 30)  # heuristic, not an empirically optimized schedule


def new_session(curriculum: Curriculum, goal: str, level: str, language: str = "ar") -> dict:
    if not goal.strip() or level not in {"beginner", "intermediate", "advanced"} or language not in {"ar", "en"}:
        raise ProtocolError("Invalid goal, level or language.")
    return {"version": 1, "curriculum": curriculum.to_dict(), "goal": goal, "level": level,
            "language": language, "pace": "normal", "progress": {}, "attempts": []}


def validate_session(state: dict) -> Curriculum:
    if not isinstance(state, dict) or state.get("version") != 1:
        raise ProtocolError("Unsupported session format.")
    curriculum = Curriculum(state.get("curriculum"))
    if state.get("pace") not in PACES or state.get("language") not in {"ar", "en"} or state.get("level") not in {"beginner", "intermediate", "advanced"} or not isinstance(state.get("goal"), str) or not state["goal"].strip():
        raise ProtocolError("Invalid session configuration.")
    progress = state.get("progress")
    attempts = state.get("attempts")
    if not isinstance(progress, dict) or not isinstance(attempts, list):
        raise ProtocolError("Invalid progress or attempt log.")
    for k, entry in progress.items():
        if k not in curriculum.concepts or not isinstance(entry, dict) or type(entry.get("passed")) is not bool:
            raise ProtocolError("Invalid concept progress.")
        stage = entry.get("review_stage")
        if type(stage) is not int or not 0 <= stage < len(REVIEW_INTERVALS):
            raise ProtocolError("Invalid review stage.")
        if entry["passed"]:
            try:
                date.fromisoformat(entry["due"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ProtocolError("Invalid review date.") from exc
        elif entry.get("due") is not None:
            raise ProtocolError("Unpassed concept cannot have a review date.")
    for k in curriculum.order:
        if mastered(state, k) and not available(state, curriculum, k):
            raise ProtocolError("Inconsistent mastery: prerequisite is unpassed.")
    return curriculum


def mastered(state: dict, concept_id: str) -> bool:
    return state["progress"].get(concept_id, {}).get("passed") is True


def available(state: dict, curriculum: Curriculum, concept_id: str) -> bool:
    """A concept and all its transitive prerequisites must be eligible."""
    ancestors: set[str] = set()
    pending = list(curriculum.concepts[concept_id].prerequisites)
    while pending:
        parent = pending.pop()
        if parent not in ancestors:
            ancestors.add(parent)
            pending.extend(curriculum.concepts[parent].prerequisites)
    return all(mastered(state, p) for p in ancestors)


def next_concept(state: dict) -> str | None:
    curriculum = validate_session(state)
    return next((k for k in curriculum.order if not mastered(state, k) and available(state, curriculum, k)), None)


def due_reviews(state: dict, today: date) -> list[str]:
    curriculum = validate_session(state)
    return [k for k in curriculum.order if mastered(state, k) and available(state, curriculum, k) and date.fromisoformat(state["progress"][k]["due"]) <= today]


def assess(state: dict, concept_id: str, scores: dict[str, int], evidence: str, today: date, *, review: bool = False) -> bool:
    """Record a human-confirmed rubric. Does not evaluate free-form answers."""
    curriculum = validate_session(state)
    if concept_id not in curriculum.concepts:
        raise ProtocolError(f"Unknown concept: {concept_id}")
    if not available(state, curriculum, concept_id):
        raise ProtocolError("Prerequisites are not mastered.")
    if review != mastered(state, concept_id):
        raise ProtocolError("Use review for an already passed concept; assess otherwise.")
    if set(scores) != set(CRITERIA) or any(type(v) is not int or not 0 <= v <= 2 for v in scores.values()):
        raise ProtocolError("Each rubric score must be an integer from 0 to 2.")
    if not isinstance(evidence, str) or not evidence.strip():
        raise ProtocolError("Assessment requires a nonempty evidence note.")
    passed = sum(scores.values()) >= 5 and all(v >= 1 for v in scores.values())
    previous = state["progress"].get(concept_id, {})
    stage = min(previous.get("review_stage", 0) + 1, len(REVIEW_INTERVALS) - 1) if review and passed else 0
    state["progress"][concept_id] = {"passed": passed, "review_stage": stage,
                                      "due": (today + timedelta(days=REVIEW_INTERVALS[stage])).isoformat() if passed else None}
    # A failed review makes dependent mastery stale; preserve attempts for audit.
    if not passed:
        for k in curriculum.order:
            if mastered(state, k) and not available(state, curriculum, k):
                state["progress"][k] = {"passed": False, "review_stage": 0, "due": None}
    state["attempts"].append({"concept": concept_id, "scores": dict(scores), "evidence": evidence,
                              "date": today.isoformat(), "review": review, "passed": passed})
    return passed
