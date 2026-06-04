"""gpd-compute: a no-network sandboxed numeric oracle exposed as an MCP server.

The package evaluates agent-authored numeric expressions/evaluators at
caller-supplied sample points inside a restricted subprocess (no network, no
filesystem writes, bounded time/memory), and returns the per-point values plus
a stable content hash of the executed source. It has no awareness of any claim
or answer; it is a pure evaluation oracle.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
