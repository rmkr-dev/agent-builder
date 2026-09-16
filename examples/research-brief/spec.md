# Name
research-brief

# Goal
Produce a cited one-page research brief that a busy analyst can trust.

# Users
- Analysts who need a short, sourced brief
- Leads who approve the brief before it is shared

# Inputs
- topic (string, required): subject to research

# Outputs
- brief (string, required): markdown brief with citations

# Agents
- planner: split the topic into two research clusters
- specialist-a: research cluster A and collect sources
- specialist-b: research cluster B and collect sources
- joiner: merge specialist notes into one outline
- critic: score the outline for coverage and source quality
- finalizer: write the one-page brief

# Tools
- web_search: granted to specialist-a, specialist-b

# Flow
1. planner
2. parallel join: specialist-a, specialist-b
3. joiner
4. critic loop (max 2), retry the parallel specialists
5. human approval
6. finalizer

# Approvals
- after critic, required: Approve the brief before the finalizer runs.

# Hard limits
- max_steps: 40
- max_loops: 2
- tool_allowlist: web_search

# Done when
- Brief has at least three citations
- Critic score is at least 4
- A human approved the outline
