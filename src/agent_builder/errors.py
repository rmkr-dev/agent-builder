"""Errors raised while compiling or emitting an agent spec."""


class SpecError(ValueError):
    """Base error for spec parse / compile problems."""


class IncompleteSpecError(SpecError):
    """Spec is missing required fields; generation must refuse."""

    def __init__(self, gaps: list[str], message: str | None = None):
        self.gaps = list(gaps)
        super().__init__(message or "Incomplete spec")


class ValidationError(SpecError):
    """Graph or field validation failed."""

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__("\n".join(problems))
