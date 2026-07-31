"""`tabgroups merge` — fold several exported JSONs into one document.

Groups are concatenated in input order; a name that is already taken gets a
`~2` / `~3` suffix so nothing is silently squashed together, and the untitled
group the exporter writes for ungrouped tabs is appended into a single trailing
group. The result is written as `merged.md/json/html/csv`; pipe it through
`tabgroups render` if you want one format on stdout.
"""

import secrets
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from .render import (
    _FILE_FORMATS,
    Document,
    Group,
    Tab,
    _counts,
    load_document,
    write_all_formats,
)

err = Console(stderr=True)

STEM = "merged"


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


def _free_stem(out_dir: Path, force: bool) -> str:
    """`merged`, unless that would overwrite an existing render and `--force`
    wasn't given — then a one-off `merged-xxxxxx`, announced on stderr."""
    clash = next(
        (p for f in _FILE_FORMATS if (p := out_dir / f"{STEM}.{f.value}").exists()),
        None,
    )
    if clash is None or force:
        return STEM
    stem = f"{STEM}-{secrets.token_hex(3)}"
    err.print(
        f"[yellow]{clash.name} already exists[/] — writing [bold]{stem}.*[/] instead "
        "(pass --force to overwrite)"
    )
    return stem


def merge(
    json_files: Annotated[
        list[Path],
        typer.Argument(
            exists=True,
            dir_okay=False,
            help="Export JSONs written by `export` or `classify apply`.",
        ),
    ],
    out_dir: Annotated[Path, typer.Option(help="Output directory.")] = Path(
        "tabgroups"
    ),
    force: Annotated[
        bool,
        typer.Option("--force", help="Overwrite an existing merged.* render."),
    ] = False,
) -> None:
    """Merge several exported tab-groups JSONs into one merged.md/json/html/csv.

    Groups keep their order; a duplicate group name gets a `~2` suffix, and
    ungrouped tabs from every input end up in one untitled group.
    """
    d = merge_documents([load_document(f) for f in json_files])
    stem = _free_stem(out_dir, force)
    write_all_formats(d, out_dir, stem)
    err.print(
        f"[green]merged[/] {len(json_files)} files → {_counts(d)}; "
        f"wrote {stem}.md/json/html/csv into [bold]{out_dir}/[/]"
    )
