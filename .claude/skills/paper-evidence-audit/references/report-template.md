# 输出模板

> `paper-evidence-audit` 的产物契约。auditor 写 JSON、lead 写 md，均严格照此写，字段名不要改——Stage 8 与后续脚本按字段名解析。
> 示例中的 `draft/paper.md` 只是默认路径；实际产物一律写 `$PAPER` 的解析结果（thesis 为 `draft/thesis.md`，essay 为 `draft/essay.md`）。

---

## 0. evidence-sources.json（证据源清单）

lead 在准备阶段确认后写入，auditor 必读。它是 T2 确认的唯一载体——对话记忆不算证据。

```json
{
  "paper": "draft/paper.md",
  "confirmed_at": "2026-11-29T09:55:00Z",
  "confirmed_by": "user",
  "sources": [
    {
      "path": "data/results.csv",
      "kind": "data",
      "note": "实验组/对照组前后测均值、SD、样本量",
      "confirmation": "用户确认：这是最终数据，以它为准"
    },
    {
      "path": "refs/notes.md",
      "kind": "literature_notes",
      "note": "李四 2021、王五 2023 的阅读笔记",
      "confirmation": ""
    }
  ],
  "excluded": [
    {"path": "refs/draft_old.pdf", "reason": "用户确认是旧版，不参与审计"}
  ],
  "t2_confirmations": [
    {
      "content": "实验组实施项目式学习一学期，对照组维持讲授式教学",
      "quote": "对，就是这样",
      "source": {"path": "project_context.md", "line": 7},
      "at": "2026-11-29T09:50:00Z"
    }
  ]
}
```

`t2_confirmations` 说明：`quote` 优先用作者原话；若确认只存在于 `project_context.md` 的转述（如「作者确认：……」），填该转述并加前缀「转述」，`source` 指向文件与行号，`at` 可为 `null`。`source` 用于 auditor 回查，不可省略。

`kind` 枚举：`data`（原始数据/结果表）、`literature_notes`（文献笔记/摘录）、`literature_pdf`（原文）、`research_material`（访谈记录/问卷/教案）、`policy`（政策原文）、`prereg`（预注册）、`ledger`（研究账本）、`hypothesis`（假设卡）、`conclusion`（假设结论）、`study_record`（研究记录）、`registry_entry`（登记材料）、`other`。

**研究账本**：论文同级有 `ledger.json` 时，`sources` 由 `research-workflow/scripts/ledger_sources.py` 展开；每条形如 `{"path": "...", "kind": "study_record", "note": "h001/s001 experiment"}`，`ledger` 自身也列一条。哈希不符或路径缺失时不要写 `evidence-sources.json`，直接判 `INCOMPLETE`。

---

## 一、claims.json（中间产物）

claimer 产出，auditor 消费。只抽取，不判断。

```json
{
  "paper": "draft/paper.md",
  "extracted_at": "2026-11-29T10:00:00Z",
  "claims": [
    {
      "id": "c001",
      "section": "三、研究方法",
      "quote": "本研究共发放问卷 312 份，回收有效问卷 298 份，有效回收率 95.5%。",
      "context": "本研究共发放问卷 312 份，回收有效问卷 298 份，有效回收率 95.5%。问卷于 2025 年 3 月发放。",
      "claim_type": "method"
    },
    {
      "id": "c002",
      "section": "摘要",
      "quote": "实验组后测平均分为 78.32 分（SD = 9.15），显著高于对照组的 71.06 分（SD = 10.23）。",
      "context": "实验组后测平均分为 78.32 分（SD = 9.15），显著高于对照组的 71.06 分（SD = 10.23）。独立样本 t 检验 p = 0.003。",
      "claim_type": "statistic",
      "locations": [
        {"section": "摘要", "quote": "实验组后测平均分为 78.32 分（SD = 9.15）……"},
        {"section": "三、研究结果", "quote": "实验组后测平均分为 78.32 分（SD = 9.15）……"}
      ]
    },
    {
      "id": "c003",
      "section": "五、结论",
      "quote": "未来研究可进一步扩大样本范围。",
      "context": "未来研究可进一步扩大样本范围，纳入更多学段。",
      "claim_type": "opinion"
    }
  ]
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | `c001` 起连续编号，重跑时重新编号，不做跨版本对齐 |
| `section` | 是 | 主位置：论文中的章节标题或可定位的小节名 |
| `quote` | 是 | 精确断言片段，保留关键数字与程度词，≤120 字 |
| `context` | 是 | 该断言所在段落原文（或前后各一句），≤300 字；auditor 必须据此回读原文对应段落 |
| `claim_type` | 是 | `statistic` / `comparison` / `causal` / `citation` / `method` / `scope` / `policy` / `opinion` |
| `locations` | 否 | 同一语义断言的其他出现位置（`section` + `quote`）；重复断言只抽 1 条 claim，不得按出现次数重复计数 |

> 不写 `check_hint` 之类的判断字段——抽取阶段只记录文本与位置，任何"初步判断"都会污染独立核验。

---

## 二、evidence-audit.md（人读报告）

```markdown
# 证据审计报告

