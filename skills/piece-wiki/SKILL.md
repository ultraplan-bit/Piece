---
name: piece-wiki
description: 使用 Piece CLI 按需把资料编译成 Markdown 知识页、为页面追加有证据的内容、保存用户要求沉淀的综合结论，以及核查既有页面和失效来源。适用于知识页编译、页面增量修订、综合页与知识核查；不是普通原件导入，不维护知识图谱实体与语义关系，不自动保存所有回答。
---

# Piece Wiki 编译与核查

用 Piece CLI 按需把资料编译成 Markdown 知识页、为页面追加有证据的内容、保存用户要求沉淀的综合结论，并核查既有页面和失效来源。Wiki 页面以 Markdown 文件为正式存储；图谱实体与语义关系是另一套独立功能，用 `piece-graph` 维护。Wiki 基本操作不调用模型或嵌入接口。

## 先核对实例

执行一次 `<PIECE> status --json`，核对配置目录、端口、`cli_version` 与就绪时的 `library_id`，沿用导出头部的前缀。服务未运行（`SERVICE_UNAVAILABLE`）就提示用户启动；命令不存在时要求更新并重新导出 Skill。

## 先选路线

| 用户意图 | 路线 |
| --- | --- |
| 查资料、回答问题 | `wiki search` → `wiki get page` → 必要时核对来源 → 回答，不写入 |
| 保存结论、编译或修改知识页 | 按下文编译流程准备草稿，先预检再提交 |
| 只给已有页面补证据 | `references/apply.md#仅补证据`；不改摘要凑更新 |
| 核查失效与争议 | `wiki lint` → 读候选页面与来源 → 报告，不自动修复 |
| 索引缺失或外部改了 MD | `wiki rebuild-index`（见 `references/recovery.md`） |
| 清理本地恢复副本 | `wiki list-recovery` → 预览 `wiki purge-recovery` → 用户确认后加 `--yes`（见 `references/recovery.md`） |
| 删除 | 先预览影响，用户确认后才执行（见 `references/safety.md`） |

## 最小命令

一次写入就是一条命令，不写任何临时文件：

```text
<PIECE> status --json
<PIECE> wiki search "关键词" --limit 5 --json
<PIECE> chunk get CHUNK_ID --json
<PIECE> wiki page add --kind concept --title "标题" --summary "摘要" --evidence CHUNK_ID:2-3 --json
<PIECE> wiki get page PAGE_UUID --json
<PIECE> wiki page update PAGE_UUID --expected-revision 3 --expected-content-hash ABC... --summary "新摘要" --evidence CHUNK_ID:grep=关键句 --json
```

正文较长时用 `--body-file -` 从 stdin 读（heredoc 即可），不必先写文件。

只在用户要求保存时写入；删除先 `--dry-run` 预览影响，用户确认后才加 `--yes`。失败回执带 `next_command` 时照它执行一次。

## 来源编译流程

1. 找到来源文件并读相关卡片与原页。对每个 `file_id` 查询 `<PIECE> wiki references LIBRARY_UUID FILE_ID`，再用 `<PIECE> wiki search` 找同主题页面。
2. 读取候选页面及其证据，判断来源变化实际影响了哪些页面。不要因为文件更新就重写整库，也不要按标题创建重复页。
3. 为每条重要主张提取来源中的精确引文，标明 `supports`、`contradicts` 或 `context`。把页面中的对应完整句子或段落作为 `claim_text` 附到证据上。claim_text 必须逐字存在于最终 Markdown 正文。
4. 多页改动使用 `wiki apply` 批次。先生成请求键，并在 `--dry-run` 预检与正式提交时都使用它。这样新页面 UUID 在两次操作间保持稳定，可用于页面互链。检查每个页面回执的 `preview.changed_fields`、`preview.metadata_changes`、`preview.body_diff` 和 `preview.evidence_changes`。证据预览包含主张、立场、来源定位和引文摘要。
5. 对比草稿与已存内容，确认没有覆盖无关结论，也没有未处理的反方证据。然后以相同请求键、相同请求内容提交，检查逐页结果与读回。
6. 运行 `wiki lint`。检查 `DUPLICATE_PAGE_NAME`、`DUPLICATE_CLAIM`、`CLAIM_NO_SUPPORTING_EVIDENCE` 与 `CLAIM_HAS_CONTRADICTING_EVIDENCE`，然后读取候选页面和来源，区分真实矛盾、不同语境与重复表达。Lint 仅比较明确记录的立场，不判断引文是否真的支持主张。对 `SOURCE_REANCHORED` 重新核对新卡片上下文；对 `SOURCE_AMBIGUOUS` 先查原文并明确定位；对 `EVIDENCE_CLAIM_MISSING` 修正文内主张或删除失效关联。只报告维护建议，不自动修订。

Piece 不在导入时调用模型。由当前连接的 AI 起草与合并内容，Piece 的预检和写入工具负责验证并显示差异。

## 按需读参考

- 页面 kind 与链接规则、`index_status`、本地恢复副本、证据字段与只读查询命令：`references/semantics.md`
- 失败码（`VERSION_CONFLICT`、`READ_BACK_INCOMPLETE`、部分成功、提交结果未知等）与恢复动作、读回字段、请求键与留档、索引重建：`references/recovery.md`
- 删除预览与确认、备份范围、安全红线：`references/safety.md`
- 一次提交多条页面 / 证据、字段级契约、仅补证据批次：`references/apply.md`
