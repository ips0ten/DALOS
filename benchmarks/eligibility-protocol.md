# Frozen eligibility design and measurement
Baseline DALOS c48e459f5462321e463929af30ac72c13b63396a.
All curriculum shapes have validated acyclic topology and existing order.
If a mastery set is downward closed under immediate prerequisites,
then it is closed under transitive prerequisites; by induction over
topological order, invalid states are rejected iff a mastered concept
has an unmastered immediate predecessor. Once validation succeeds,
a candidate's transitive ancestors are mastered iff its immediate
prerequisites are mastered. During a failed review, scan in topological
order; previous predecessors have already had stale mastery cleared,
so checking immediate prerequisites produces identical cascade. Preserve
standalone available() for arbitrary unvalidated partial states.
Candidate changes validation, next_concept, due_reviews and assess
eligibility/invalidation, with no input format, ordering, schema,
public API change. Leave CLI and other open PRs untouched.

Before measurements compare full suite old/new, independent oracle
on deterministic random DAGs with shuffled insertion, arbitrary and
downward-closed progress patterns, due dates, same failure/success
assessment input, review cascade and state byte-equivalence. Actual
CLI status+prompt+review+status detect observable equivalence and
state serialization, on Python 3.12.16 and 3.13.5.

Performance: predeclare shape chain complete (240 nodes), repeated
diamonds complete (241 nodes), sparse independent complete (240),
chain empty (240). Compare validate_session and status service
(validate+next_concept+due_reviews) as in CLI. Combined #2/#3/#4 tree
as well as baseline/current main tree; 2 warmups per variant/scenario,
7 measured paired trials balanced alternating old/new order with
fixed initial seed. Compare per-cell medians and all results exact;
no extrapolation beyond synthetic Linux examples. Because old
topological construction can dominate, show full service timings on
main and combined separately, not speedup claims from microbenchmark
alone. Single process with modules independent; time perf_counter_ns.
