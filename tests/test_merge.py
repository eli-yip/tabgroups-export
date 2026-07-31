"""Self-check for `tabgroups merge`: `uv run python tests/test_merge.py`.

Covers the two branchy bits — duplicate group names and the non-clobbering
output stem. No framework on purpose; this repo has no test suite.
"""

import tempfile
from pathlib import Path

from tabgroups.merge import STEM, _free_stem, collect, merge_documents


def doc(*groups):
    return {"groups": [{"color": "grey", "tabs": [], **g} for g in groups]}


def test_merge_documents():
    d = merge_documents(
        [
            doc({"name": "Rust", "token": "abc"}, {"name": "", "tabs": [{"url": "a"}]}),
            doc(
                {"name": "Rust"},
                {"name": "Rust~2"},
                {"name": "", "tabs": [{"url": "b"}]},
            ),
            doc({"name": "Rust"}),
        ]
    )
    names = [g["name"] for g in d["groups"]]
    # the second "Rust" claims "Rust~2" first, so the input literally named
    # "Rust~2" is itself pushed aside instead of merging into it
    assert names == ["Rust", "Rust~2", "Rust~2~2", "Rust~3", ""], names
    assert len(set(names)) == len(names)
    assert "token" not in d["groups"][0]
    # both untitled groups pooled into one trailing group
    assert d["groups"][-1]["tabs"] == [{"url": "a"}, {"url": "b"}]


def test_free_stem_and_collect():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        assert _free_stem(out, force=False) == STEM
        (out / f"{STEM}.json").write_text("{}")
        assert _free_stem(out, force=True) == STEM
        dodged = _free_stem(out, force=False)
        assert dodged.startswith(f"{STEM}-") and dodged != STEM, dodged

        (out / "b.json").write_text("{}")
        (out / "skipme.txt").write_text("")
        # a directory expands to its *.json, sorted; explicit files pass through
        assert collect([out, Path("x.json")]) == [
            out / "b.json",
            out / f"{STEM}.json",
            Path("x.json"),
        ]


if __name__ == "__main__":
    test_merge_documents()
    test_free_stem_and_collect()
    print("ok")
