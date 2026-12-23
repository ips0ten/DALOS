# Architecture

Two shapes were considered: a single prompt managing all instruction and state, or a small host-owned state engine plus provider-neutral prompts. The latter is selected for reproducibility, portability and testable state transitions. A full agent backend is deferred until the educational workflow is validated.

```mermaid
flowchart LR
    U[Learner / instructor] --> C[CLI]
    C --> E[Curriculum and assessment engine]
    E --> S[(Local JSON state)]
    C --> P[Prompt + selected session context]
    P --> M[External tutor, optional]
    M --> U
    U -->|Confirmed rubric and evidence| C
```

## Responsibilities

- `dalos/engine.py`: curriculum validation, topological ordering, prerequisite eligibility, pass decisions, review dates and stale dependency invalidation. Pure operations; no networking.
- `dalos/cli.py`: parsing, local JSON persistence with atomic replacement, CLI error handling, context projection and prompt rendering. One writer per session; concurrency locking is out of scope.
- `dalos/prompts/`: Arabic and English tutoring policy; no external authority or secrets. Model output is advisory.
- `examples/`: illustrative, unvalidated curricula. IDs represent a bounded concept, not every fact in a subject.

## Invariants

A curriculum has unique stable IDs, known prerequisite references and no dependency cycles. The topological order uses a priority queue keyed by input position: newly eligible earlier items take precedence over later items. It retains the previous deterministic order while avoiding repeated full scans. See [the reproducible performance benchmark](../benchmarks/README.md). A concept can only be assessed or studied through the CLI if all transitive prerequisites pass. Assessment is human-confirmed, records an evidence note, and passes when all rubric dimensions are nonzero and total is at least five. A failed review clears the reviewed concept and dependent mastery flags; historical attempts remain. Successful reviews increment the interval stage up to 30 days. State is versioned and stored on the user's machine. The file is not tamper-proof and is not suitable as an official credential.

## Trust boundary

The learner chooses when and what to submit to an external model. The CLI prints only selected curriculum, goal, level, progress IDs and pace; it does not send assessment notes or run tools. User-edited state and curriculum are untrusted; validate shape but avoid using as executable instructions. Future network adapters should separate retrieval from control, enforce allowlists and quotas in code, and confirm consequential actions. Prompt constraints alone are not a security boundary.
