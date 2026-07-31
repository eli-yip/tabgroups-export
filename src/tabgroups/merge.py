"""`tabgroups merge` — fold several exported JSONs into one document.

Groups are concatenated in input order; a name that is already taken gets a
`~2` / `~3` suffix so nothing is silently squashed together, and the untitled
group the exporter writes for ungrouped tabs is appended into a single trailing
group. The result is written as `merged.json` only — hand it to
`tabgroups render` for the other formats.
"""

import secrets
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from .render import (
    Document,
    Group,
    Tab,
    _counts,
    load_document,
    save_document,
)

err = Console(stderr=True)

NAME = "merged.json"


def merge_documents(docs: list[Document]) -> Document:
    """Concatenate `docs` into one document, renaming duplicate group names and
    pooling every untitled group into one."""
    groups: list[Group] = []
    ungrouped: list[Tab] = []
    taken: set[str] = set()
    for d in docs:
        for g in d["groups"]:
            # a merged group no longer corresponds to one SNSS group id
            g.pop("token", None)
            if not g["name"]:
                ungrouped.extend(g["tabs"])
                continue
            name, n = g["name"], 1
            while name in taken:
                n += 1
                name = f"{g['name']}~{n}"
            taken.add(name)
            g["name"] = name
            groups.append(g)
    if ungrouped:
        groups.append({"name": "", "color": "grey", "tabs": ungrouped})
    return {"groups": groups}


def _free_path(out_dir: Path, force: bool) -> Path:
    """`merged.json` in `out_dir`, unless that would overwrite an existing file
    and `--force` wasn't given — then a one-off `merged-xxxxxx.json`, announced
    on stderr."""
    path = out_dir / NAME
    if force or not path.exists():
        return path
    dodged = path.with_stem(f"{path.stem}-{secrets.token_hex(3)}")
    err.print(
        f"[yellow]{NAME} already exists[/] — writing [bold]{dodged.name}[/] instead "
        "(pass --force to overwrite)"
    )
    return dodged


def merge(
    json_files: Annotated[
        list[Path],
        typer.Argument(
            exists=True,
            dir_okay=False,
            help="Export JSONs written by `export` or `classify apply`.",
        ),
    ],
    out_dir: Annotated[Path, typer.Option(help="Output directory.")] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Overwrite an existing merged.json."),
    ] = False,
) -> None:
    """Merge several exported tab-groups JSONs into one merged.json.

    Groups keep their order; a duplicate group name gets a `~2` suffix, and
    ungrouped tabs from every input end up in one untitled group. Run
    `tabgroups render` on the result for the md/html/csv views.
    """
    d = merge_documents([load_document(f) for f in json_files])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = _free_path(out_dir, force)
    save_document(path, d)
    err.print(
        f"[green]merged[/] {len(json_files)} files → {_counts(d)}; "
        f"wrote [bold]{path}[/]"
    )
