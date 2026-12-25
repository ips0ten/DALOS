# DALOS

**Deep Adaptive Learning and Omnidisciplinary Study** · A model-agnostic tutoring protocol by Ten.

[العربية](README.ar.md) · [Research rationale](docs/research.md) · [Architecture](docs/architecture.md) · [Evaluation](docs/evaluation.md)

**Status:** v0.1.0 prototype. DALOS combines reusable Arabic and English tutor prompts with a local, deterministic learning-state engine. It is not a trained model, an LMS, or a clinically validated teaching intervention. No API key is required for the CLI; an external chat model is optional and not included.

## Why DALOS?

Deep instruction should be accurate, staged, and responsive to actual evidence of understanding. A long prompt alone cannot reliably enforce prerequisites or maintain progress across sessions. DALOS separates teaching policy from state and makes advancement explicit and auditable.

| Capability | Implementation |
| --- | --- |
| Research-informed tutoring | Bilingual prompts with source verification rules, layered explanations, and formative feedback |
| Curriculum | User-approved directed acyclic prerequisite graph |
| Progress | Human-confirmed accuracy, reasoning and transfer scores; prerequisite gate |
| Retention | Local due dates using a configurable-in-code heuristic schedule |
| Pace | Slow, normal, fast; review and deep-dive prompt modes |
| Portability | Local JSON state, no telemetry or network calls in the engine |

## Quick start

**Prompt-only:** copy [Arabic](dalos/prompts/ar.md) or [English](dalos/prompts/en.md) into the instruction field of a compatible assistant. If the platform only supports chat messages, paste it as an ordinary prompt; adherence is not guaranteed. Ask for a curriculum and approve it before studying.

**CLI:** Python 3.10+; from the repository root, no installation is required:

```bash
python -m dalos init examples/python-foundations.json --goal "Write and test small Python programs" --level beginner --language en
python -m dalos status
python -m dalos prompt
```

When redirected to a file or pipe, successful session-command output (including Arabic text and JSON) uses UTF-8, independent of Python’s configured stdout encoding. Non-Unicode bytes in a POSIX session path are escaped in the redirected creation message. Interactive terminals, embedded text streams, help and error messages retain their usual text output behavior. Copy the printed prompt to your tutor. After completing its checkpoint, confirm each score with the learner/instructor and record it:

```bash
python -m dalos assess values --accuracy 2 --reasoning 2 --transfer 1 --evidence "Predicted evaluation and explained type mismatch in a new example"
python -m dalos status
python -m dalos pace slow
python -m dalos prompt --mode deep_dive --concept control
python -m dalos prompt --mode review --concept values
python -m dalos review values --accuracy 2 --reasoning 2 --transfer 2 --evidence "Solved an unfamiliar expression independently"
```

An explicit review can be requested before its due date. With no concept selected, review mode selects the first due eligible review. Use `--state path/to/session.json` **before** the command for a different session. `pip install .` optionally provides the `dalos` executable. State is local, and `.dalos/` is ignored by Git. Do not store secrets or sensitive learner details in notes or share them with a model.

## Custom curricula

See [example JSON](examples/python-foundations.json). Each concept has an ID, title, measurable objective and prerequisite IDs. The engine rejects duplicate IDs, unknown prerequisites, cycles, and premature assessment. An instructor or learner must review any AI-generated curriculum before using it. Evidence scores are a practical convention, not an objectively calibrated measure of mastery. A failed review clears dependent pass flags conservatively while retaining the audit log.

## Test locally

```bash
python -m unittest discover -s tests -v
```

The CI workflow runs the tests on Python 3.10 and 3.12 after publication. No claims are made about model-level compliance or learning gains; the manual evaluation protocol describes how to test these separately.

## Repository publication

For a new public repository using the authorized GitHub account, first review the MIT license and code. Install/authenticate GitHub CLI (`gh auth login`) and check `gh auth status`. Then from the root:

```bash
git init -b stable
git add .
git commit -m "Initial DALOS prototype"
gh repo create ips0ten/DALOS --public --source=. --remote=origin --push
```

Confirm the remote default branch in GitHub settings. Alternatively create an empty repository through GitHub's web UI and push the local `stable` branch. This archive is not evidence of publication or a GitHub release.

## Roadmap

- Provider adapters with explicit permissions, quotas and structured outputs.
- Validated model-grading workflow, adversarial tests and citation checks.
- Multi-session interface and privacy-aware retention controls.
- Pilot study comparing learning gains and delayed retention with a baseline tutor.

See [CONTRIBUTING.md](CONTRIBUTING.md) and [LICENSE](LICENSE). The MIT license applies to original project material, not cited sources or third-party models. Research papers are linked, not redistributed.
