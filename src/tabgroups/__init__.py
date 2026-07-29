"""`tabgroups` — read a Chromium browser's tab groups and export or classify them.

A single CLI entry point with subcommands:
- `tabgroups export` — parse the on-disk session file → tree / md / json / html / csv.
- `tabgroups render` — re-render an exported JSON into the other formats.
- `tabgroups serve` — serve an exported JSON as HTML on a local port.
- `tabgroups classify` — re-group an export by topic with an LLM (discover + run).
"""

from .cli import app, main

__all__ = ["app", "main"]
