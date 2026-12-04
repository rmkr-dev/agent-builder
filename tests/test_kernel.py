from __future__ import annotations

import pytest

from agent_builder.kernel.adapters import (
    Adapters,
    AutoApprove,
    AutoReject,
    EchoAgentAdapter,
    RegistryTools,
    ScriptedAgentAdapter,
    ScriptedHuman,
)
from agent_builder.kernel.errors import BudgetExceeded, HumanRejected, SchemaError, ToolNotGranted
from agent_builder.kernel.runner import GraphRunner
from tests.helpers import spec_with_flow


def run(spec, inputs, adapters, **kwargs):
    return GraphRunner().run(spec, inputs, adapters, **kwargs)


def test_series_runs_in_order():
    spec = spec_with_flow(
        {
            "intake": {"kind": "task", "agent": "intake", "next": "writer"},
            "writer": {"kind": "task", "agent": "writer", "next": "formatter"},
            "formatter": {"kind": "task", "agent": "formatter"},
        },
        "intake",
        agents=[
            {"name": "intake", "job": "clean", "tools": []},
            {"name": "writer", "job": "draft", "tools": []},
            {"name": "formatter", "job": "shape", "tools": []},
        ],
        outputs=[{"name": "summary", "type": "string", "required": True}],
    )
    seen: list[str] = []

    def stamp(name):
        def _fn(payload, state, tools):
            seen.append(name)
            return {"output": name}

        return _fn

    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "intake": [stamp("intake")],
                "writer": [stamp("writer")],
                "formatter": [stamp("formatter")],
            }
        )
    )
    result = run(spec, {"topic": "notes"}, adapters)
    assert result.ok
    assert seen == ["intake", "writer", "formatter"]
    assert result.output == {"summary": "formatter"}
    assert [e.node_id for e in result.traces if e.event == "enter"] == ["intake", "writer", "formatter"]


def test_parallel_join_all():
    spec = spec_with_flow(
        {
            "fork": {"kind": "parallel", "branches": ["left", "right"], "join": "all", "next": "join"},
            "left": {"kind": "task", "agent": "left"},
            "right": {"kind": "task", "agent": "right"},
            "join": {"kind": "task", "agent": "join"},
        },
        "fork",
        agents=[
            {"name": "left", "job": "L", "tools": []},
            {"name": "right", "job": "R", "tools": []},
            {"name": "join", "job": "J", "tools": []},
        ],
    )
    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "left": [{"output": "L"}],
                "right": [{"output": "R"}],
                "join": [lambda payload, state, tools: {"output": sorted(state["nodes"]["fork"]["branches"])}],
            }
        )
    )
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    joined = {e.event for e in result.traces if e.node_id == "fork"}
    assert "join" in joined
    assert set(result.state["nodes"]["fork"]["branches"]) == {"left", "right"}


def test_parallel_join_any_survives_one_failure():
    spec = spec_with_flow(
        {
            "fork": {"kind": "parallel", "branches": ["left", "right"], "join": "any", "next": "join"},
            "left": {"kind": "task", "agent": "left"},
            "right": {"kind": "task", "agent": "right"},
            "join": {"kind": "task", "agent": "join"},
        },
        "fork",
        agents=[
            {"name": "left", "job": "L", "tools": []},
            {"name": "right", "job": "R", "tools": []},
            {"name": "join", "job": "J", "tools": []},
        ],
    )

    def boom(payload, state, tools):
        raise RuntimeError("left exploded")

    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "left": [boom],
                "right": [{"output": "R"}],
                "join": [{"output": "ok"}],
            }
        )
    )
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    assert "right" in result.state["nodes"]["fork"]["branches"]
    assert result.state["nodes"]["fork"]["errors"]


def test_critic_retries_then_passes():
    spec = spec_with_flow(
        {
            "writer": {"kind": "task", "agent": "writer", "next": "critic"},
            "critic": {"kind": "critic", "agent": "critic", "max_iters": 2, "retry": "writer", "next": "done"},
            "done": {"kind": "task", "agent": "done"},
        },
        "writer",
        agents=[
            {"name": "writer", "job": "draft", "tools": []},
            {"name": "critic", "job": "score", "tools": []},
            {"name": "done", "job": "finish", "tools": []},
        ],
    )
    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "writer": [{"output": "v1"}, {"output": "v2"}],
                "critic": [{"pass": False, "score": 1}, {"pass": True, "score": 5}],
                "done": [{"output": "ok"}],
            }
        )
    )
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    critic_events = [e.event for e in result.traces if e.node_id == "critic"]
    assert "retry" in critic_events
    writer_enters = [e for e in result.traces if e.node_id == "writer" and e.event == "enter"]
    assert len(writer_enters) == 2
    assert result.output["result"] == "ok"


