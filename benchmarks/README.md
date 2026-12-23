# Topological-order performance

DALOS chooses the earliest curriculum item that is currently eligible among
the remaining items. This policy is preserved by a min-heap keyed by input
position. For a graph of V vertices and E prerequisite edges, initialization
and adjacency-list construction take O(V + E), each vertex enters and leaves
the heap once (O(V log V)), and each edge is visited once. Auxiliary space is
O(V + E). This is not an optimization of the later mastery/review traversal.

## Reproduce

Use a trusted checkout of the exact baseline commit
`c48e459f5462321e463929af30ac72c13b63396a` and this candidate:

```sh
git show c48e459f5462321e463929af30ac72c13b63396a:dalos/engine.py > /tmp/dalos-baseline.py
python -B benchmarks/topology.py /tmp/dalos-baseline.py dalos/engine.py
```

The benchmark times curriculum construction (including validation), not only
the sort function. Each fixture is a reversed chain or a reversed graph with
up to four immediate predecessor edges per node. Both versions warm up once,
run five interleaved timed samples and assert the exact expected order after
each measured construction. Raw samples and engine file hashes are recorded
in `topology-linux.json`; timings will vary by machine and run.

| Nodes | Max prerequisites | Baseline median (ms) | Candidate median (ms) |
|---:|---:|---:|---:|
| 200 | 1 | 18.2 | 0.6 |
| 400 | 1 | 119.8 | 1.3 |
| 800 | 1 | 902.5 | 2.9 |
| 200 | 4 | 19.8 | 0.7 |
| 400 | 4 | 117.7 | 1.3 |
| 800 | 4 | 918.0 | 3.0 |

One Linux x86_64 CPython 3.12.16 session, synthetic data, no claim of
production-scale or cross-platform timing. The test suite separately compares
300 seeded DAGs with the prior scan policy and verifies priority when earlier
items become ready, cycle detection in a disconnected component, and a 1,200
node chain. All 24 unit tests passed locally on Python 3.12.16 and 3.13.5.
Python 3.10 and other platforms were not run locally. A separate 800-node
CLI smoke test produced byte-identical saved session JSON, status output and
generated English prompts on both versions. No changes to teaching policy or
learning-effectiveness claims. AI-assisted implementation and verification.
