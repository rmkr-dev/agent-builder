from agent_builder.kernel.adapters import Adapters, AutoApprove, RegistryTools, ScriptedAgentAdapter
from agent_builder.kernel.runner import GraphRunner
from agent_builder.parse_yaml import load_yaml
from tests.conftest import EXAMPLES


def test_canonical_planner_parallel_join_critic_approval_finalizer():
    spec = load_yaml(EXAMPLES / "research-brief" / "spec.yaml")
    calls = {"critic": 0}

    def critic(payload, state, tools):
        calls["critic"] += 1
        if calls["critic"] == 1:
            return {"pass": False, "score": 2, "notes": "need more sources"}
        return {"pass": True, "score": 5, "notes": "ready"}

    def search(payload):
        return {"hits": ["source-1", "source-2", "source-3"]}

    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "planner": [{"output": {"clusters": ["A", "B"]}}],
                "specialist-a": [
                    {
                        "output": "notes-a",
                        "tool_calls": [{"name": "web_search", "payload": {"q": "A"}}],
                    }
                ],
                "specialist-b": [
                    {
                        "output": "notes-b",
                        "tool_calls": [{"name": "web_search", "payload": {"q": "B"}}],
                    }
                ],
                "joiner": [{"output": "outline"}],
                "critic": [critic],
                "finalizer": [{"output": "brief with three citations"}],
            }
        ),
        tools=RegistryTools({"web_search": search}),
        human=AutoApprove(),
    )
    result = GraphRunner().run(spec, {"topic": "agent reliability"}, adapters)
    assert result.ok
    entered = [e.node_id for e in result.traces if e.event == "enter"]
    assert entered[0] == "planner"
    assert "specialist-a" in entered and "specialist-b" in entered
    assert "joiner" in entered
    assert "critic" in entered
    assert "approve" in entered
    assert entered[-1] == "finalizer"
    assert any(e.event == "join" for e in result.traces)
    assert any(e.event == "retry" for e in result.traces if e.node_id == "critic")
    assert any(e.event == "approve" for e in result.traces)
    assert any(e.event == "tool" for e in result.traces)
    assert result.output["brief"] == "brief with three citations"
    assert calls["critic"] == 2
    # After retry, specialists ran again, so tool traces exist.
    tool_events = [e for e in result.traces if e.event == "tool"]
    assert len(tool_events) >= 2
