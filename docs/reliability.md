# Reliability

Generated agents must stay consistent even when a host model wants to improvise.

## Traces

Every node enter/exit, tool call, route, retry, join, approve, and reject is recorded. The kernel never has a "quiet" mode. Hosts write the same events to `traces.jsonl`.

## Tool allowlists

An agent may call a tool only if:

1. The tool exists in `tools`
2. That agent is in `tools[].grants` (or `agents[].tools`)
3. The tool is in `hard_limits.tool_allowlist` when that list is non-empty

Ungranted calls raise `ToolNotGranted`.

## Schema

Declared inputs are checked before the first node. Declared outputs are checked after the last node.

## Budgets

`max_steps` counts every node entry, including parallel branches and nested walks.

`max_loops` bounds critic retries, supervisor dispatches, and `loop` nodes.

Unbounded cycles in the spec fail validation.

## Human gates

A `human_gate` must receive `{approved: true}` from the human adapter. Auto-continue is forbidden in host playbooks. Tests include a reject path.

## No skipped critic

If the spec has a critic, the generated playbook and kernel both run it. Generated tests assert every node id is entered on an echo walk.

## No live model in CI

Kernel tests use scripted agents. Example specs are compiled and validated without network calls.
