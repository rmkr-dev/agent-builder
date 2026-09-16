from agent_builder.interview import find_gaps, refuse_message
from agent_builder.parse_yaml import loads_yaml
from agent_builder.spec import SPEC_FIELDS, normalize


def test_complete_yaml_has_no_gaps():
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
approvals: []
hard_limits: {max_steps: 8, max_loops: 1, tool_allowlist: []}
done_when: [brief exists]
"""
    )
    assert find_gaps(spec) == []


def test_missing_fields_are_listed_exactly():
    spec = normalize({"name": "demo-agent", "goal": "short"})
    spec["present"] = ["name"]
    gaps = find_gaps(spec)
    from agent_builder.interview import FIELD_PROMPTS

    for field in SPEC_FIELDS:
        if field == "name":
            continue
        assert FIELD_PROMPTS[field] in gaps


def test_refuse_template():
    text = refuse_message(["Tools: say none or name grants."])
    assert text.startswith("REFUSING TO GENERATE.")
    assert "I will not invent the missing pieces." in text
    assert "- Tools: say none or name grants." in text
    assert "Answer every missing item" in text


def test_tool_without_grant_is_a_gap():
    spec = loads_yaml(
        """
name: demo-agent
goal: Deliver a measurable result for the listed user.
users: [analysts]
inputs: [{name: topic, type: string}]
outputs: [{name: brief, type: string}]
agents: [{name: writer, job: write the brief}]
tools: [{name: web_search, grants: []}]
flow: [writer]
approvals: []
hard_limits: {max_steps: 8, max_loops: 1, tool_allowlist: []}
done_when: [brief exists]
"""
    )
    gaps = find_gaps(spec)
    assert any("web_search" in g for g in gaps)