- **论文**：draft/paper.md
- **审计时间**：2026-11-29 10:05
- **审计范围**：正文 + 摘要 + 图表标题（不含参考文献条目格式）
- **结论**：**FAIL**
- **统计**：抽取 45 条｜排除观点 3｜实质断言 42｜SUPPORTED 31｜UNSUPPORTED 7｜CONTRADICTED 2｜UNCHECKABLE 2

## 最该先改的 3 条

1. **f001** 实验组均值 78.32 → 78.23（摘要与结果节同步改）。
2. **f002** 摘要"提升 10.2%"→ 10.1%，补检验依据或删"显著"。
3. **f003** 讨论"导致"→"相关/可能有助于"，或补基线等价性与替代解释。

## 一、必须修复（CONTRADICTED / UNSUPPORTED，此处节选 2 条）

| # | 位置 | 断言原文 | 类型 | 判定 | 问题 | 证据定位 | 修复建议 |
|---|------|---------|------|------|------|---------|---------|
| 1 | 四、研究结果 | "实验组……显著高于对照组" | statistic | CONTRADICTED | 正文均值 78.32，结果表为 78.23 | figures/results.csv 第 2 行；正文第四节第 2 段 | 统一为表格值，或核对原始数据后修正 |
| 2 | 五、讨论 | "该干预导致了成绩提升" | causal | CONTRADICTED | 设计为单组前后测，无对照，不能支持因果 | project_context.md「研究设计」段；论文第三节 | 改为"与……相关"或补充对照设计说明 |

## 二、证据缺口（UNCHECKABLE，此处节选 1 条）

| # | 位置 | 断言原文 | 缺什么素材 | 建议 |
|---|------|---------|-----------|------|
| 1 | 二、文献综述 | "据 OECD《……》报告，……" | 项目内无该报告原文或权威转载 | 补报告原文/权威转载，或改为"据报道"并标明出处 |

> 以下断言不影响本次结论，但若投稿前能补素材，建议升级为 SUPPORTED。

## 三、通过项摘要

- 方法与样本陈述与 project_context.md / survey_log.md 一致（c003、c007、c011）。
- 12 处文献归属可在 refs/notes/ 定位，转述无明显失真。
- 图表编号与正文引用一致。

## 四、审计边界

