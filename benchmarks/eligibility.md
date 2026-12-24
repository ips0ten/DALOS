# Validated prerequisite traversal: limited verification

This AI-assisted change replaces repeated transitive walks inside
validated engine operations with immediate-predecessor checks. Public
`available()` retains its original transitive semantics, including
arbitrary unvalidated states. No state schema, ordering or API changes.

## Correctness argument

A mastered set is valid only if every ancestor of every mastered node
is mastered. This is equivalent to every mastered node having every
immediate predecessor mastered: the forward implication is immediate;
the converse follows by induction on the acyclic topological order.
Thus, after validation, a node is eligible iff its direct predecessors
are mastered. A mastered node already satisfies eligibility, including
during due-review selection. Following an explicitly failed assessment,
the same direct check in topological order works because any stale
predecessor has already been cleared before processing its successors.
The helper is private and only used with those preconditions.

This reduces the prerequisite-consistency check from potentially
revisiting much of the DAG for every mastered node to scanning each
immediate edge at most once per pass. Curriculum validation, parsing,
dates, attempt log and topological sorting are separate costs. The
existing main topology algorithm can dominate runtime; this change
does not replace that algorithm.

## Verification

On Linux x86_64 with Python 3.12.16 and 3.13.5:

- Main baseline and candidate: 23/23 unit tests per tree/interpreter,
  including three new semantic regression tests. The deterministic
  independent graph oracle covers 320 mastery patterns across 16
  shuffled 12-node DAGs and failed reviews across 24 further DAGs.
  These regression tests intentionally also pass on the baseline.
- Applying the engine patch atop the separate stacked review versions
  of #2 (topology ordering), #3 (atomic persistence), and #4 (attempt
  validation) is clean; all 34/34 tests pass in each stacked variant
  on both interpreters. No merges are implied.
- An independent differential reviewer exhaustively enumerated all
  1,024 edge subsets of a fixed five-node topological order, with
  shuffled declaration order and all 32 mastery masks per graph.
  Each interpreter: 32,768 states (10,976 valid, 21,792 inconsistent),
  348,520 comparisons of public API outcomes and errors, including
  86,376 successful/failed assessment comparisons of exact mutated
  states; all matched.
- The independent CLI reviewer exercised an Arabic and English
  learning session (44 native CLI invocations per tree/interpreter).
  Exit codes, output and persisted state bytes matched, except the
  init stdout path intentionally excluded and stderr path normalized.
  Cases include completion, cascade, rejected premature assessment
  and invalid state. An additional distinct CLI panel compared 38
  actual paired commands per interpreter across main and stacked trees
  (stdout, stderr and state compared byte-for-byte).

Reproduce the included independent differential and CLI checks:

```sh
python -B benchmarks/eligibility-differential.py BASE_TREE CANDIDATE_TREE
python -B benchmarks/eligibility-cli.py BASE_TREE CANDIDATE_TREE
```

## Performance protocol and observations

The design and benchmark panel are frozen in
[eligibility-protocol.md](eligibility-protocol.md). Seven measured
balanced alternating old/new pairs per cell with a pseudorandom
initial order; two warm-up pairs. The benchmark asserts exact results
and unchanged state. It measures in-process `validate_session` and
the status-service computation (same operations as CLI status),
not process startup, file I/O, real learner data, or system-wide
throughput. The synthetic fixture uses complete or empty progress,
without historical attempt records.

The first pass took place while independent tests were running in
the environment; all original records are retained in the
`eligibility-initial-*.json` files. A second, planned quieter replay
started after those processes finished (other host load uncontrolled).
The table gives second-pass median status-computation durations in ms,
from [3.12 raw results](eligibility-linux-3.12.json) and
[3.13 raw results](eligibility-linux-3.13.json).

| Fixture | Main 3.12 old→new | Main 3.13 old→new | Stacked 3.12 old→new | Stacked 3.13 old→new |
|---|---:|---:|---:|---:|
| Complete chain (240) | 133.38→100.59 | 107.47→81.57 | 30.89→3.09 | 32.63→2.78 |
| Complete repeated diamond (241) | 161.18→105.91 | 107.14→79.67 | 33.38→3.09 | 34.93→3.00 |
| Complete independent nodes (240) | 25.22→25.98 | 24.87→25.61 | 2.52→2.34 | 2.31→2.30 |
| Empty chain (240) | 101.40→99.96 | 79.73→80.82 | 2.17→2.12 | 2.30→2.20 |

In these fixtures, main complete deep-graph status computation is
1.32–1.52× as fast; the larger improvement with the separate pending
topology optimization must not be attributed to this PR on main.
In the stacked comparison, the incremental deep-graph status
computation is 9.99–11.73× as fast because transitive walks dominate
after the independent topology optimization. Sparse/empty controls
are near baseline, including a small median slowdown on main's sparse
status and main's 3.13 empty-chain validation. These are single-host
exploratory observations, not a statistical population inference,
latency SLA, measured memory change or broad speed claim. No
Windows/macOS or real learner history was tested in this panel.

### Reproduction

Prepare four source trees. Baseline is main
`c48e459f5462321e463929af30ac72c13b63396a`; candidate adds only this
change. Separately apply the reviewed #2, #3 and #4 changes to the
same main baseline for stacked baseline, and apply this engine patch
to that tree for stacked candidate. The raw second-pass receipts
include SHA-256 for all four engine files; verify exact snapshots
before comparing measurements. The script accepts explicit paths and
emits JSON without embedding their absolute paths:

```sh
python -B benchmarks/eligibility.py \
  --baseline BASE_TREE --candidate CANDIDATE_TREE \
  --combined-base STACKED_BASE_TREE --combined-candidate STACKED_CANDIDATE_TREE \
  --output eligibility-local.json
```

The probe uses only the standard library and DALOS's local engine.
No network, real learner material or third-party code was introduced.
The benchmark is not peer-reviewed research.
