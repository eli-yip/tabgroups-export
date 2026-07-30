"""`tabgroups serve` — hand the HTML render of an exported JSON to a browser
over a local port, instead of writing an .html file and opening it.

Serving is also what makes the render interactive: the page's read checkboxes
POST back here, and each toggle is written straight into the JSON file.
"""

import threading
from pathlib import Path
from typing import Annotated

import typer
from pydantic import BaseModel
from rich.console import Console

from .render import (
    Document,
    load_document,
    migrate_read,
    render_html,
    save_document,
)

err = Console(stderr=True)


class ReadUpdate(BaseModel):
    """One checkbox toggle. The tab is addressed by position, with `url` carried
    along so an edit to the file underneath us can't silently flag the wrong
    tab."""

    group: int
    tab: int
    url: str
    read: bool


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

    Groups fold, and each entry has a read checkbox that is saved back into the
    JSON file as you tick it. The file is re-read on every request, so a hand
    edit shows up on reload.
    """
    # Imported here so the other subcommands don't pay fastapi's import cost.
    import uvicorn
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import HTMLResponse

    doc = load_document(json_file)
    if migrated := migrate_read(doc):
        save_document(json_file, doc)
        err.print(f"[yellow]migrated[/] {json_file}: {migrated} tabs marked unread")

    # ponytail: one lock for the whole read-modify-write. Toggles are one user's
    # clicks, so contention is nil; per-file locks if that ever changes.
    lock = threading.Lock()

    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def read_document() -> Document:
        try:
            return load_document(json_file)
        except typer.Exit:
            raise HTTPException(503, f"{json_file} is no longer a readable document")

    @api.get("/", response_class=HTMLResponse)
    def index() -> str:
        return render_html(read_document())

    @api.post("/read")
    def set_read(update: ReadUpdate) -> ReadUpdate:
        with lock:
            doc = read_document()
            groups = doc["groups"]
            if not 0 <= update.group < len(groups):
                raise HTTPException(409, "document changed on disk, reload the page")
            tabs = groups[update.group]["tabs"]
            if not 0 <= update.tab < len(tabs) or tabs[update.tab]["url"] != update.url:
                raise HTTPException(409, "document changed on disk, reload the page")
            tabs[update.tab]["read"] = update.read
            save_document(json_file, doc)
        return update

    err.print(f"[green]serving[/] {json_file} at [bold]http://127.0.0.1:{port}[/]")
    uvicorn.run(api, host="127.0.0.1", port=port, log_level="warning")
