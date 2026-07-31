"""Top-level `tabgroups` command line: wires the feature subcommands into one
entry point. Business logic lives in the feature modules (`export`, `render`,
`serve`, `merge`, `classify`); this module only assembles them.
"""

import typer

from .classify import app as classify_app
from .export import export
from .merge import merge
from .render import render_json
from .serve import serve

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Read a Chromium browser's tab groups and export, re-render or classify them.",
)
app.command()(export)
app.command("render")(render_json)
app.command()(serve)
app.command()(merge)
app.add_typer(classify_app, name="classify")


def main() -> None:
    app()
