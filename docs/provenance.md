# 来源说明

这个仓库在写作时参考过一批开源项目和插件。本文件逐项说明：参考了什么，和它们现在是什么关系，还留着什么，这些结论是怎么得出的。

面向仓库的读者与维护者。改造过程中的决策与验证记录另见 `implementation-notes.md`。

## 一、结论

- **没有照搬的文字或代码。** 当前版本里没有取自其它项目的段落、句子或代码块。依据见第二节。
- **有一批有意沿用的设计**（第四节）。沿用的是做法与划分方式，不是表达。
- **不随仓库分发任何第三方代码或文本。** 文档里指名的外部 skill 与命令行工具都要另行安装，各受各的许可约束。
- **本说明只针对当前版本。** 改造之前的提交不在公开仓库的版本历史里：2026-12-01 合并时，历史压成了一个提交。那些版本含有下文列为“已替换”的内容；旧历史由作者本地留存，不再发布。

仓库自身的许可与版权声明见根目录 `LICENSE`。

## 二、怎么核对的，结果如何

### 逐字对照

`tools/check_provenance.py` 把本仓库的全部文本与上游比较：全角标点折成半角、不分大小写、去掉空白之后，找两边逐字相同的连续串。命中只是线索。表格线、路径、Python 惯用写法、专有名词都会命中，要逐条归类。

| | 文件数 | 字符数 | 自然语言共有串 | 最长一条 | 有 10 字符以上共有串的文件 |
|---|---|---|---|---|---|
| 改造前（2026-11-30 的 master） | 87 | 22.6 万 | 369 条，3325 字符 | 111 字符 | 23 个 |
| 当前 | 82 | 49.9 万 | 449 条，3061 字符 | 49 字符 | 13 个 |

逐字对照对英文上游几乎没有分辨力：本仓库对英文上游是先译成中文再改写的，检索指南与三份分节指南在改造前的最长命中也只有 6 到 8 个字符。它在这里管两件事：兜住中文上游（aias）的照搬，以及确认重写之后没有重新带进原文。英文上游靠下面的“人工对照”和“重写”。

改造前最长的一条在 `templates/research-project/.42cog/intent.md`：意向书的栏目标题和占位符与 aias-meta-init 的模板连续相同。其余 20 字符以上的自然语言共有串在：项目模板的 `CLAUDE.md` 与 `specs/README.md`、`init_research.py` 的命令行说明、`research-workflow/SKILL.md`、`research-gates.md`、`paper-workflow/SKILL.md` 的四个旧证据类别名、`conflict-detection.md`。这些文件都已重写或删去。另有一行在 `init_project.py`：一行命令行参数的定义与上游的写法相同，属于人人都这么写的惯用写法，没有改。

当前剩下的命中分三类，都不是表达：

- 命令行参数与打印语句的惯用写法（`init_research.py`、`init_project.py`、`seed_paper.py`）；
- 骨架：表格线、代码块的围栏、小标题、示例的开头（`research-gates.md`、`prereg-template.md`、`report-template.md`、`conflict-detection.md`、`README.md`）；
- 名字与术语：一份期刊启事的题名（`ai-pattern-detection.md`），一个术语“文献综述（literature review）”（`introduction.md`、`literature-review.md`；这份说明和工作记录里照引这个术语，也各有一条）。

10 字符以下的命中是几个字的通用片段、被点名的套话、角色名和术语。命中的条数没有比改造前少，是因为仓库长了一倍多：新写的指南、这份说明和工作记录都要提到上游的名字和被替换掉的说法。变的是长短。2026-12-03 清单里加了第十一个根，之后的一次对照多出 18 条命中：16 条的出处只有它，是 6 到 12 个字符的通用片段和小标题的开头；另 2 条是上列的术语，它的中文说明里也有。

工具另报一类命中：汉字不足 3 个、含 10 个以上字母的串。上表只统计自然语言，这一类补记在这里。改造前 2054 条，最长 136 字符；当前 4884 条，最长 124 字符。当前达到 20 个字符的串去重后有 874 条，逐条看过，是四样东西：Python 的样板（`import` 块、`argparse` 的开头、算哈希和退出的几行，单元测试里的断言、起子进程和截获输出的几行）、接口地址与安装命令、文献和标准的英文题名、机构、期刊、数据库与工具的英文名。都不是表达，没有改。脚本里自己起的函数名、类名和常量名另按整词对过：与上游相同的只有按用途起的名字。