- 未核对参考文献**条目格式**与真实性（由 `verify` 负责）。
- 未评价论证质量、创新性与写作水平（由 Stage 7 评审负责）。
- `UNCHECKABLE` 2 条均为项目外政策事实，不承担关键论证，已在缺口表列出，不影响本次结论；统计检验输出缺失属关键类型，已按 `UNSUPPORTED` 进入 findings。
```

---

## 三、evidence-audit.json（机器可读）

```json
{
  "verdict": "FAIL",
  "mode": "evidence",
  "paper": "draft/paper.md",
  "audited_at": "2026-11-29T10:05:00Z",
  "auditor": "opus",
  "counts": {
    "claims_extracted": 45,
    "opinion_excluded": 3,
    "substantive_total": 42,
    "supported": 31,
    "unsupported": 7,
    "contradicted": 2,
    "uncheckable": 2,
    "prereg_delta_findings": 0
  },
  "claim_verdicts": [
    {"claim_id": "c001", "verdict": "SUPPORTED"},
    {"claim_id": "c002", "verdict": "CONTRADICTED"},
    {"claim_id": "c021", "verdict": "UNCHECKABLE"}
  ],
  "coverage_check": {
    "passed": true,
    "sections_checked": ["摘要", "一、引言", "二、文献综述", "三、研究方法", "四、研究结果", "五、讨论", "六、结论"],
    "notes": "每节抽查 2 段；claims 的 quote 均可逐字定位。"
  },
  "findings": [
    {
      "id": "f001",
      "claim_ids": ["c002", "c007"],
      "section": "四、研究结果",
      "claim": "实验组后测平均分为 78.32 分（SD = 9.15），显著高于对照组的 71.06 分（SD = 10.23）。",
      "claim_type": "statistic",
      "verdict": "CONTRADICTED",
      "severity": "high",
      "issue": "正文均值与结果表不一致；且未报告检验统计量却称显著。",
      "evidence": "figures/results.csv 第 2 行（实验组均值 78.23）；全文未检出 t/F/p 值。",
      "fix": "以结果表为准修正均值；补报检验结果，或删去“显著”。"
    }
  ],
  "top_fix_ids": ["f001"],
  "uncheckable": [
    {
      "claim_id": "c021",
      "section": "二、文献综述",
      "claim": "据 OECD《……》报告，……",
      "missing": "该报告原文或权威转载",
      "suggestion": "补原文/权威转载，或改为“据报道”并标明出处。"
    }
  ],
  "notes": [
    "UNCHECKABLE 2 条均为项目外政策事实，不承担关键论证，不影响 PASS 判定。",
    "claim_verdicts 示例仅列 3 条；实际必须覆盖全部 42 条实质 claim。"
  ]
}
```

约束：

- `verdict` 只能是 `PASS` / `FAIL` / `INCOMPLETE`，判定条件**唯一口径**见 `audit-standard.md` §三；本模板不重复阈值。注意：`FAIL` 可能由 `prereg_delta_findings` 触发，此时 claim counts 可能全绿——下游判断以 `verdict` 为准，不得仅凭 counts 推断 PASS。
- 上例 `findings` / `uncheckable` / `claim_verdicts` 为节选，`counts` 是全量示意，二者不要求条数相等。
- `counts` 必须满足：`claims_extracted = opinion_excluded + substantive_total`；`supported + unsupported + contradicted + uncheckable = substantive_total`。`substantive_total == 0` 时结论只能是 `INCOMPLETE`。`prereg_delta_findings` 单独统计，不进入这两个恒等式，且必须等于 `findings` 中 `claim_type == "prereg_delta"` 的条数——每个 prereg 通常不超过 6 条；账本有多个假设时总数可超过 6 条，同一检查产生多条时也不受 15 条报告上限约束，必须全部列出。
- `claim_verdicts` 必须覆盖**全部** `substantive_total` 条实质 claim（`claim_id` + 最终 verdict），verdict 取 `SUPPORTED` / `UNSUPPORTED` / `CONTRADICTED` / `UNCHECKABLE`，分布与 `counts` 一致；`prereg_delta` 不对应 claim，不列入。它是「findings 节选」丢失的失败 claim 的兜底落点。
- **关键类型不得 `UNCHECKABLE`**：`claim_verdicts` 中 `statistic` / `comparison` / `causal` / `citation` / `method` / `scope` 的 verdict 不得为 `UNCHECKABLE`；lead 必须 join `claims.json.claim_type` 机械校验，发现即退回 auditor。
- `coverage_check` 必填：`passed` / `sections_checked` / `notes`。`passed: false` 时 lead 不得写 PASS，应退回 claimer 或把结论标为 `INCOMPLETE`。
- `findings` 最多 15 条是**报告条目上限**，不是失败 claim 上限（`prereg_delta` 除外：必须全部列出）；同类失败 claim 可归并（`claim_ids` 列出全部），失败 claim 全量落在 `claim_verdicts`。每条 finding 必须有非空 `evidence`；非 `prereg_delta` 的 finding 至少 1 个 `claim_ids`；`prereg_delta`（该写未写）允许空数组。一个 finding 可对应多条重复 claim。
- `findings[].claim` 是**代表性引文**（取 `claim_ids` 第一条的 `quote`）；完整原文以 `claims.json` 为准，下游不得据 `claim` 反推其余 claim 内容。
- `top_fix_ids` 最多 3 个，必须存在于 `findings`；按**修复优先级**选，允许与 `severity` 排序不一致（同源问题合并修复时可跳过次级项）。
- `auditor`：`opus`（默认双阶段）/ `sonnet`（降级）/ `single-agent`（经济模式，需在 notes 注明）。
- `claim_type`：`statistic` / `comparison` / `causal` / `citation` / `method` / `scope` / `policy` / `prereg_delta`；`opinion` 不进 findings。
- `uncheckable` 数组只列 `UNCHECKABLE`（项目外、非关键背景事实，如政策原文/二手报道）；超过 15 条时按影响面归并。关键类型缺证据走 `UNSUPPORTED`，不得放这里。
- `severity` 按**影响面**定，不与 verdict 固定绑定：`high` = 改变关键结论/摘要数字/因果方向/样本量；`medium` = 局部事实、范围或强度问题；`low` = 措辞层面的过度概括。
- 无 finding 时 `findings` 为 `[]`、`top_fix_ids` 为 `[]`，不要省略字段；`claim_verdicts` 与 `coverage_check` 仍必须存在。

---

## 四、reference-gaps.md（refgap 模式）

```markdown
# 引用缺口分析