def test_critic_exhausted_fails():
    spec = spec_with_flow(
        {
            "writer": {"kind": "task", "agent": "writer", "next": "critic"},
            "critic": {"kind": "critic", "agent": "critic", "max_iters": 2, "retry": "writer"},
        },
        "writer",
        agents=[
            {"name": "writer", "job": "draft", "tools": []},
            {"name": "critic", "job": "score", "tools": []},
        ],
    )
    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "writer": [{"output": "v"}],
                "critic": [{"pass": False, "score": 1}, {"pass": False, "score": 1}],
            }
        )
    )
    with pytest.raises(BudgetExceeded):
        run(spec, {"topic": "x"}, adapters)


def test_human_gate_approve_and_reject():
    spec = spec_with_flow(
        {
            "draft": {"kind": "task", "agent": "draft", "next": "gate"},
            "gate": {"kind": "human_gate", "prompt": "Ship it?", "next": "done"},
            "done": {"kind": "task", "agent": "done"},
        },
        "draft",
        agents=[
            {"name": "draft", "job": "d", "tools": []},
            {"name": "done", "job": "d", "tools": []},
        ],
        approvals=[{"after": "draft", "required": True, "prompt": "Ship it?"}],
    )
    ok = run(spec, {"topic": "x"}, Adapters(agents=EchoAgentAdapter(), human=AutoApprove()))
    assert ok.ok
    assert any(e.event == "approve" for e in ok.traces)
    with pytest.raises(HumanRejected):
        run(spec, {"topic": "x"}, Adapters(agents=EchoAgentAdapter(), human=AutoReject()))


def test_router_conditional():
    spec = spec_with_flow(
        {
            "router": {
                "kind": "router",
                "agent": "router",
                "routes": {"ok": "good", "bad": "ugly"},
            },
            "good": {"kind": "task", "agent": "good"},
            "ugly": {"kind": "task", "agent": "ugly"},
        },
        "router",
        agents=[
            {"name": "router", "job": "choose", "tools": []},
            {"name": "good", "job": "g", "tools": []},
            {"name": "ugly", "job": "u", "tools": []},
        ],
    )
    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "router": [{"route": "ok"}],
                "good": [{"output": "yes"}],
                "ugly": [{"output": "no"}],
            }
        )
    )
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    payload = result.output["result"]
    assert payload == "yes" or (isinstance(payload, dict) and payload.get("output") == "yes")
    assert any(e.event == "route" and e.payload.get("dest") == "good" for e in result.traces)


def test_supervisor_dispatches_workers():
    spec = spec_with_flow(
        {
            "boss": {
                "kind": "supervisor",
                "agent": "boss",
                "workers": ["w1", "w2"],
                "max_dispatch": 3,
            },
            "w1": {"kind": "task", "agent": "w1"},
            "w2": {"kind": "task", "agent": "w2"},
        },
        "boss",
        agents=[
            {"name": "boss", "job": "dispatch", "tools": []},
            {"name": "w1", "job": "one", "tools": []},
            {"name": "w2", "job": "two", "tools": []},
        ],
    )
    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "boss": [{"worker": "w1"}, {"worker": "w2"}, {"halt": True, "output": "done"}],
                "w1": [{"output": "one"}],
                "w2": [{"output": "two"}],
            }
        )
    )
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    workers = [e.payload.get("worker") for e in result.traces if e.event == "route"]
    assert workers == ["w1", "w2"]


def test_bounded_loop():
    spec = spec_with_flow(
        {
            "loop": {"kind": "loop", "body": "worker", "max_iters": 3, "until": "memory.stop", "next": "done"},
            "worker": {"kind": "task", "agent": "worker"},
            "done": {"kind": "task", "agent": "done"},
        },
        "loop",
        agents=[
            {"name": "worker", "job": "w", "tools": []},
            {"name": "done", "job": "d", "tools": []},
        ],
    )

    def work(payload, state, tools):
        state["memory"]["n"] = state["memory"].get("n", 0) + 1
        if state["memory"]["n"] >= 2:
            state["memory"]["stop"] = True
        return {"output": state["memory"]["n"]}

    adapters = Adapters(agents=ScriptedAgentAdapter({"worker": [work], "done": [{"output": "fin"}]}))
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    assert result.state["memory"]["n"] == 2
    retries = [e for e in result.traces if e.node_id == "loop" and e.event == "retry"]
    assert len(retries) == 2


