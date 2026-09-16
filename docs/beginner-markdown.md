# Beginner markdown

Write a file with these headings. The mother agent will still interview you if anything is vague.

```markdown
# Name
kebab-case-id

# Goal
One concrete sentence.

# Users
- Who uses it, and when

# Inputs
- field (type, required): meaning

# Outputs
- field (type, required): meaning

# Agents
- name: job

# Tools
- none
# or
- tool_name: granted to agent-a, agent-b

# Flow
1. first-agent
2. parallel join: agent-a, agent-b
3. joiner
4. critic loop (max 2), retry the parallel specialists
5. human approval
6. finalizer

# Approvals
- none
# or
- after critic, required: question the human must answer

# Hard limits
- max_steps: 40
- max_loops: 2
- tool_allowlist: none

# Done when
- Measurable condition
```

Worked examples:

- Simple series: [`examples/series-summarizer/spec.md`](../examples/series-summarizer/spec.md)
- Parallel + critic + approval: [`examples/research-brief/spec.md`](../examples/research-brief/spec.md)

You may put a YAML flow inside a fenced `yaml` block under `# Flow` if the numbered list is not enough.
