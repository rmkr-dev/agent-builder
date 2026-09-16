# Pro YAML

Same ten fields as the markdown outline. This is the typed form.

```yaml
name: research-brief
goal: Produce a cited one-page research brief that a busy analyst can trust.
users:
  - Analysts who need a short, sourced brief
inputs:
  - name: topic
    type: string
    required: true
outputs:
  - name: brief
    type: string
    required: true
agents:
  - name: planner
    job: split the topic into two research clusters
  - name: specialist-a
    job: research cluster A
  - name: specialist-b
    job: research cluster B
  - name: joiner
    job: merge notes
  - name: critic
    job: score coverage
  - name: finalizer
    job: write the brief
tools:
  - name: web_search
    grants: [specialist-a, specialist-b]
flow:
  - planner
  - id: specialists
    kind: parallel
    join: all
    branches: [specialist-a, specialist-b]
  - joiner
  - kind: critic
    agent: critic
    max_iters: 2
    retry: specialists
  - id: approve
    kind: human_gate
    prompt: Approve the brief?
  - finalizer
approvals:
  - after: critic
    required: true
    prompt: Approve the brief?
hard_limits:
  max_steps: 40
  max_loops: 2
  tool_allowlist: [web_search]
done_when:
  - Brief has at least three citations
  - Critic score is at least 4
```

Full file: [`examples/research-brief/spec.yaml`](../examples/research-brief/spec.yaml)

You can also write `flow` as `{start, nodes}` if you want explicit pointers.

Node kinds: `task`, `parallel`, `loop`, `supervisor`, `router`, `human_gate`, `nested`, `critic`.
