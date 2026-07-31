# tabgroups

> [中文文档](README.zh.md)

Export your browser's tab groups to a terminal tree, Markdown, HTML, JSON, or CSV.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Python ≥ 3.14.

```bash
git clone https://github.com/eli-yip/tabgroups && cd tabgroups

uv run tabgroups export --format tree
uv run tabgroups export
```

## Export

`--format all` writes four files into the output folder; every other format
prints to stdout.

```bash
uv run tabgroups export --browser chrome
uv run tabgroups export --profile "Profile 1"
uv run tabgroups export --format md > tabs.md
uv run tabgroups export --session /path/to/Session_123456
uv run tabgroups export --out-dir ~/Desktop/export
```

| flag | default | description |
|------|---------|-------------|
| `--browser`, `-b` | `brave` | `brave` · `chrome` · `chromium` · `edge` · `vivaldi` |
| `--profile` | `Default` | profile directory name |
| `--format`, `-f` | `all` | `tree` · `md` · `json` · `html` · `csv` · `all` |
| `--session` | newest | a specific `Session_*` file |
| `--out-dir` | `tabgroups` | output folder |
| `--skip-ungrouped` | off | drop tabs that belong to no group |

## Re-render

Regenerate the other formats from an existing JSON. Works on `classify` and
`merge` output too.

```bash
uv run tabgroups render tabgroups/tabgroups.json
uv run tabgroups render tabgroups/tabgroups.json --format md > tabs.md
```

| flag | default | description |
|------|---------|-------------|
| `--format`, `-f` | `all` | `tree` · `md` · `json` · `html` · `csv` · `all` |
| `--out-dir` | the JSON's own folder | output folder |

## Merge several exports

Combines the given exports into a single `merged.json`. Groups keep their
original order, a duplicate group name gets a suffix so the two stay apart, and
ungrouped tabs end up in one untitled group. An existing `merged.json` is not
overwritten; the merge is written under a new name instead.

```bash
uv run tabgroups merge old/tabgroups.json classified/classified.json
uv run tabgroups merge exports/*.json --out-dir merged --force
```

| flag | default | description |
|------|---------|-------------|
| `--out-dir` | current directory | output folder |
| `--force` | off | overwrite an existing `merged.json` |

## Browse it locally

Renders an exported JSON as a web page. Groups fold, and the checkbox on each
entry records what you have read and saves it back into the JSON. The server
listens on localhost only.

```bash
uv run tabgroups serve tabgroups/tabgroups.json
uv run tabgroups serve tabgroups/tabgroups.json -p 9000
```

| flag | default | description |
|------|---------|-------------|
| `--port`, `-p` | `8889` | port to listen on |

## Classify by topic

Re-groups an export by topic with an LLM. Classification runs in two steps,
`discover` then `apply`, and the `topics.toml` in between is yours to edit, so
the taxonomy stays under your control. Model results are cached, so a re-run
after editing topics or adding a few tabs only calls the LLM for what changed.

```bash
uv run tabgroups classify discover tabgroups/tabgroups.json -o topics.toml
uv run tabgroups classify apply tabgroups/tabgroups.json -t topics.toml -f md
uv run tabgroups classify cache clear
```

| flag | default | description |
|------|---------|-------------|
| `--out`, `-o` | `topics.toml` | topic list `discover` writes |
| `--topics`, `-t` | `topics.toml` | topic list `apply` reads |
| `--format`, `-f` | `all` | `tree` · `md` · `json` · `html` · `csv` · `all` |
| `--out-dir` | `classified` | output folder |
| `--config`, `-c` | `config.toml` | config file |
| `--no-unwrap` | off | leave archive and proxy URLs as they are |
| `--no-cache` | off | skip the model-output cache |

Configure the endpoint in `config.toml`, from the template in
[`config.example.toml`](config.example.toml). Any OpenAI-compatible service
works. The environment variables `TABGROUPS_BASE_URL`, `TABGROUPS_API_KEY` and
`TABGROUPS_MODEL` take precedence over the file.

```toml
base_url = "https://api.openai.com/v1"
api_key  = "sk-..."
model    = "gpt-4o-mini"
```

## Platforms

Works on macOS, Linux, and Windows; primarily tested on macOS.

Export runs entirely on your machine. `classify` sends each tab's title and
domain to the endpoint you configure. Exported files contain your real browsing
history.

## Related

[tabgroup-sweeper](https://github.com/eli-yip/tabgroup-sweeper) is a companion
Chromium extension that closes every tab in a tab group, leaving ungrouped tabs
open.

## License

[MIT](LICENSE)
