# PROGRESS

跨所有工作项跟踪 SPEC / PLAN / 状态，随工作推进保持更新。

| 日期 | 主题 | SPEC | PLAN | 状态 |
|---|---|---|---|---|
| 2026-06-15 | classify 模型输出缓存 | [spec](specs/2026-06-15-01-classify-cache.md) | [plan](plans/2026-06-15-01-classify-cache.md) | 已合并 master（squash 0780de4） |
| 2026-06-15 | 共享 Format 枚举 + match 分发 | — | — | 已合并 master（squash 36bba10） |
| 2026-06-15 | classify 并发 + RPM 限流 | [spec](specs/2026-06-15-03-classify-rate-limit.md) | [plan](plans/2026-06-15-03-classify-rate-limit.md) | 待评审（分支 feat-classify-rate-limit） |
| 2026-07-29 | render 子命令：重渲染导出的 JSON（计数改为派生） | — | — | 已合并 master |
| 2026-07-29 | serve 子命令：本地端口展示 HTML（FastAPI） | — | — | 已合并 master |
| 2026-07-30 | 已读状态：md todo 记号 + html 折叠/勾选框（写回 JSON，含 migrate） | — | — | 已提交 master |
| 2026-07-31 | merge 子命令：合并多份导出 JSON（重名加后缀、未分组汇总、输出不覆盖） | — | — | 已提交 master |
| 2026-06-18 | close 子命令：关闭分组标签页 | [spec](specs/2026-06-18-01-close-grouped-tabs.md) | — | 不在本仓实现：调研后改做独立扩展 [tabgroup-sweeper](https://github.com/eli-yip/tabgroup-sweeper) |
