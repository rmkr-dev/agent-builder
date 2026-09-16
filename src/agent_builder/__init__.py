"""agent-builder library: parse, validate, and emit standalone agents.

This package is not a user-facing command-line product. Host agents
(Claude Code, Codex, Copilot) and tests import it directly.
"""

from .errors import IncompleteSpecError, SpecError, ValidationError
from .generate import emit
from .interview import find_gaps, refuse_message
from .parse_markdown import load_markdown
from .parse_yaml import load_yaml
from .spec import dumps_json, normalize
from .validate import validate

__all__ = [
    "IncompleteSpecError",
    "SpecError",
    "ValidationError",
    "dumps_json",
    "emit",
    "find_gaps",
    "load_markdown",
    "load_yaml",
    "normalize",
    "refuse_message",
    "validate",
]
__version__ = "1.0.0"
