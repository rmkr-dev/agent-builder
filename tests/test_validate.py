import pytest

from agent_builder.errors import ValidationError
from agent_builder.parse_yaml import loads_yaml
from agent_builder.validate import list_problems, validate
from tests.helpers import spec_with_flow


def test_examples_validate():
    from agent_builder.parse_markdown import load_markdown
    from agent_builder.parse_yaml import load_yaml
    from tests.conftest import EXAMPLES

    for path in EXAMPLES.glob("*/spec.yaml"):
        validate(load_yaml(path))
    for path in EXAMPLES.glob("*/spec.md"):
        validate(load_markdown(path))


def test_unknown_agent_is_invalid():
    spec = spec_with_flow(
        {"writer": {"kind": "task", "agent": "ghost"}},
        "writer",
        agents=[{"name": "writer", "job": "write", "tools": []}],
    )
    assert any("unknown agent" in p for p in list_problems(spec))


def test_ungranted_cycle_without_bound_is_invalid():
    spec = spec_with_flow(
        {
            "a": {"kind": "task", "agent": "a", "next": "b"},
            "b": {"kind": "task", "agent": "b", "next": "a"},
        },
        "a",
        agents=[
            {"name": "a", "job": "a", "tools": []},
            {"name": "b", "job": "b", "tools": []},
        ],
    )
    problems = list_problems(spec)
    assert any("unbounded cycle" in p for p in problems)


def test_tool_grant_must_name_a_real_agent():
    spec = loads_yaml(
        """
name: demo-agent
goal: Deliver a measurable result for the listed user.
users: [analysts]
inputs: [{name: topic, type: string}]
outputs: [{name: brief, type: string}]
agents: [{name: writer, job: write the brief}]
tools: [{name: web_search, grants: [nobody]}]
flow: [writer]
approvals: []
hard_limits: {max_steps: 8, max_loops: 1, tool_allowlist: [web_search]}
done_when: [brief exists]
"""
    )
    with pytest.raises(ValidationError):
        validate(spec)


def test_required_approval_needs_human_gate():
    spec = loads_yaml(
        """
name: demo-agent
goal: Deliver a measurable result for the listed user.
users: [analysts]
inputs: [{name: topic, type: string}]
outputs: [{name: brief, type: string}]
agents: [{name: writer, job: write the brief}]
tools: []
flow: [writer]
approvals: [{after: writer, required: true, prompt: "go?"}]
hard_limits: {max_steps: 8, max_loops: 1, tool_allowlist: []}
done_when: [brief exists]
"""
    )
    problems = list_problems(spec)
    assert any("human_gate" in p for p in problems)
