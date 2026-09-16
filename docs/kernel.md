# Kernel

The kernel is a small Python 3.11+ graph runner owned by this project. It is copied into every generated agent.

Location in this repo: `src/agent_builder/kernel/`

It does not use LangGraph, LangChain, or CrewAI. It does not call a live model. Hosts and tests plug in adapters:

- **AgentAdapter** — `invoke(agent, job, payload, tools, state) -> dict`
- **ToolAdapter** — `call(name, payload) -> dict`
- **HumanAdapter** — `gate(node_id, prompt, payload) -> {approved, comment}`

## Capabilities covered by tests

- Sequential tasks
- Parallel fan-out and join (`all` / `any`)
- Bounded `loop`
- Supervisor dispatch
- Conditional `router`
- Human gate approve / reject
- Nested spec
- Critic retry then pass
- Tool allowlist
- Input schema
- Step budget
- Traces on success and failure

Canonical integration test: `tests/test_canonical_flow.py`

## Running it

From a generated agent directory (tests/CI):

```python
import json
from pathlib import Path
from kernel.runner import GraphRunner
from kernel.adapters import Adapters, EchoAgentAdapter, AutoApprove, RegistryTools

spec = json.loads(Path("spec.json").read_text(encoding="utf-8"))
result = GraphRunner().run(
    spec,
    {"topic": "example"},
    Adapters(agents=EchoAgentAdapter(), tools=RegistryTools(), human=AutoApprove()),
)
```

Live hosts replace `EchoAgentAdapter` with real worker invocations but must keep traces and allowlists.
