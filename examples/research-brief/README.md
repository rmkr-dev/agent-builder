# research-brief

Canonical multilayer example:

planner → parallel specialists → join → critic → approval → finalizer

`web_search` is granted only to the two specialists. The critic loop is bounded (`max_iters: 2`). The human gate cannot be skipped.

Used by kernel tests in `tests/test_canonical_flow.py`.
