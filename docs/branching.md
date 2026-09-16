# Branching

Branching is a real graph in the kernel, not prose.

## Fan-out / join

```yaml
- id: specialists
  kind: parallel
  join: all   # or any
  branches: [specialist-a, specialist-b]
```

`join: all` fails if any branch fails. `join: any` continues with the first success.

## Supervisor / workers

```yaml
- kind: supervisor
  agent: boss
  workers: [w1, w2]
  max_dispatch: 4
```

The supervisor agent returns `{worker: "w1"}` or `{halt: true}`. Dispatch is bounded.

## Critic loop

```yaml
- kind: critic
  agent: critic
  max_iters: 2
  retry: specialists
```

A failed verdict jumps to `retry` and walks `next` pointers back into the critic. Exhausting `max_iters` fails the run.

## Conditional router

```yaml
- kind: router
  agent: router
  routes:
    ok: finalize
    retry: specialists
    default: finalize
```

Or `state_key: memory.route` instead of an agent.

## Human gate

```yaml
- kind: human_gate
  prompt: Approve release?
  on_reject: fail
```

Silence is not approval. Tests cover reject-stops-run.

## Nested sub-agent

```yaml
- kind: nested
  spec:
    name: inner
    goal: ...
    # full spec with its own flow.start
  input_from: inputs
  output_as: inner
```

## Series

String items in a flow list become `task` nodes with `next` pointing at the following item.

Canonical pattern used in tests:

planner → parallel specialists → join → critic → approval → finalizer
