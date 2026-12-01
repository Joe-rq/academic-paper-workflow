# 研究账本 schema

> `papers/<slug>/ledger.json` 是论文与证据之间唯一的机械连接。
> 由 `seed_paper.py` 生成，**不手编**；`check_research.py` 与 `ledger_sources.py` 校验；`paper-evidence-audit` 消费。

## 一、路径规则

- **所有路径相对账本文件本身**（即 `papers/<slug>/`），用 POSIX 风格。
- `research_root` 也相对账本文件，指向科研项目根。
- 不写绝对路径；不写 `~`；不写符号链接。
- 路径必须能在当前仓库/项目内解析；解析失败即账本失效。

## 二、schema

```json
{
  "version": 2,
  "generated_at": "2026-11-29T10:00:00Z",
  "research_root": "../..",
  "paper": "draft/paper.md",
  "hypotheses": [
    {
      "id": "h001",
      "title": "h001 — 结构化选项下的校准增益",
      "status": "supported",
      "path": "../../research/h001-calibration/hypothesis.md",
      "prereg": "../../research/h001-calibration/prereg.md",
      "prereg_sha256": "…64 hex…",
      "conclusion": "../../research/h001-calibration/conclusion.md",
      "studies": [
        {
          "id": "s001",
          "type": "experiment",
          "path": "../../research/h001-calibration/studies/s001-pilot/record.md",
          "sha256": "…64 hex…"
        }
      ]
    }
  ],
  "registry_entries": [
    {
      "path": "../../registry/sources.md",
      "sha256": "…64 hex…"
    }
  ]
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `version` | 是 | 当前为 `2`：`truth_sources` 改名 `registry_entries`，`version: 1` 的旧账本需重新生成 |
| `generated_at` | 是 | UTC ISO 时间 |
| `research_root` | 是 | 科研项目根，相对账本文件 |
| `paper` | 是 | 论文源文件，取自 `paper-config.json` 的 `build.input` |
| `hypotheses[]` | 是 | 纳入这篇论文的假设；空数组不允许生成 |
| `hypotheses[].status` | 是 | 必须与假设卡 front matter 一致 |
| `hypotheses[].prereg_sha256` | 是 | 冻结判据的哈希；与 `prereg.lock.json` 相互独立校验 |
| `hypotheses[].conclusion` | 结论型必填 | `supported` / `refuted` / `inconclusive` 时必须有 |
| `hypotheses[].studies[]` | 是 | 每条记录带 `id` / `type` / `path` / `sha256` |
| `registry_entries[]` | 否 | `registry/` 下的来源、决策、许可 |

## 三、生成与校验

- 生成：`seed_paper.py` 只纳入已结论假设；`--allow-open` 才放行草稿。
- 校验：`check_research.py` 验路径、哈希、状态一致；`ledger_sources.py` 再验一次并展开。
- 审计：`paper-evidence-audit` 的 lead 运行 `ledger_sources.py`，把 `sources` 并入 `evidence-sources.json`；哈希不符时 audit 判 `INCOMPLETE`，不得凭记忆继续。

## 四、账本不是什么

- **不是证据副本**：不复制数据、PDF、笔记内容；只给路径与哈希。
- **不是论文大纲**：不写章节、不写叙事。
- **不是手写配置**：作者改来源后重跑 `seed_paper.py`，不直接编辑 JSON。
- **不是永久快照**：研究记录更新后，账本会过期；重跑生成，旧账本进 git 历史。

## 五、审计展开后的 kind

`ledger_sources.py` 输出的 `sources[].kind`：

| kind | 对应 |
|---|---|
| `ledger` | 账本自身 |
| `hypothesis` | `hypothesis.md` |
| `prereg` | `prereg.md` |
| `conclusion` | `conclusion.md` |
| `study_record` | `studies/sNNN-*/record.md` |
| `registry_entry` | `registry/*.md` |

`paper-evidence-audit` 的 `evidence-sources.json` 使用同一枚举。
