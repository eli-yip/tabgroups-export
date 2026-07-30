"""Renderers for a tab-groups *document* — terminal tree, Markdown, HTML, CSV.

A document is the structure the export parser produces and `classify` reuses;
its shape is the `Document` / `Group` / `Tab` TypedDicts below. These renderers
are shared by the `export`, `classify` and `render` subcommands, the last of
which lives here too.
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
    knows the window, so it may be absent or null. `read` is the reading state
    toggled by `serve`; absent means unread (see `migrate_read`)."""

    title: str
    url: str
    window: NotRequired[int | None]
    read: NotRequired[bool]


class Group(TypedDict):
    """A named, colored group of tabs. `token` is the SNSS group id, present only
    on exported documents (classify regroups by topic and omits it)."""

    name: str
    color: str
    tabs: list[Tab]
    token: NotRequired[str]


class Document(TypedDict):
    """A whole export/classification: its groups, plus `version` (SNSS file
    version) and `browser`, which only the exporter sets."""

    groups: list[Group]
    version: NotRequired[int]
    browser: NotRequired[str]


# Validator for documents read back off disk; see `load_document`.
_DOCUMENT = TypeAdapter(Document)


class Format(StrEnum):
    """Output format, shared by every subcommand that emits a document."""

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
    """The "N groups, M tabs" roll-up of `d`."""
    tabs = sum(len(g["tabs"]) for g in d["groups"])
    return f"{len(d['groups'])} groups, {tabs} tabs"


def render_md(d: Document) -> str:
    out = [f"# {_title(d)} — {_counts(d)}\n"]
    for i, g in enumerate(d["groups"], 1):
        name = g["name"] or "(untitled)"
        out.append(f"## {i}. {name}  `[{g['color']}]`  · {len(g['tabs'])} tabs\n")
        for t in g["tabs"]:
            title = t["title"] or "(no title)"
            box = "x" if t.get("read") else " "
            out.append(f"- [{box}] [{title}]({t['url']})")
        out.append("")
    return "\n".join(out)


_HTML_CSS = (
    "body{font:14px/1.5 -apple-system,system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem}"
    "h1{font-size:1.4rem}"
    "summary{margin-top:1.6rem;font-size:1.05rem;font-weight:600;cursor:pointer;"
    "border-bottom:1px solid #ddd;padding-bottom:.3rem}"
    ".chip{display:inline-block;width:.7em;height:.7em;border-radius:50%;margin-right:.4em;vertical-align:middle}"
    "ul{list-style:none;padding-left:1.2rem}li{margin:.15rem 0}"
    "input{margin-right:.5em;vertical-align:middle}"
    "a{text-decoration:none;color:#1a56db}a:hover{text-decoration:underline}"
    "li.read a{color:#9aa0a6;text-decoration:line-through}"
    ".count{color:#888;font-weight:normal;font-size:.85em}"
    "#status{position:fixed;right:1rem;bottom:1rem;background:#fdecea;color:#a50e0e;"
    "border-radius:4px;padding:.4rem .6rem;font-size:.85em}#status:empty{display:none}"
)

# Toggling a checkbox POSTs to `read` (relative, so it follows wherever the page
# is served from) and is rolled back if the write fails — which is what happens
# in a standalone .html file, where nothing is listening.
_HTML_JS = """
const tally = (d) => {
  const boxes = [...d.querySelectorAll('input')];
  d.querySelector('.done').textContent = boxes.filter(b => b.checked).length;
};
const paint = (box) => {
  box.closest('li').classList.toggle('read', box.checked);
  tally(box.closest('details'));
};
const reason = async (r) => {
  const body = (await r.text()).slice(0, 200);
  try { return JSON.parse(body).detail || body; } catch { return body || r.status; }
};
const save = async (box, read) => {
  const status = document.getElementById('status');
  try {
    const r = await fetch('read', {
      method: 'POST',
      headers: {'content-type': 'application/json'},
      body: JSON.stringify({
        group: +box.dataset.g, tab: +box.dataset.t,
        url: box.dataset.url, read: read,
      }),
    });
    if (!r.ok) throw new Error(await reason(r));
    status.textContent = '';
  } catch (err) {
    // Only roll back if no later click has already moved this box on.
    if (box.checked === read) { box.checked = !read; paint(box); }
    status.textContent = 'not saved — ' + err.message;
  }
};
// One write at a time, in click order. The server rewrites the whole document
// per toggle, so overlapping requests could otherwise land out of order and
// leave the file on an earlier state than the page shows. `save` never
// rejects, so a failure doesn't break the chain.
let queue = Promise.resolve();
document.addEventListener('change', (e) => {
  const box = e.target;
  if (box.tagName !== 'INPUT') return;
  paint(box);
  const read = box.checked;
  queue = queue.then(() => save(box, read));
});
"""


