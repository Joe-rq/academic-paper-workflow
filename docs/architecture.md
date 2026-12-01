# 架构说明

## 设计理念

本项目是一个可复用的中文学术论文写作工作流，以 MIT 协议发布。构建链（md→docx、交叉引用、引文校验）来自作者的实际论文项目。设计原则有三条：规则有出处，写进正文的内容都有来路，阶段之间靠检查把关（见 `.claude/skills/paper-workflow/SKILL.md`）。设计上参照过哪些项目、沿用了什么做法，见 `README.md` 的"来源与许可"；逐文件的来源见 `provenance.md`。

## 核心设计决策

### 1. 自带指南与脚本

10 个阶段都按仓库自带的指南与脚本执行，不依赖外部 skill。文档里指名的外部 skill 与工具都要另行安装，只作可选增强，各受各的许可约束：

- `humanizer-cn` → 降低 AI 检测
- `md-to-docx` → 备选的文档构建路径（主路径是自带的 `build_academic_docx.py`）
- AutoIllustrate → 概念图（可选 CLI，非 skill）

### 2. Markdown 作为唯一源文件

论文以 Markdown 格式编写，通过构建脚本转换为 Word/PDF。好处：
- 版本管理友好（diff 可读）
- 写作工具无关（任何编辑器都可编辑）
- 格式与内容分离

### 3. 三条设计原则把关质量

`paper-workflow/SKILL.md` 的设计原则：规则有出处；写进正文的内容都有来路；阶段之间靠检查把关。

### 4. 模板驱动初始化

三种论文类型各有完整模板，一键初始化论文项目。研究先行的项目用第四种模板：`templates/research-project/`。

### 5. 研究先于论文（research-workflow）

`paper-workflow` 把论文当根；`research-workflow` 把研究当根，论文降为视图。

```
研究环  brief → survey → hNNN → sNNN → conclusion
                         ↑                  │
                         └──── evolve ←─────┘

成文环  hNNN + sNNN ──ledger.json──→ papers/<slug>/ → paper-workflow（10 阶段）
```

- **工作单元是假设**：`research/hNNN-<slug>/`，不是论文 / 专利 / 报告；证伪也保留。
- **判据先冻结**：`prereg.md` + `prereg.lock.json` 的 sha256 锁定；有研究记录无 lock 即拒绝。
- **研究记录可复现**：`standards/study-record.md` 定义公共 10 节 + 六种研究类型附加字段；产物路径 + sha256 + 复现路径。
- **账本是机械连接**：`papers/<slug>/ledger.json` 由 `seed_paper.py` 生成，路径相对账本、带哈希；`paper-evidence-audit` 用 `ledger_sources.py` 展开成证据源，逐 prereg 做 delta，并检查「结论状态 ↔ 正文方向」。
- **论文种子不编叙事**：`project_context.md` 只写派生字段，贡献 / 定位 / 目标期刊留 `待作者`。

门禁：G1 简报已填 → G2 先冻后跑 → G3 记录可复现 → G4 结论三态 → G5 账本有效 → G6 不伪造上游事实。细则见 `.claude/skills/research-workflow/references/research-gates.md`。

**为什么单独一个 skill，不塞进 10 阶段**：10 阶段的名字（选题→投稿）已经把论文当根；研究不是第 0 阶段，它是另一个环。父子技能也让只写论文的用户不必背一套研究概念。

## 数据流

```
project_context.md          paper-config.json
       ↓                          ↓
   头脑风暴产出               项目元数据
       ↓                          ↓
 research/prereg.md（可选）       │
   冻结假设与判据                 │
       ↓                          ↓
   ┌──────────────────────────────┐
   │        draft/paper.md        │  ← 唯一源文件
   │     (Markdown 论文主稿)       │
   └──────────────────────────────┘
       ↓        ↓         ↓         ↓
   figures/   refs/    audit     slides/
   数据图/     参考文献  断言↔证据   答辩PPT
   概念图      笔记     审计
       ↓        ↓         ↓         ↓
   ┌──────────────────────────────┐
   │       build pipeline         │
   │  md→docx + crossrefs + TOC   │
   └──────────────────────────────┘
       ↓
   output/*.docx  →  投稿文件
```

`audit` 是构建前的门禁：不为 `PASS` 不得进入构建投稿版（纯观点 / 随笔类由作者确认后豁免）；`INCOMPLETE` 须修抽取、补证据源清单或重做覆盖率抽查，重跑至 `PASS`。

## 扩展点

- **新增论文类型**：在 `templates/` 下添加新目录，包含 paper-config.json 和 draft/ 骨架
- **新增研究类型**：在 `templates/research-project/standards/study-record.md` 加字段，并同步 `research-workflow/scripts/_research_common.py` 的 `TYPE_FIELDS` / `TYPE_REQUIRED`
- **新增分节写作指南**：在 `references/section-rhetorical-moves/` 下添加新的节指南
- **新增构建脚本**：在 `scripts/` 下添加脚本，在 SKILL.md 中注册新命令
- **新增审计规则**：改 `paper-evidence-audit/references/audit-standard.md`，报告契约同步改 `report-template.md`
- **新增可选支线**：在 SKILL.md 辅助命令表注册，并更新 `doctor` 检查清单
- **集成新 Skill**：在 SKILL.md 的命令表中添加新行
