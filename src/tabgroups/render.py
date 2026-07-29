"""Renderers for a tab-groups *document* — terminal tree, Markdown, HTML, CSV.

A document is the structure the export parser produces and `classify` reuses;
its shape is the `Document` / `Group` / `Tab` TypedDicts below. These renderers
are shared by the `export`, `classify` and `render` subcommands; the last one
lives here too, since it is nothing but "read a document back and emit it".
"""

import csv
import html
import json
import sys
import tempfile
from enum import StrEnum
from pathlib import Path
from typing import IO, Annotated, NotRequired, TypedDict

import typer
from pydantic import TypeAdapter, ValidationError
from rich.console import Console
from rich.text import Text
from rich.tree import Tree

err = Console(stderr=True)


class Tab(TypedDict):
    """One saved tab: its title, URL, and originating window. Only the exporter
    knows the window; nothing renders it, so it may be absent or null."""

    title: str
    url: str
    window: NotRequired[int | None]


class Group(TypedDict):
    """A named, colored group of tabs. `token` is the SNSS group id, present only
    on exported documents (classify regroups by topic and omits it)."""

    name: str
    color: str
    tabs: list[Tab]
    token: NotRequired[str]


class Document(TypedDict):
    """A whole export/classification: just its groups — the group/tab counts are
    derived on demand by `_counts`, never stored. `version` (SNSS file version)
    and `browser` are set by the exporter only."""

    groups: list[Group]
    version: NotRequired[int]
    browser: NotRequired[str]


# Validator for documents read back off disk (see `load_document`); documents
# built in-process by `export` / `classify` are already typed and skip it.
_DOCUMENT = TypeAdapter(Document)


class Format(StrEnum):
    """Output format shared by the `export` and `classify` subcommands."""

    tree = "tree"
    md = "md"
    json = "json"
    html = "html"
    csv = "csv"
    all = "all"


# Chromium tab_groups::TabGroupColorId order — the canonical color-name space
# shared by the SNSS parser (which decodes the ids), these renderers, and the
# classify palette.
COLORS = {
    0: "grey",
    1: "blue",
    2: "red",
    3: "yellow",
    4: "green",
    5: "pink",
    6: "purple",
    7: "cyan",
    8: "orange",
}

# rich styles for each Chromium group color
RICH_STYLE = {
    "grey": "grey50",
    "blue": "blue",
    "red": "red",
    "yellow": "yellow",
    "green": "green",
    "pink": "magenta",
    "purple": "medium_purple",
    "cyan": "cyan",
    "orange": "dark_orange",
}

# CSS colors for the HTML renderer's chips
_CSS_COLOR = {
    "grey": "#9aa0a6",
    "blue": "#1a73e8",
    "red": "#d93025",
    "yellow": "#f9ab00",
    "green": "#188038",
    "pink": "#d01884",
    "purple": "#9334e6",
    "cyan": "#007b83",
    "orange": "#e8710a",
}


def _title(d: Document) -> str:
    b = d.get("browser")
    return f"{b.capitalize()} Tab Groups" if b else "Tab Groups"


def _counts(d: Document) -> str:
    """The "N groups, M tabs" roll-up, counted from `groups` every time so a
    hand-edited document can't carry stale totals."""
    tabs = sum(len(g["tabs"]) for g in d["groups"])
    return f"{len(d['groups'])} groups, {tabs} tabs"


def render_md(d: Document) -> str:
    out = [f"# {_title(d)} — {_counts(d)}\n"]
    for i, g in enumerate(d["groups"], 1):
        name = g["name"] or "(untitled)"
        out.append(f"## {i}. {name}  `[{g['color']}]`  · {len(g['tabs'])} tabs\n")
        for t in g["tabs"]:
            title = t["title"] or "(no title)"
            out.append(f"- [{title}]({t['url']})")
        out.append("")
    return "\n".join(out)


def render_html(d: Document) -> str:
    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        f"<title>{_title(d)}</title><style>",
        "body{font:14px/1.5 -apple-system,system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem}",
        "h1{font-size:1.4rem}h2{margin-top:1.6rem;font-size:1.05rem;border-bottom:1px solid #ddd;padding-bottom:.3rem}",
        ".chip{display:inline-block;width:.7em;height:.7em;border-radius:50%;margin-right:.4em;vertical-align:middle}",
        "ul{padding-left:1.2rem}a{text-decoration:none;color:#1a56db}a:hover{text-decoration:underline}",
        ".count{color:#888;font-weight:normal;font-size:.85em}</style></head><body>",
        f"<h1>{_title(d)} — {_counts(d)}</h1>",
    ]
    for i, g in enumerate(d["groups"], 1):
        name = html.escape(g["name"] or "(untitled)")
        col = _CSS_COLOR.get(g["color"], "#9aa0a6")
        parts.append(
            f"<h2><span class='chip' style='background:{col}'></span>{i}. {name} "
            f"<span class='count'>[{g['color']}] · {len(g['tabs'])}</span></h2><ul>"
        )
        for t in g["tabs"]:
            title = html.escape(t["title"] or t["url"])
            url = html.escape(t["url"], quote=True)
            parts.append(f"<li><a href='{url}'>{title}</a></li>")
        parts.append("</ul>")
    parts.append("</body></html>")
    return "".join(parts)


