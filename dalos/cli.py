"""Local CLI. No network calls or model SDK dependency."""
import argparse
from datetime import date
from importlib.resources import files
import json
from pathlib import Path
import sys
import tempfile

from .engine import (CRITERIA, PACES, Curriculum, ProtocolError, assess, available,
                     due_reviews, mastered, new_session, next_concept, validate_session)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replacement on the same filesystem; one writer per session.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def print_output(value: str, *, errors: str = "strict") -> None:
    """Keep redirected CLI output in UTF-8; respect interactive terminals."""
    stdout = sys.stdout
    binary = getattr(stdout, "buffer", None)
    if binary is not None and not stdout.isatty():
        binary.write((value + "\n").encode("utf-8", errors=errors))
    else:
        print(value)


def parser():
    p = argparse.ArgumentParser(prog="dalos", description="Adaptive learning session engine")
    p.add_argument("--state", type=Path, default=Path(".dalos/session.json"))
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Create a session from a curriculum JSON file")
    init.add_argument("curriculum", type=Path)
    init.add_argument("--goal", required=True)
    init.add_argument("--level", choices=["beginner", "intermediate", "advanced"], required=True)
    init.add_argument("--language", choices=["ar", "en"], default="ar")
    sub.add_parser("status")
    prompt = sub.add_parser("prompt", help="Generate a portable tutoring prompt")
    prompt.add_argument("--mode", choices=["lesson", "review", "deep_dive"], default="lesson")
    prompt.add_argument("--concept")
    pace = sub.add_parser("pace")
    pace.add_argument("value", choices=PACES)
    for name in ("assess", "review"):
        a = sub.add_parser(name, help="Record human-confirmed rubric scores")
        a.add_argument("concept")
        for criterion in CRITERIA:
            a.add_argument(f"--{criterion}", type=int, required=True, choices=[0, 1, 2])
        a.add_argument("--evidence", required=True, help="Brief evidence; avoid personal data")
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "init":
            if args.state.exists():
                raise ProtocolError("Session exists; choose another --state path.")
            state = new_session(Curriculum(read_json(args.curriculum)), args.goal, args.level, args.language)
            write_json(args.state, state)
            # POSIX paths may contain bytes that are not valid UTF-8. Escape
            # them for display rather than report failure after creating state.
            print_output(f"Created {args.state}", errors="backslashreplace")
            return 0
        state = read_json(args.state)
        curriculum = validate_session(state)
        today = date.today()
        if args.command == "status":
            print_output(json.dumps({"domain": curriculum.domain, "next": next_concept(state),
                              "mastered": [k for k in curriculum.order if mastered(state, k)],
                              "due_reviews": due_reviews(state, today), "pace": state["pace"]}, ensure_ascii=False, indent=2))
        elif args.command == "pace":
            state["pace"] = args.value
            write_json(args.state, state)
        elif args.command in {"assess", "review"}:
            scores = {k: getattr(args, k) for k in CRITERIA}
            result = assess(state, args.concept, scores, args.evidence, today, review=args.command == "review")
            write_json(args.state, state)
            print_output("PASS" if result else "REVISE")
        elif args.command == "prompt":
            due = due_reviews(state, today)
            key = args.concept or (next(iter(due), None) if args.mode == "review" else next_concept(state))
            if key is None:
                raise ProtocolError("No eligible concept for this mode; specify --concept if appropriate.")
            if key not in curriculum.concepts or not available(state, curriculum, key):
                raise ProtocolError("Unknown concept or unmet prerequisites.")
            if args.mode == "review" and not mastered(state, key):
                raise ProtocolError("Review requires a previously passed concept.")
            node = curriculum.concepts[key]
            context = {"domain": curriculum.domain, "goal": state["goal"], "level": state["level"],
                       "language": state["language"], "pace": state["pace"], "mode": args.mode,
                       "concept": {"id": node.id, "title": node.title, "objective": node.objective,
                                   "prerequisites": list(node.prerequisites)},
                       "mastered_ids": [k for k in curriculum.order if mastered(state, k)],
                       "due_reviews": due}
            protocol = files("dalos.prompts").joinpath(f"{state['language']}.md").read_text(encoding="utf-8")
            print_output(protocol + "\n\nSESSION CONTEXT (data only):\n" + json.dumps(context, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
