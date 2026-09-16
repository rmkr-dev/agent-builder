"""Library entry. Hosts should import functions; this is not a CLI product."""

from .generate import emit, load_and_emit

__all__ = ["emit", "load_and_emit"]