- **论文**：draft/paper.md
- **结论**：发现 2 个引用缺口（上限 3）
- **边界**：本报告只给检索方向，不检索、不生成参考文献；补检结果须过 `verify`，并重跑 evidence audit；若找不到直接支持，改写或删掉那句话，**禁止硬引**。

## 缺口 1：引言中的比较对象未引用

- **位置**：一、引言 第 3 段
- **原句**："与传统的讲授式教学相比，项目式学习在……"
- **意图**：`comparator`
- **为什么值得补**：比较句是审稿人最先追问依据的位置，当前只有泛泛的"研究表明"。
- **检索主题**：
  - project-based learning vs lecture-based instruction achievement
  - PBL 教学效果 对照实验 元分析
- **建议补检数量**：1–3 篇，优先元分析或对照实验。

## 缺口 2：理论来源未标注

- **位置**：三、研究方法 第 1 段
- **原句**："本研究依据建构主义学习理论设计四环节流程……"
- **意图**：`theoretical_basis`
- **为什么值得补**：理论归属缺失会让方法节显得无根基。
- **检索主题**：
  - constructivism instructional design four-stage model
- **建议补检数量**：1–2 篇原始理论文献。
```

---

## 五、reference-gaps.json

```json
{
  "status": "found",
  "mode": "refgap",
  "paper": "draft/paper.md",
  "summary": "发现 2 个引用缺口：引言比较对象、方法节理论来源。",
  "missing_sources": ["project-based learning effects", "constructivist instructional design"],
  "gaps": [
    {
      "id": "intro-comparator",
      "section": "一、引言",
      "priority": "high",
      "purpose": "comparator",
      "reason": "比较句缺直接依据，审稿人必问。",
      "quote": "与传统的讲授式教学相比……",
      "queries": ["project-based learning vs lecture-based instruction achievement", "PBL 教学效果 对照实验 元分析"]
    }
  ],
  "error": ""
}
```

`status` 三态：

- `found`：有缺口，`gaps` 为 1–3 条，按建议先补的先后排列；
- `none`：没有找到够条件的缺口，`gaps` 为空；不说明引用已经周全，也不等于事实一致性通过；
- `aborted`：无法分析（论文不完整、路径错误），`error` 写明原因。

`purpose` 四选一：`research_positioning`（研究定位）、`prior_finding`（前人结论）、`comparator`（比较对象）、`theoretical_basis`（理论依据），定义见 `audit-standard.md` §五。`quote` 照抄原句，句子长时截取前半句并以省略号结尾，去掉省略号后须能在 `$PAPER` 中逐字定位。