有一处要单独记下。证据审计的三个结论名 `SUPPORTED`、`UNSUPPORTED`、`CONTRADICTED`，与 academic-research-skills 一个核查代理的判定词相同：那边也有 `UNSUPPORTED` 和 `CONTRADICTED`，第三个词是 `HOLDS`；它的评审记录里三个词与本仓库相同。本仓库改造前就用这三个词。是沿用的还是各自起的，无法确认。

### 人工对照

逐字对照只查得出同一语言的照搬。本仓库对英文上游是译成中文再改写的，逐字比对查不出来，所以另做了人工对照：两个只读的对照员各自读了本地文件与上游文件，逐文件给出判定、对应位置和证据。判定分五档：原创、仅术语或事实、结构借鉴、改写、翻译。

没有文件被判为“翻译”。最接近翻译的是 AI 腔识别、摘要指南和检索指南的两节，判为“改写”；评审、分节指南、证据分级判为“结构借鉴”。

改造之后加的检索指南 §7.1 是另一种情况：写的人读过上游（lit-review-agent-tools）的英文说明。写完由一个没读过两边的只读对照员逐格对过，没有直译，三处贴近改写改了措辞，记在 `implementation-notes.md` 批次 9。

改造之后另有一次相近的情况：批次 11 写进两个脚本和检索指南的、关于 OpenAlex 撤稿标记的几句，写的人读过 OpenAlex 帮助站的英文原文，没有走净室。写完与取回的四页原文做过一次一次性对照，没有一句话相同，记在 `implementation-notes.md` 批次 11。

### 重写

判为改写的文件，以及来源许可不允许再分发的结构借鉴，整份重写。重写不由读过上游或旧稿的一方动笔：

1. 先写一份只讲功能与规则的规格；
2. 规格先对上游自查，确认没有夹带原文；
3. 交给没见过上游和旧稿的写手独立撰写。知识库的写手按一手来源（标准、官方文档、原始论文）重新核对每条规则与数值；代码的写手只依据行为规格；
4. 交付后过检查才集成：同样的逐字对照、与旧稿的共有串检查、出处核对；代码另做新旧行为差分。

### 局限

1. 只对照了手头的版本（清单见第三节）。上游更早的版本、没有克隆的仓库，无从对照。
2. 人工对照靠人读，不能保证穷尽。英文上游的中文转述尤其如此。
3. 净室的保证来自流程：写手拿不到上游与旧稿，规格做过自查。自查没有命中是证据，不是证明。
4. “结构借鉴”和“学术写作的惯例”之间没有清晰的界线。两份人工报告对 `writing-workflow.md` 与 `quality-checklist.md` 的判定就不同。
5. 功能层面的沿用不涉及表达。各项目的许可条款对“借鉴做法”约束到什么程度，本文件不作判断。
6. 净室有一条已知缺口：写手的运行环境会在会话开始时自动把仓库根目录的 `CLAUDE.md` 注入上下文。它只含本仓库自己的命令与约定，不含任何上游内容。
7. 逐字对照只看带扩展名的文本文件。`LICENSE` 不在其中：它是 MIT 的标准文本，换一个写法就不是许可证了。
8. 净室的保证只到写手交付为止。交付之后的维护改动由维护者做，他们见过旧稿；这一层靠事后的逐字对照和与旧稿的共有串检查兜底，不再有“没见过”的保证。

## 三、参考过的项目

