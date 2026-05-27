"""Compatibility module.

The runtime entrypoint intentionally uses only the Python standard library:

    python -m app.server
"""

from .server import main, run


__all__ = ["main", "run"]