def test_nested_sub_agent():
    inner = spec_with_flow(
        {"child": {"kind": "task", "agent": "child"}},
        "child",
        name="inner",
        agents=[{"name": "child", "job": "c", "tools": []}],
        inputs=[{"name": "topic", "type": "string", "required": True}],
        outputs=[{"name": "result", "type": "string", "required": True}],
    )
    spec = spec_with_flow(
        {
            "nest": {"kind": "nested", "spec": inner, "input_from": "inputs", "output_as": "inner", "next": "parent"},
            "parent": {"kind": "task", "agent": "parent"},
        },
        "nest",
        agents=[{"name": "parent", "job": "p", "tools": []}, {"name": "child", "job": "c", "tools": []}],
        # inner spec still declares its own inputs; pass the parent inputs through.
    )
    adapters = Adapters(
        agents=ScriptedAgentAdapter(
            {
                "child": [{"output": "nested-ok"}],
                "parent": [lambda payload, state, tools: {"output": state["memory"]["inner"]}],
            }
        )
    )
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok
    assert result.state["memory"]["inner"] == {"result": "nested-ok"}


def test_tool_allowlist_and_schema():
    spec = spec_with_flow(
        {"writer": {"kind": "task", "agent": "writer"}},
        "writer",
        agents=[{"name": "writer", "job": "w", "tools": ["web_search"]}],
        tools=[{"name": "web_search", "grants": ["writer"], "description": "search"}],
        hard_limits={"max_steps": 10, "max_loops": 1, "tool_allowlist": ["web_search"]},
    )
    tools = RegistryTools({"web_search": lambda payload: {"hits": ["a"]}})
    ok_agent = ScriptedAgentAdapter(
        {"writer": [{"output": "ok", "tool_calls": [{"name": "web_search", "payload": {"q": "x"}}]}]}
    )
    result = run(spec, {"topic": "x"}, Adapters(agents=ok_agent, tools=tools))
    assert result.ok
    assert any(e.event == "tool" for e in result.traces)
    bad = ScriptedAgentAdapter({"writer": [{"output": "x", "tool_calls": [{"name": "shell", "payload": {}}]}]})
    with pytest.raises(ToolNotGranted):
        run(spec, {"topic": "x"}, Adapters(agents=bad, tools=tools))
    with pytest.raises(SchemaError):
        run(spec, {}, Adapters(agents=EchoAgentAdapter()))


def test_step_budget():
    spec = spec_with_flow(
        {"a": {"kind": "task", "agent": "a", "next": "b"}, "b": {"kind": "task", "agent": "b"}},
        "a",
        agents=[{"name": "a", "job": "a", "tools": []}, {"name": "b", "job": "b", "tools": []}],
        hard_limits={"max_steps": 1, "max_loops": 1, "tool_allowlist": []},
    )
    with pytest.raises(BudgetExceeded):
        run(spec, {"topic": "x"}, Adapters(agents=EchoAgentAdapter()))


def test_traces_never_empty_on_failure():
    spec = spec_with_flow(
        {"gate": {"kind": "human_gate", "prompt": "no"}},
        "gate",
        agents=[],
        approvals=[{"after": "gate", "required": True, "prompt": "no"}],
    )
    spec["agents"] = [{"name": "noop", "job": "n", "tools": []}]
    result = run(spec, {"topic": "x"}, Adapters(agents=EchoAgentAdapter(), human=AutoReject()), raise_on_error=False)
    assert result.ok is False
    assert result.traces
    assert any(e.event == "reject" for e in result.traces)
    assert any(e.event == "fail" for e in result.traces)


def test_scripted_human_sequence():
    spec = spec_with_flow(
        {"gate": {"kind": "human_gate", "prompt": "?", "next": "done"}, "done": {"kind": "task", "agent": "done"}},
        "gate",
        agents=[{"name": "done", "job": "d", "tools": []}],
        approvals=[{"after": "gate", "required": True, "prompt": "?"}],
    )
    adapters = Adapters(agents=EchoAgentAdapter(), human=ScriptedHuman([{"approved": True, "comment": "yes"}]))
    result = run(spec, {"topic": "x"}, adapters)
    assert result.ok


def test_check_inputs_allows_extra_context_keys():
    spec = spec_with_flow(
        {"worker": {"kind": "task", "agent": "worker"}},
        "worker",
        agents=[{"name": "worker", "job": "w", "tools": []}],
        inputs=[{"name": "topic", "type": "string", "required": True}],
    )
    result = run(spec, {"topic": "x", "host_context": {"trace": True}}, Adapters(agents=EchoAgentAdapter()))
    assert result.ok