def render_csv(d: Document, fh: IO[str]) -> None:
    w = csv.writer(fh)
    w.writerow(["group", "color", "title", "url"])
    for g in d["groups"]:
        for t in g["tabs"]:
            w.writerow([g["name"], g["color"], t["title"], t["url"]])


def render_tree(d: Document, console: Console) -> None:
    root = Tree(
        Text(_title(d), style="bold") + Text(f" — {_counts(d)}", style="grey50")
    )
    for i, g in enumerate(d["groups"], 1):
        style = RICH_STYLE.get(g["color"], "white")
        label = (
            Text(f"{i}. ", style="grey50")
            + Text("● ", style=style)
            + Text(g["name"] or "(untitled)", style=style)
            + Text(f"  [{g['color']}] · {len(g['tabs'])}", style="grey50")
        )
        branch = root.add(label)
        for t in g["tabs"]:
            title = t["title"] or "(no title)"
            # clickable title (OSC 8 hyperlink) + dimmed url
            leaf = Text(title, style=f"link {t['url']}") + Text(
                f"  {t['url']}", style="grey39"
            )
            branch.add(leaf)
    console.print(root)


# The concrete, single-stream formats (everything except `tree` and `all`), in
# the order `write_all_formats` emits files.
_FILE_FORMATS = (Format.md, Format.json, Format.html, Format.csv)


def render_to(d: Document, fmt: Format, fh: IO[str]) -> None:
    """Render `d` to a text stream in one concrete format (md/html/json/csv).
    `tree` and `all` are not single-stream formats and are rejected."""
    match fmt:
        case Format.md:
            fh.write(render_md(d))
        case Format.html:
            fh.write(render_html(d))
        case Format.json:
            json.dump(d, fh, ensure_ascii=False, indent=2)
        case Format.csv:
            render_csv(d, fh)
        case Format.tree | Format.all:
            raise ValueError(f"{fmt} is not a single-stream format")


def write_all_formats(d: Document, out_dir: Path, stem: str) -> None:
    """Write `d` as `<stem>.md/.json/.html/.csv` into out_dir (created if needed).

    Each file is rendered to a freshly created sibling temp file and renamed
    over its destination, so a failed render can never leave a half-written one
    behind — `render` writes the very JSON it just read, and that copy may be
    the only one left of a session whose tabs are already closed."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for fmt in _FILE_FORMATS:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=out_dir,
            prefix=f".{stem}.",
            suffix=f".{fmt.value}",
            delete=False,
        ) as fh:
            tmp = Path(fh.name)
            try:
                render_to(d, fmt, fh)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
        tmp.replace(out_dir / f"{stem}.{fmt.value}")


def emit(d: Document, fmt: Format, out_dir: Path, stem: str, err: Console) -> None:
    """Emit `d` in `fmt` — the output dispatch shared by `export` and `classify`:
    `tree` draws to the terminal, `all` writes the four file formats as
    `<stem>.<ext>` into out_dir (announced on `err`), and every other format
    streams to stdout."""
    match fmt:
        case Format.tree:
            render_tree(d, Console())
        case Format.all:
            write_all_formats(d, out_dir, stem)
            err.print(
                f"[green]wrote[/] {stem}.md/json/html/csv into [bold]{out_dir}/[/]"
            )
        case _:
            render_to(d, fmt, sys.stdout)


def load_document(path: Path) -> Document:
    """Read a document back from an export/classify JSON file.

    The file is expected to be hand-edited, so it gets validated against the
    `Document` shape up front: the renderers index group/tab keys directly, and
    a typo should be a one-line message, not a traceback halfway through a
    render."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        err.print(f"[red]error:[/] cannot read {path}: {e}")
        raise typer.Exit(1) from e
    try:
        return _DOCUMENT.validate_python(raw)
    except ValidationError as e:
        err.print(f"[red]error:[/] {path} is not a tab-groups document:")
        for detail in e.errors()[:5]:
            err.print(
                f"  {'.'.join(map(str, detail['loc'])) or '(root)'}: {detail['msg']}"
            )
        raise typer.Exit(1) from e


def render_json(
    json_file: Annotated[
        Path,
        typer.Argument(
            exists=True,
            dir_okay=False,
            help="A tabgroups.json written by `export` or `classify apply`.",
        ),
    ],
    fmt: Annotated[
        Format,
        typer.Option("--format", "-f", help="Output format; 'all' writes files."),
    ] = Format.all,
    out_dir: Annotated[
        Path | None,
        typer.Option(help="Output directory when --format all [default: alongside]."),
    ] = None,
) -> None:
    """Re-render an already-exported tab-groups JSON into the other formats.

    Useful once the tabs are closed and the browser session is gone: the JSON is
    the durable copy, so edit it by hand and refresh the md/html/csv beside it.
    With --format all and the default --out-dir this rewrites the input JSON too,
    with identical content.
    """
    emit(
        load_document(json_file), fmt, out_dir or json_file.parent, json_file.stem, err
    )
