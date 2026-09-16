import subprocess
import sys

import pytest

from agent_builder.errors import IncompleteSpecError
from agent_builder.generate import emit, load_and_emit
from agent_builder.interview import refuse_message
from agent_builder.parse_yaml import loads_yaml
from tests.conftest import EXAMPLES


def test_generate_refuses_incomplete(tmp_path):
    spec = loads_yaml("name: x\ngoal: short\n")
    with pytest.raises(IncompleteSpecError) as err:
        emit(spec, tmp_path / "out")
    assert str(err.value).startswith("REFUSING TO GENERATE.") or refuse_message(err.value.gaps).startswith(
        "REFUSING TO GENERATE."
    )


def test_emit_series_is_standalone_and_tested(tmp_path):
    dest = load_and_emit(EXAMPLES / "series-summarizer" / "spec.yaml", tmp_path / "series-summarizer")
    assert (dest / "kernel" / "runner.py").is_file()
    assert (dest / "spec.json").is_file()
    assert (dest / "AGENTS.md").is_file()
    assert (dest / ".claude-plugin" / "plugin.json").is_file()
    assert (dest / "agents" / "series-summarizer.md").is_file()
    assert (dest / ".github" / "agents" / "series-summarizer.agent.md").is_file()
    assert (dest / "tests" / "test_graph.py").is_file()
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(dest / "tests")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_emit_research_brief_from_markdown(tmp_path):
    dest = load_and_emit(EXAMPLES / "research-brief" / "spec.md", tmp_path / "research-brief")
    assert (dest / "spec.md").is_file()
    assert (dest / "kernel" / "adapters.py").is_file()
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(dest / "tests")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_copied_kernel_has_no_mother_import(tmp_path):
    dest = load_and_emit(EXAMPLES / "series-summarizer" / "spec.yaml", tmp_path / "series-summarizer")
    for path in (dest / "kernel").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "agent_builder" not in text
