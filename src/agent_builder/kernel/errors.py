"""Kernel guardrail failures. Copied unchanged into generated agents."""


class KernelError(Exception):
    """Base class for graph-runner failures."""


class GuardrailError(KernelError):
    """A hard rule was violated (allowlist, schema, missing route, ...)."""


class ToolNotGranted(GuardrailError):
    """An agent attempted a tool that was not explicitly granted."""


class SchemaError(GuardrailError):
    """Inputs or outputs failed the declared schema."""


class HumanRejected(KernelError):
    """A human gate returned not-approved and on_reject is fail."""


class BudgetExceeded(GuardrailError):
    """max_steps or max_loops was exhausted."""
