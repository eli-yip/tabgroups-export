# tabgroups

> [English](README.md)

把浏览器的标签页分组导出成终端树状图、Markdown、HTML、JSON 或 CSV。

## 快速开始

需要 [uv](https://docs.astral.sh/uv/) 和 Python ≥ 3.14。

```bash
git clone https://github.com/eli-yip/tabgroups && cd tabgroups

uv run tabgroups export --format tree
uv run tabgroups export
```

## 导出

`--format all` 向输出目录写入四个文件，其余格式打印到标准输出。

```bash
uv run tabgroups export --browser chrome
uv run tabgroups export --profile "Profile 1"
uv run tabgroups export --format md > tabs.md
uv run tabgroups export --session /path/to/Session_123456
uv run tabgroups export --out-dir ~/Desktop/export
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--browser`、`-b` | `brave` | `brave` · `chrome` · `chromium` · `edge` · `vivaldi` |
| `--profile` | `Default` | profile 目录名 |
| `--format`、`-f` | `all` | `tree` · `md` · `json` · `html` · `csv` · `all` |
| `--session` | 最新 | 指定某个 `Session_*` 文件 |
| `--out-dir` | `tabgroups` | 输出目录 |
| `--skip-ungrouped` | 关 | 丢掉不属于任何分组的标签页 |

## 重新渲染

从已有的 JSON 重新生成其余格式，`classify` 和 `merge` 的输出同样适用。

```bash
uv run tabgroups render tabgroups/tabgroups.json
uv run tabgroups render tabgroups/tabgroups.json --format md > tabs.md
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--format`、`-f` | `all` | `tree` · `md` · `json` · `html` · `csv` · `all` |
| `--out-dir` | JSON 所在目录 | 输出目录 |

## 合并多份导出

把给定的多份导出合并成一份 `merged.json`。各个分组保持原有的顺序，重名的分组会
自动加上后缀以示区分，未分组的标签页则汇总进同一个无名分组。已经存在的
`merged.json` 不会被覆盖，合并结果改用新的文件名写入。

```bash
uv run tabgroups merge old/tabgroups.json classified/classified.json
uv run tabgroups merge exports/*.json --out-dir merged --force
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--out-dir` | 当前目录 | 输出目录 |
| `--force` | 关 | 覆盖已存在的 `merged.json` |

## 在浏览器里看

把导出的 JSON 渲染成网页，分组可以折叠，每个条目前的勾选框记录已读状态并写回
JSON。服务只监听本机。

```bash
uv run tabgroups serve tabgroups/tabgroups.json
uv run tabgroups serve tabgroups/tabgroups.json -p 9000
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--port`、`-p` | `8889` | 监听端口 |

## 按主题分类

用 LLM 把导出按主题重新归类。分类分成 `discover` 和 `apply` 两步，中间那份
`topics.toml` 可以手工增删主题、细化描述，分类标准始终由你掌控。模型结果会被
缓存，改完主题或新增几个标签后再跑，只会对变化的部分调用 LLM。

```bash
uv run tabgroups classify discover tabgroups/tabgroups.json -o topics.toml
uv run tabgroups classify apply tabgroups/tabgroups.json -t topics.toml -f md
uv run tabgroups classify cache clear
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--out`、`-o` | `topics.toml` | `discover` 写出的主题列表 |
| `--topics`、`-t` | `topics.toml` | `apply` 读取的主题列表 |
| `--format`、`-f` | `all` | `tree` · `md` · `json` · `html` · `csv` · `all` |
| `--out-dir` | `classified` | 输出目录 |
| `--config`、`-c` | `config.toml` | 配置文件 |
| `--no-unwrap` | 关 | 不把归档、代理类 URL 还原成原始域名 |
| `--no-cache` | 关 | 跳过模型结果缓存 |

接口在 `config.toml` 里配置，模板见 [`config.example.toml`](config.example.toml)，
指向任一 OpenAI 兼容服务即可。环境变量 `TABGROUPS_BASE_URL`、`TABGROUPS_API_KEY`、
`TABGROUPS_MODEL` 优先于配置文件。

```toml
base_url = "https://api.openai.com/v1"
api_key  = "sk-..."
model    = "gpt-4o-mini"
```

## 平台

支持 macOS、Linux、Windows，主要在 macOS 上测试。

导出完全在本地完成，`classify` 会把标签的标题和域名发送到你配置的接口。导出的
文件包含你真实的浏览历史。

## 相关项目

[tabgroup-sweeper](https://github.com/eli-yip/tabgroup-sweeper) 是配套的 Chromium
扩展，一键关闭所有属于标签组的标签页，保留未分组的。

## 许可证

[MIT](LICENSE)
