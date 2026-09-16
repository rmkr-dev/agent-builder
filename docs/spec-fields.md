# Spec fields

The interview, the beginner markdown headings, and the pro YAML keys are the same ten fields.

| Field | Markdown heading | YAML key | Complete when |
| --- | --- | --- | --- |
| Goal | `# Goal` | `goal` | One concrete sentence |
| Users | `# Users` | `users` | At least one named operator/situation |
| Inputs | `# Inputs` | `inputs` | Each input has name + type + required flag |
| Outputs | `# Outputs` | `outputs` | Each output has name + type + quality bar |
| Agents | `# Agents` | `agents` | Each worker has `name` + `job` |
| Tools | `# Tools` | `tools` | Each tool has grants, **or** the user said none |
| Flow | `# Flow` | `flow` | Every hop is named; branching is explicit |
| Approvals | `# Approvals` | `approvals` | Gates named, **or** the user said none |
| Hard limits | `# Hard limits` | `hard_limits` | `max_steps`, `max_loops`, `tool_allowlist` |
| Done when | `# Done when` | `done_when` | Conditions a test could fail |

Also required: **Name** (`# Name` / `name`) as a kebab-case directory/plugin id.

## Tools are grants

A tool that exists but is granted to nobody is incomplete. Write grants on the tool, on the agent, or both. The compiler unions them.

```yaml
tools:
  - name: web_search
    grants: [specialist-a, specialist-b]
agents:
  - name: specialist-a
    job: research cluster A
```

## Flow shapes

YAML may be a list (series, with typed items for branching) or `{start, nodes}`.

```yaml
flow:
  - planner
  - id: specialists
    kind: parallel
    join: all
    branches: [specialist-a, specialist-b]
  - joiner
  - id: critic
    kind: critic
    agent: critic
    max_iters: 2
    retry: specialists
  - id: approve
    kind: human_gate
    prompt: Approve the brief?
  - finalizer
```

Node kinds: `task`, `parallel`, `loop`, `supervisor`, `router`, `human_gate`, `nested`, `critic`.