def render_html(d: Document) -> str:
    # `_title` carries the document's `browser` field, which is as
    # hand-editable as the group names and URLs escaped further down.
    title = html.escape(_title(d))
    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        f"<title>{title}</title><style>{_HTML_CSS}</style></head><body>",
        f"<h1>{title} — {_counts(d)}</h1>",
    ]
    for i, g in enumerate(d["groups"], 1):
        name = html.escape(g["name"] or "(untitled)")
        col = _CSS_COLOR.get(g["color"], "#9aa0a6")
        tabs = g["tabs"]
        done = sum(1 for t in tabs if t.get("read"))
        parts.append(
            f"<details open><summary><span class='chip' style='background:{col}'></span>"
            f"{i}. {name} <span class='count'>[{html.escape(g['color'])}] · "
            f"<span class='done'>{done}</span>/{len(tabs)} read</span></summary><ul>"
        )
        for j, t in enumerate(tabs):
            title = html.escape(t["title"] or t["url"])
            url = html.escape(t["url"], quote=True)
            read = " checked" if t.get("read") else ""
            parts.append(
                f"<li class='{'read' if read else ''}'>"
                f"<input type='checkbox'{read} data-g='{i - 1}' data-t='{j}' "
                f"data-url='{url}'>"
                f"<a href='{url}' target='_blank' rel='noopener'>{title}</a></li>"
            )
        parts.append("</ul></details>")
    parts.append(f"<div id='status'></div><script>{_HTML_JS}</script></body></html>")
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


def _render_onto(d: Document, fmt: Format, dest: Path) -> None:
    """Render `d` to a freshly created sibling temp file and rename it over
    `dest`, so `dest` is either its old contents or a complete new render, never
    a truncated one."""
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="",
        dir=dest.parent,
        prefix=f".{dest.name}.",
        delete=False,
    ) as fh:
        tmp = Path(fh.name)
        try:
            render_to(d, fmt, fh)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    tmp.replace(dest)


def write_all_formats(d: Document, out_dir: Path, stem: str) -> None:
    """Write `d` as `<stem>.md/.json/.html/.csv` into out_dir (created if needed)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for fmt in _FILE_FORMATS:
        _render_onto(d, fmt, out_dir / f"{stem}.{fmt.value}")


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
    """Read a document back from an export/classify JSON file, validated against
    the `Document` shape and reported field by field when it doesn't match."""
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


def save_document(path: Path, d: Document) -> None:
    """Write `d` back over the JSON file it came from."""
    _render_onto(d, Format.json, path)


def migrate_read(d: Document) -> int:
    """Give every tab an explicit `read` flag, unread by default, and return how
    many were missing — documents exported before `read` existed have none."""
    missing = [t for g in d["groups"] for t in g["tabs"] if "read" not in t]
    for t in missing:
        t["read"] = False
    return len(missing)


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

    Edit the JSON by hand to add or drop tabs, then refresh the md/html/csv from
    it — no browser needed. With --format all and the default --out-dir the
    input JSON is rewritten too, with identical content.
    """
    emit(
        load_document(json_file), fmt, out_dir or json_file.parent, json_file.stem, err
    )
