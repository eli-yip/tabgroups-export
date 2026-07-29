"""`tabgroups serve` — hand the HTML render of an exported JSON to a browser
over a local port, instead of writing an .html file and opening it.
"""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from .render import load_document, render_html

err = Console(stderr=True)


def serve(
    json_file: Annotated[
        Path,
        typer.Argument(
            exists=True,
            dir_okay=False,
            help="A tabgroups.json written by `export` or `classify apply`.",
        ),
    ],
    port: Annotated[
        int, typer.Option("--port", "-p", help="Port to listen on.")
    ] = 8889,
) -> None:
    """Serve an exported tab-groups JSON as HTML on http://127.0.0.1:8889.

    The file is re-read on every request, so a hand edit shows up on reload.
    """
    # Imported here so the other subcommands don't pay fastapi's import cost.
    import uvicorn
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import HTMLResponse

    load_document(json_file)

    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @api.get("/", response_class=HTMLResponse)
    def index() -> str:
        try:
            return render_html(load_document(json_file))
        except typer.Exit:
            raise HTTPException(503, f"{json_file} is no longer a readable document")

    err.print(f"[green]serving[/] {json_file} at [bold]http://127.0.0.1:{port}[/]")
    uvicorn.run(api, host="127.0.0.1", port=port, log_level="warning")