| 项目 | 许可 | 参考了什么 | 对照的版本 |
|---|---|---|---|
| [codex-claude-academic-skills](https://github.com/zLanqing/codex-claude-academic-skills) | MIT | 选题访谈、证据分级、分节写作指南、检索指南的最初参照；docx、pptx、matplotlib 的调用写法 | `7ed6377` |
| [academic-research-skills](https://github.com/Imbad0202/academic-research-skills) | CC BY-NC 4.0 | 模拟评审、修改验收、文献研究方法、摘要与讨论指南、写作流程、质量自评表、两个校验脚本的最初参照 | `325293d`，另加 2026-06-11 的快照 |
| [Humanizer-zh](https://github.com/op7418/Humanizer-zh) | MIT | AI 腔识别的最初参照 | `f4518a8`，另加 2026-06-11 的快照 |
| [SakanaAI/AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3) | Apache-2.0 | 证据审计与引用缺口检测的最初参照 | `f8ae47d` |
| [SakanaAI/AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate) | Apache-2.0 | 概念图生成的可选外部工具；仓库内不包含它的内容 | `af1c9a4` |
| zs-jiang 的 meta-reflection-agent-design | MIT | 已删去的四层架构图式 | 1.0.8（42plugin） |
| 42ailab 的 aias-meta、aias-rd | 42plugin Team License | 研究项目的目录骨架；以假设为工作单位、判据开跑前冻结的做法 | 插件缓存里的全部版本 |
| [lit-review-agent-tools](https://github.com/brycewang-stanford/lit-review-agent-tools) | CC0 1.0 | 参考文献核验里查撤稿声明的做法；多库检索的几条经验 | `792c971` |

构建链（md→docx、交叉引用、引文校验）、迭代模式，以及评审里交叉验证的做法，来自作者自己的论文项目和 EvoMap 黑客松项目 PaperSwarm，不是第三方来源。

## 四、有意沿用的设计

| 沿用的做法 | 参照来源 | 现在的形态 |
|---|---|---|
| 选题访谈按“选题 → 设计 → 论证 → 成文与发表”展开，覆盖的主题范围 | codex-claude-academic-skills | 四道关 25 问，另按稿件类型加问 7 条；`interview-log.md` 记录回答要点 |
| 四级证据的划分与顺序 | codex-claude-academic-skills | T1 材料、T2 确认、T3 推断、T4 补充；T3 只能留在讨论部分 |
| 评审的四个基础角色，以及“独立评审 → 汇总 → 决定与路线图”三阶段 | academic-research-skills | 七个维度、严重程度、决策规则另定；判断分歧并列，不投票 |
| 修改验收先逐项核验，有重试预算与死锁检测 | academic-research-skills | 核验口径按路线图的完成标准重定 |
| 证据审计：断言拆成表，逐条对照证据，给出三态结论；写后的引用缺口检测 | AI-Scientist-v3 | 流程、证据源、报告契约是本仓库的设计；三个结论名的用词见第二节 |
| 文献研究里的三类缺口：证据、方法、理论 | academic-research-skills | 另加矛盾、概念两类 |
| AI 腔识别指向的一部分语言现象（对举、凑数并列、万能开头） | Humanizer-zh | 五层 21 条，全部另写 |
| 研究以假设为工作单位；判据开跑前冻结并校验哈希 | aias-rd、aias-meta | `research/hNNN-<slug>/`、`prereg.lock.json`、研究账本 |
| 参考文献核验的状态划分与存在性核验逻辑 | academic-research-skills | `verify_references.py` 已按行为规格重写，代码是写手自己的；规格照旧稿的行为写；之后集成者改过几处判定（见 `implementation-notes.md` 批次 8、10、11、12），与旧稿不再一一对应 |
| 参考文献核验时查撤稿声明 | lit-review-agent-tools | 只对题名核对一致的条目查：在 Crossref 核对上的，查 Crossref 的更新记录，只认类型为撤稿的一种；只在 OpenAlex 核对上的，看 OpenAlex 记录里的撤稿标记（这一路按 OpenAlex 的说明另定，见批次 11）。著录里已写明的不阻断。接口用法与判定按两家的接口说明和实测另定 |
| 多库检索的几条经验：各库重叠少，Europe PMC 默认给出的偏新，标为开放获取的链接取回的不一定是 PDF，不带 key 的 Semantic Scholar 被限流，DOI 与题名一起去重 | lit-review-agent-tools | 检索指南 §7.1。每条在 2026-12-03 按一个检索式重新实测，数字是这一次的，表述另写；另加三条它没有的 |
| 质量自评表的形式：五个维度各 10 分，分四档结论 | academic-research-skills、codex-claude-academic-skills | 维度名与分档线另定；不乘权重、不算总分，按得分最低的维度定结论，见第五节 |

## 五、逐文件台账

“改造前”一栏是人工对照的判定，不是逐字对照的结果。

### 研究环

| 文件 | 最初的来源 | 改造前 | 现在 |
|---|---|---|---|
| `templates/research-project/` | aias-meta-init 生成的骨架 | 目录与文件沿用它的结构（`.42cog/`、`vault/`、`specs/`、`state/` 等）；意向书与上游模板连续相同 | 骨架按脚本需要重做，目录与文件全部改名；正文由没见过上游的写手按功能规格撰写 |
| `research-workflow/` 的 SKILL.md、脚本、模板 | 同上；假设与预注册流程参照 aias-rd | 四个占位符键名与命令行旗标沿用上游的模板变量名；命令行说明里有上游原话 | 键名与旗标改名（旧调用方式会报错）；SKILL.md 重写；脚本只改跟改名有关的部分 |
| 预注册模板（`research-workflow/templates/prereg.md.tpl`、`paper-workflow/references/prereg-template.md`） | aias-rd 的 rd-prereg | 按“判据开跑前写死、三档宣判”的做法组织 | 九个栏目改以公开的预注册标准为依据（OSF Preregistration 模板、van 't Veer & Giner-Sorolla 2016、Nosek 等 2018）；先验接触声明对应 OSF 的 Foreknowledge 栏 |

### 论文工作流的知识库

| 文件 | 最初的来源 | 改造前 | 现在 |
|---|---|---|---|
| `brainstorming-guide.md` | codex-claude-academic-skills（MIT） | 结构借鉴：六阶段与 Q1–Q34 的编号 | 重写：四道关，另加三类稿件的加问 |
| `evidence-labeling.md` | codex-claude-academic-skills（MIT） | 只有四层的名称与顺序对应 | 重写：四级改名，T3 限定在讨论部分 |
| `section-rhetorical-moves/introduction.md`、`literature-review.md` | codex-claude-academic-skills（MIT） | 结构借鉴；引言一份接近改写 | 重写：不再分语步，按写作步骤组织；引言与综述写成同一条论证的两段。规则挂到国家标准、期刊稿约、ICMJE 建议、STROBE 与 PRISMA 上 |
| `section-rhetorical-moves/methods.md`、`results.md` | codex-claude-academic-skills（MIT） | 结构借鉴：Move 编号与部分标题 | 重写：去掉 Move 编号，按写作步骤组织 |
| `section-rhetorical-moves/discussion.md` | codex-claude-academic-skills（MIT）；academic-research-skills（CC BY-NC 4.0） | 结构借鉴：五个 Move 的顺序与名称 | 同上 |
| `section-rhetorical-moves/abstract.md` | academic-research-skills（CC BY-NC 4.0） | 改写 | 重写：按目的、方法、结果、结论四要素组织，另管关键词与英文摘要。依据是 GB/T 6447—2025 等四份标准、ICMJE 建议、STROBE 声明与各刊稿约 |
| `academic-search-guide.md` §1–§6 | codex-claude-academic-skills（MIT） | 改写；§1、§6 接近翻译 | §1–§4、§6 重写：逐条按 OpenAlex、Crossref、Semantic Scholar、arXiv 等官方文档或实测，文末的依据 40 条。§0、§5、§7–§10 是本地内容，重写时没有动。2026-12-03 另改了几处：§1 加了一段撤稿检查的说明，§8 的表格加一行，§7 下加了实测经验一节（§7.1，见第四节），依据补到 51 条；§0 与 §9 开头对万方的说法跟着更正。同一天晚些时候 §7.1 末段与 §1 的一句跟着两处判定改动，依据补到 52 条，见批次 10。再之后 §1 的一段、§7.1 的一段与 §8 的表格一行跟着撤稿标记的改动，依据补到 54 条，见批次 11。2026-12-04 §1 与 §7.1 各一句跟着下架标记的判定同步，见批次 12 |
| `ai-pattern-detection.md` | Humanizer-zh（MIT） | 改写：四大类 22 条，另加论文特有 3 条 | 重写：五层 21 条 |
| `peer-review-simulation.md` | academic-research-skills（CC BY-NC 4.0） | 结构借鉴：四角色、三阶段、评审表、路线图 | 重写：方法论契约见第四节 |
| `deep-research-guide.md` | academic-research-skills（CC BY-NC 4.0） | 结构借鉴：文献矩阵的表头、缺口类型表 | 重写 |
| `writing-workflow.md` | academic-research-skills（CC BY-NC 4.0） | 结构借鉴：六阶段的顺序、论文骨架的标题层级、字数预算这一步 | 保留。只同步术语，另有两处自评表的过关说法跟着去权重改了。对应的是论文的章节顺序，属通例；推荐写作顺序与上游相反 |
| `quality-checklist.md` | academic-research-skills（CC BY-NC 4.0）；codex-claude-academic-skills（MIT） | 结构借鉴：自评表的形式 | 保留。自评表与检查项只同步术语，摘要、引言两行的通过标准跟着新指南改了；自评表去掉权重，不乘权重、不算总分，按得分最低的维度定结论。改造前的权重（25 / 25 / 20 / 15 / 15）与 codex 的评审量规（20 / 25 / 25 / 15 / 15）是同一组数，分配不同，无法确认是沿用还是巧合；去掉之后不再有这组数。维度名与分档线都不同 |
| `dynamic-workflows.md` | 无 | 原创 | 只同步术语 |
| `paper-workflow/SKILL.md` | meta-reflection-agent-design（MIT） | 四层架构的图式说明 | 图式删去，换成三条设计原则；证据类别名改为 T1–T4；Stage 3、Stage 5 不再委托外部 skill。2026-12-03 在 `verify` 的说明里加上撤稿，之后补上 OpenAlex 记录里的撤稿标记，见批次 11 |

### 评审、修改、审计

| 文件 | 最初的来源 | 改造前 | 现在 |
|---|---|---|---|
| `paper-review-team/` 的 SKILL.md、`review-template.md`、`conflict-detection.md` | academic-research-skills（CC BY-NC 4.0） | 结构借鉴：角色池、流程、单角色评审表、汇总报告；冲突三型与裁决规则 | 按新的评审方法论重写。`conflict-detection.md` 的其余部分是本地内容 |
| `paper-revise-loop/SKILL.md` | academic-research-skills（CC BY-NC 4.0） | 结构借鉴：四态判定、重试预算、逐项核验 | 核验口径重定：先记三样事实，再判通过或打回 |
| `paper-evidence-audit/` 的 SKILL.md、`audit-standard.md`、`report-template.md` | AI-Scientist-v3（Apache-2.0） | 结构借鉴：铁律、流程骨架、引用缺口模式、结论表 | 与上游对应的五处片段重写；流程、证据源、报告契约是本地设计，三个结论名的用词见第二节；引用缺口报告的字段名与状态全部改名。与 `verify` 的分工说明里加上撤稿 |

### 脚本与模板

| 文件 | 最初的来源 | 改造前 | 现在 |
|---|---|---|---|
| `scripts/_academic_db.py` | academic-research-skills（CC BY-NC 4.0） | 改写：查询与重试一段对应上游的客户端脚本 | 由没见过上游的写手按行为规格重写；参考文献归一化的两个函数是原创，逐字保留；公开名与返回结构不变。之后两处小改：传输层的私有函数改名为 `_http_get_json`，两个查询函数加可选的 `timeout` 参数。之后另加按 DOI 查 Crossref 更新记录的函数，传输层多一个可选的间隔参数；再之后另加按 DOI 从 OpenAlex 取单条的函数，按题名搜的函数多带回发表年份，见批次 10；按 DOI 取的那个函数后来多带回 OpenAlex 记录里的撤稿标记，见批次 11；再多带回下架标记，见批次 12 |
| `scripts/verify_references.py` | academic-research-skills（CC BY-NC 4.0） | 代码自写；设计论点、状态划分、存在性核验的分支逻辑在功能层面与上游对应 | 由没见过上游与旧稿的写手按行为规格重写，见 `implementation-notes.md` 批次 7。之后集成者又改了三处局部的判定与措辞（切不出题名的条目改判需人工核实；有条目没核实完时以 3 退出；汇总行的合计改名），见批次 8。之后加了撤稿检查（见第四节），状态标识从八个变成十个，见批次 9。之后改了两处判定：没有 DOI 的条目加核年份，Crossref 里没有的 DOI 再到 OpenAlex 按 DOI 取一次，见批次 10。之后只在 OpenAlex 核对上的条目也看撤稿标记，文本报告的“注意”一行多一句提示，见批次 11。之后未标撤稿但已下架的条目归需人工核实，见批次 12。命令行、JSON 的键不变；修了几处旧行为，文本报告重排 |
| `scripts/validate_citations.py`、`build_docx.py`、`init_project.py`、`archive_version.py` | 无 | 原创 | 没有改 |
| `tests/`、`.github/workflows/ci.yml`、`pyproject.toml` | 无 | 原创 | 两个冒烟随改名同步；`pyproject.toml` 只升了版本号。另收进 `verify_references.py` 的一组单元测试（写手随脚本交付，没有见过旧稿），CI 加跑这一步；撤稿检查的 15 个测试随功能补上，加核年份与回退到 OpenAlex 的 10 个测试也随功能补上，回退到 OpenAlex 之后看撤稿标记的 2 个测试也随功能补上，下架标记与判定的 2 个测试也随功能补上，见批次 12 |
| `scripts/build_academic_docx.py`、`build_crossrefs.py` | codex-claude-academic-skills（MIT） | 只有 OOXML 元素名与 Word 功能这类事实对应 | 没有改 |
| `templates/journal-paper/figures/generate_figures.py`、`slides/compile.js`、`slides/slide-template.js` | codex-claude-academic-skills（MIT） | 各有几行调用公开库接口的写法与上游示例相同 | 没有改：都是最短写法，没有别的对应 |
| `templates/{journal-paper,thesis,essay}/` 其余文件 | 无 | 原创 | 没有改 |

### 仓库文档

| 文件 | 最初的来源 | 改造前 | 现在 |
|---|---|---|---|
| `README.md` | codex-claude-academic-skills（MIT）的 README | 致谢表的引导语尾部与表头第一格与之相同；“融合设计”表照写上游的目录名；有 `aias-rd` 的安装引导 | 改为“来源与许可”与“致谢”两节；`aias-rd` 一节换成自带的预注册支线；依赖一节只剩两项可选增强（`humanizer-cn`、备选构建路径用的 `md-to-docx`）。“可选增强”另加万方官方 skill 与 paper-search-mcp 两项，致谢一段同步；`verify` 一句加上撤稿记录，之后补上 OpenAlex 记录里的撤稿标记，见批次 11 |
| `docs/architecture.md` | meta-reflection-agent-design（MIT）；同 README | 四层架构图式的四行与之逐字相同；来源表同 README | 四层图式删去；来源表删去，指向本文件与 README；第一条设计原则改为“自带指南与脚本” |
| `docs/skill-integration.md` | 无 | 原创；列有 `aias-rd` 与 `academic-paper-reviewer` 的安装和调用 | 去掉后一项；`aias-rd` 一节换成自带的预注册支线；必需的外部 skill 一节删去，`md-to-docx` 降为可选，另删去与工作流无关的两项；`doctor` 示例同步 |
| `LICENSE` | 无 | 自写的 CC BY-NC 4.0 简式声明，附一张第三方致谢表 | MIT 的标准文本，以根目录 `LICENSE` 为准；第三方说明移到 README 与本文件 |
| `CLAUDE.md` | 无 | 原创 | 补来源与许可的约定、来源对照的命令；“引用而非复制”一条改为“自带指南与脚本”。2026-12-03：`verify` 一句加上撤稿记录，“中文文献检索与获取短板”一节更正了对万方的说法；这一节的补丁表与引导场景另跟 README 的“可选增强”同步，见批次 10；之后 `verify` 一句补上 OpenAlex 记录里的撤稿标记，引导场景 4 补上年份核对，见批次 11 |
| `implementation-notes.md`、`tools/check_provenance.py`、本文件 | 无 | 改造中新增 | 对照工具只更正过 `--cap` 的帮助文字，见批次 11 |

## 六、自己复查

对照工具依赖上游克隆，不进 CI。手头有上游时这样跑：

```bash
uv run python tools/check_provenance.py \
  --upstream <上游目录> [--upstream <上游目录> ...]
```

加上 `--json <文件>` 可以把完整结果存下来逐条看。工具的用法与局限写在文件头部。

对照范围是仓库里带扩展名的文本文件，跳过 `.git`、`.venv`、`node_modules`、`__pycache__`、`_scratch`、`output`、`_archive` 这些目录和本地安装生成的 `*.egg-info`。
