# 学术文献检索指南

> 适用于 Stage 3（文献研究）。本指南给出可直接调用的学术数据库 API，
> 让 Claude 在文献检索阶段获取真实、可引用的论文——从源头避免编造参考文献。
> 与 `deep-research-guide.md`（文献研究方法）配合：前者讲检索式怎样来、怎样筛选与评鉴、文献笔记与研究缺口，本指南讲去哪搜、怎么调接口。

---

## 0. 先读这一段：中文论文的检索现实

**核心约束**：知网(CNKI)、维普**没有公开 API**，无法程序化检索；万方有官方开放平台，登录后可自助创建 APPKEY 调接口，额度与收费以官方为准，本指南不内置。本指南的三个数据库（OpenAlex / Semantic Scholar / Crossref）都是**英文为主的国际库**，对中文文献的覆盖如下：

| 数据库 | 中文期刊覆盖 | 中文政策/标准 | 适用场景 |
|--------|------------|--------------|---------|
| **OpenAlex** | 部分（收录部分 CSSCI/北大核心刊元数据，如《教育发展研究》《中国职业技术教育》） | ❌ 无 | 题名搜索、英文文献、部分中文核心刊 |
| **Semantic Scholar** | 较少（偏英文） | ❌ 无 | 引用图谱、TLDR 摘要、英文文献推荐 |
| **Crossref** | 极少（仅带 DOI 的） | ❌ 无 | DOI→元数据查证、引文格式验证 |
| **秘塔 MCP（`paper` scope）** | ✅ 较好（开放获取期刊 + 网络可见学术资源） | ◐ 部分 | **中文文献发现**首选（需自行安装，见 §9） |
| **Aut_Sci_Download** | ◐ 知网需高校账号 | ❌ 无 | 查到 DOI/题名后**下载全文 PDF**（见 §10） |
| **Google Scholar** | ✅ 最全（含知网索引页） | ✅ 部分政策文件 | 兜底检索（通过 WebSearch，无 API） |
| **知网** | ✅ 全（含博硕全文） | ✅ 全 | **必须人工检索**（无开放 API） |
| **万方** | ✅ 全 | ✅ 全 | 有官方开放平台，可调接口检索（用法见 `README.md`“可选增强”一节）；不接接口时人工检索 |

**实操建议**：
- 英文文献、国际期刊 → OpenAlex/S2 API 自动检索 → Aut_Sci_Download 拿全文 PDF
- 中文核心刊 → 先试 OpenAlex（可能命中），未命中走秘塔 MCP（如已装），仍无果转知网/万方人工
- 中文博硕论文、闭源 CSSCI 全文、政策文件 → 知网/万方/政府网站人工检索（秘塔不索引知网博硕）
- **查到 DOI 后需要全文** → Aut_Sci_Download 按 DOI 自动路由下载（Elsevier/Springer/IEEE/arXiv/Unpaywall/S2/PubMed/知网，8 个源）
- **写作时优先引用可验证来源**（有 DOI 或 OpenAlex 收录），降低 Stage 7 的人工核实量

**注意**：秘塔结果只用作"发现"，**不能**喂给 `verify_references.py`——它返回 URL+摘要而非 DOI，不构成参考文献真实性的可靠校验源。Aut_Sci_Download 只做下载，**不做校验**，不能替代 verify。

---

## 1. 数据库选型表

> 先按“手里有什么线索、要拿到什么”在下表选库，再到对应小节取调用方法：三个应用程序接口（API）的地址、参数、认证与错误处理见 §2–§4，DOI（Digital Object Identifier，数字对象标识符）、arXiv 号、PMID 等标识符的写法见 §6。
> 三个国际库收录的以英文文献为主，中文期刊论文不一定查得到，中文文献怎么检索见 §0；秘塔、Aut_Sci_Download、Google Scholar 在这里只点到，用法分别见 §9、§10、§5。

| 我要找什么 | 首选 | 擅长 | 不擅长，或要留意 |
|---|---|---|---|
| 跨学科按主题找论文 | OpenAlex（§2），再用 Semantic Scholar（§3）补一遍 | 关键词、年份、学科、作品类型、开放状态可以组合起来筛 | 找到的是题录与摘要，全文另找；结果偏向英文，中文文献的覆盖见 §0；按主题检索在 OpenAlex 是较贵的一档（每千次 1 美元，列表筛选每千次 0.10 美元） |
| 按 DOI 取元数据并核对题名 | Crossref（§4），再用 OpenAlex 复核 | Crossref 的题录由出版者直接登记，DOI 与题名、作者、卷期页的对应最直接 | Crossref 只收自己登记的 DOI；别的登记机构（registration agency）发的 DOI 在这里返回 404，先查它属于哪家 |
| 只有题名时找文献 | Crossref 的 `query.title` 加 `query.author`；OpenAlex 的 `search.title` | 按相关度给出候选，每条带 DOI | 排第一的不一定是目标，实测一篇斯洛文尼亚语译本排在英文原文前面；要逐条比对作者、年份、期刊 |
| 前向引用（forward citation，谁引用了它） | OpenAlex 的 `filter=cites:`；Semantic Scholar 的 `/citations`；Google Scholar 见 §5 | 给出引用它的作品列表；Semantic Scholar 另给每条引用的上下文 | Crossref 只给被引次数，不给列表；引用关系是匹配出来的，会错连 |
| 后向引用（backward citation，它引用了谁） | Crossref 的 `reference`；OpenAlex 的 `/references`；Semantic Scholar 的 `/references` | Crossref 给出出版者登记的参考文献表 | 参考文献带不带 DOI 取决于出版者；同一篇论文三库给出的条数各不相同，实测 Crossref 152 条、Semantic Scholar 163 条、OpenAlex 119 条 |
| 查某作者的论文 | OpenAlex 的作者端点（§2） | 先解析出作者编号再筛作品，可以同时限定机构 | 不要按姓名直接筛作品；拿到列表后核对是不是同一个人 |
| 找预印本（preprint） | OpenAlex 的 `filter=type:preprint`；arXiv（§6） | OpenAlex 把预印本与期刊版并成一条记录 | 预印本和期刊版是两个 DOI，写参考文献时认清用的是哪一个 |
| 找开放获取（open access，OA）全文 | OpenAlex 的 `open_access` 与 `best_oa_location`；Unpaywall（§2） | 直接给出可以打开的全文链接 | OpenAlex 自述约 3.22 亿件作品中约 1.21 亿件（37%）开放获取；有的链接指向带人机验证（CAPTCHA）的网站，以实际打开为准 |
| 生物医学文献 | PubMed；程序化取用走 E-utilities（§6） | 用 PMID、PMCID 精确取记录 | 只查得到 PubMed 收录的文献 |
| 中文文献 | §0 给的路径；秘塔见 §9 | — | 三个国际库不一定收了这篇中文论文，查不到不代表它不存在 |
| 下载全文 | 开放获取链接（§2）；Aut_Sci_Download 见 §10 | — | 不开放获取的全文通过学校图书馆的订阅获取 |

**这样分工的理由**：Crossref 是登记机构，题录由出版者直接登记，核对题录先走它；OpenAlex 把 Crossref、PubMed 等来源的记录合并成带引用关系的图谱，按主题找、查引用、找开放版本走它；Semantic Scholar 用一个论文标识同时接通 DOI、arXiv 号、PMID，引用记录带上下文，适合补做引用分析。三个库的被引次数口径不同：2007 年 Hattie 与 Timperley 的论文“The Power of Feedback”，2026-11-30 实测 Crossref 记 10186 次、Semantic Scholar 记 7722 次、OpenAlex 记 25048 次。论文里写被引数，要注明取自哪个库、哪一天取的。

**速率：匿名、留联系方式、带 key 三种身份**（各格的出处见 §2–§4；额度和限额会调整，以官方文档为准）

| 接口 | 匿名 | 留联系方式 | 带 key |
|---|---|---|---|
| OpenAlex | 每天 0.10 美元额度，同一网络的人共用；每秒 10 次 | `mailto` 参数已被忽略，没有这一档 | 免费 key：每天 1 美元、每秒 30 次；付费计划每秒 50 次 |
| Semantic Scholar | 所有匿名用户共用每秒 1000 次，高峰还会再限流 | 文档没有这一档 | 起步每秒 1 次 |
| Crossref | DOI 查询每秒 5 次、检索每秒 1 次，并发 1 | `mailto`：每秒 10 次与 3 次，并发 3（礼貌池，polite pool） | Metadata Plus（付费）：每秒 150 次，不限并发 |

邮箱和 key 都必须是作者本人的真实信息：Crossref 靠 `mailto` 在出问题时联系人，OpenAlex 的 key 要作者点了邮件里的链接才生效，官方明确要求不得编造邮箱，占位地址申请不到 key。

**节奏与退避**

- 串行发请求，上一个回来再发下一个。并发上限是硬的：Crossref 匿名 1、礼貌池 3；arXiv 要求只用一个连接、每 3 秒最多一次。OpenAlex 按每秒限额放行，带超过 5 个布尔（Boolean）运算符的检索要一条一条发。
- 能合并就合并：OpenAlex 用 `filter=doi:…` 一次最多取 100 条，`per_page` 设为 100；Crossref 的 `rows` 可到 1000；Semantic Scholar 有 `/paper/batch`，一次最多 500 篇。同一个 DOI 查过就存下来，不重复请求。
- 遇到 429 先看响应头 `Retry-After`，有就等够秒数再发；没有就按指数退避（exponential backoff）：OpenAlex 官方示例是等 1、2、4、8、16 秒，最多重试 5 次，每次请求设 30 秒超时；Crossref 的说法是等一会儿，降低速率或减少并发后再发。
- 429 以外的 4xx 不要重试，按 §2–§4 的错误表改请求。403 多半是被封或没有权限。

**本工作流的校验脚本**：参考文献真实性校验脚本（`verify_references.py`）只调用 Crossref 与 OpenAlex 两个接口。它认两个可选的环境变量：`OPENALEX_API_KEY` 放 OpenAlex 的 key，`CROSSREF_MAILTO` 放给 Crossref 的联系邮箱；设上以后请求按上表后两档的速率走，校验更快也更稳，不设则都落在最慢的一档，还要和别人分额度。校验报告里的“未搜到”只说明这两个接口没有匹配的记录，不等于文献不存在，对中文文献更是如此（见 §0、§8）。带 DOI、在 Crossref 里核对一致的条目，脚本还会到 Crossref 查这篇有没有撤稿声明（更新记录里类型为撤稿的那一类；更正、关注声明不报，请求见文末依据第 41 条）：有而著录里没写明的算必须处理，写了“已撤稿”或“RETRACTED”的只在报告里提示。这一步走 Crossref 的列表接口，匿名每秒 1 次（见上表），所以带 DOI 的条目多这一步要等一等。只在 OpenAlex 里核对一致的条目（如 arXiv 的 DOI），看 OpenAlex 记录自带的撤稿标记，不多发请求；作者自己撤回的预印本不在这个撤稿标记里；OpenAlex 另用 `is_pulled` 记录作者撤回或出版者、托管方下架，命中时归“需人工核实”，不等同于已撤稿（见 §7.1）。

## 2. OpenAlex API

OpenAlex 是开放的学术图谱，把作品（work）、作者、期刊、机构等连在一起。本节的规则与数值出自 OpenAlex 帮助站，括号里是页名，网址见文末“依据”；标“实测”的是 2026-11-30 按本节示例发出的请求。

### 地址、端点与标识符

- 基础地址 `https://api.openalex.org`，本节用到的都是 GET 请求。常用端点有 `/works`、`/authors`、`/sources`、`/institutions`，在列表路径后加 ID 就是取单个实体（Endpoints、API Overview）。
- 路径里的 ID 写短形式 `W2560140854` 或完整网址 `https://openalex.org/W2560140854` 都可以，不分大小写；用外部标识取作品时加前缀，如 `/works/doi:10.3102/003465430298487`、`/works/pmid:29456894`、`/works/arxiv:1706.03762`。实测前两种不扣积分，按 `arxiv:` 取扣了 1 个积分，而文档只写了“取单个实体免费”（Get single entities、Example costs）。
- 放进过滤条件时写 `filter=doi:…`，多个值用竖线连，一次最多 100 个；查谁引用了某篇写 `filter=cites:W…`；查某作者的论文，先用 `/authors?search=作者名` 拿到 `A` 开头的编号，再写 `filter=authorships.author.id:A…`（Filter、Search、Work attributes）。

### 常用参数与返回字段

| 参数 | 作用 | 要点 |
|---|---|---|
| `search` | 在题名、摘要、全文、关键词里找 | 只查题名用 `search.title`；`AND`、`OR`、`NOT` 必须大写，减号不表示排除（Search） |
| `filter` | 逗号是 AND，竖线是 OR，`!` 是 NOT | 如 `publication_year:2024`、`type:preprint`、`open_access.is_oa:true`、`cited_by_count:>100`、`language:zh`（题名与摘要被自动识别为中文的作品）（Filter、Languages） |
| `sort` | 如 `cited_by_count:desc` | 默认升序（Sort） |
| `per_page`、`page`、`cursor` | 分页 | 每页 1–100 条，默认 25；`page` 乘 `per_page` 不超过 10,000；更往后用游标，从 `cursor=*` 开始，拿 `meta.next_cursor` 往后翻，过了第一页要免费 key（Paging） |
| `select` | 只返回点名的字段 | 响应更快；只能选顶层字段，不能选嵌套字段；`group_by` 与自动补全端点不支持（Select fields、Authentication） |

列表接口返回 `meta`（`count`、`per_page`、`cost_usd` 等）和 `results` 数组，取单个实体直接返回对象本身。核对题录看 `doi`（网址形式）、`display_name`、`publication_year`、`biblio`（卷、期、起止页）、`authorships[]`（作者与机构）、`primary_location.source.display_name`（期刊名）、`type`、`language`、`is_retracted`；判断有无免费全文看 `open_access.is_oa`、`open_access.oa_url`、`best_oa_location`。摘要在 `abstract_inverted_index` 里，是倒排索引（inverted index），要自己拼回句子。题名、摘要这类文本字段没有净化，按不可信文本处理（Work attributes、Open access、API Overview）。

### 认证、速率与额度

- **匿名**：每天 0.10 美元额度，按出口 IP 计，同一网络的人共用，折算下来一天约 1,000 次列表或 100 次检索；每秒 10 次，带超过 5 个 `AND`/`OR`/`NOT` 的检索等几类重请求另有更低的每秒限额（Authentication、Example costs、agent authentication）。openalex.org 网站也跑在同一套接口上，匿名浏览同样从这份额度里扣（Example costs）。共用额度会被别人用掉：实测同一天经代理出口发请求，剩余额度已是 0，带费用的请求返回 429，不经代理的出口还剩 956 个积分。每条响应都带 `X-RateLimit-Remaining`、`X-RateLimit-Credits-Used` 等响应头，批量任务先看余量再继续（Authentication）。
- **额度怎样扣**：按积分（credit）计，1 个积分合 0.0001 美元：取单个实体免费，列表加过滤每千次 0.10 美元，检索每千次 1 美元；出错的请求（任何 4xx、5xx）不扣；UTC 午夜重置（Example costs、Error Handling、Pricing）。
- **免费 key**：每天 1 美元（折合 10,000 次列表或 1,000 次检索）、每秒 30 次，能查自己的用量，游标翻页也靠它；新账户的第一个 1 美元按每 5 分钟最多 0.10 美元放行。付费计划每秒 50 次，每日额度更高（Authentication、Example costs、Pricing）。
- **怎样拿到 key**：在 `https://openalex.org/signup` 注册，到 Settings → API key 复制。作者要求助手代为申请时：先向作者要来真实邮箱，向 `https://api.openalex.org/api-keys` 发 POST 请求，请求体是 JSON，`email` 字段填这个邮箱；作者点了邮件里的链接后 key 才生效，此前带它的请求得 `403`、代码 `key_not_activated`。官方明确要求不得编造邮箱，占位地址会被拒（Authentication）。
- **怎样传**：查询参数 `api_key=…` 与请求头 `Authorization: Bearer …` 效果相同。本工作流的校验脚本从环境变量 `OPENALEX_API_KEY` 读 key，这也是 OpenAlex 官方建议的存放位置（Authentication、agent authentication）；下面的示例也这样传，变量没设置时就是匿名请求，同样能跑，只是额度小。key 不要写进要公开的代码（Authentication）。`mailto` 参数现已不起作用：2026 年 2 月以前靠它进“礼貌池”，这套做法已被 key 取代（Deprecations）。

### 最小示例

```bash
# 按题名搜
curl "https://api.openalex.org/works?search.title=power%20of%20feedback&per_page=3&select=id,doi,display_name,publication_year,relevance_score" -H "Authorization: Bearer $OPENALEX_API_KEY"
# 按 DOI 取详情
curl "https://api.openalex.org/works/doi:10.3102/003465430298487?select=id,doi,display_name,publication_year,biblio,open_access,is_retracted" -H "Authorization: Bearer $OPENALEX_API_KEY"
# 查谁引用了它
curl "https://api.openalex.org/works?filter=cites:W2560140854&sort=cited_by_count:desc&per_page=3&select=id,doi,display_name,publication_year,cited_by_count" -H "Authorization: Bearer $OPENALEX_API_KEY"
```

- **按题名搜**：返回 `meta` 和 `results`，`meta.count` 是命中总数。实测 `count` 为 4574，排第一的是 2007 年的“The Power of Feedback”（`W2560140854`，DOI `10.3102/003465430298487`），第二条是一篇斯洛文尼亚语译本。
- **按 DOI 取详情**：直接返回一条作品对象。实测卷 77、期 1、页 81–112，`open_access.oa_status` 为 `closed`（没有免费副本），这次调用不扣积分。
- **查谁引用了它**：结构与按题名搜相同，`meta.count` 是引用它的作品数，实测 22475。它引用了谁，看作品对象的 `referenced_works`（这篇实测 `referenced_works_count` 为 119），或对 `/works/W2560140854/references` 取原文与匹配结果：`references[]` 每项有 `raw_reference_string`、`raw_doi`、`work_id`，没匹配上的 `work_id` 为 null（Reference lists）。引用关系是匹配出来的，OpenAlex 自述被引作品在库里的参考文献约 82% 被连上、给出的引用约 96% 估计是对的（Citations），写进论文前要抽查。

### 错误码与处理（Error Handling、Paging；`401` 一行另有实测）

| 状态码 | 含义 | 处理 |
|---|---|---|
| `301` | 实体已合并到另一条 | 接口会直接返回幸存的那条记录，记下它的新 ID |
| `400` | 过滤或参数写错 | 按 `message` 改，例如 `publication_year` 要填数字；不扣积分 |
| `401` | 匿名请求想沿 `next_cursor` 往后翻 | 取免费 key，或改用 `page`（只能到前 10,000 条） |
| `403` | 没有权限，或所用计划不含这个功能 | 重试无用；去掉触发它的过滤或排序 |
| `404` | 这个 ID 不存在 | 先核对 ID。它只说明这里没有，不等于文献不存在 |
| `429` | 超额或超速 | 看 `reason`：`daily_budget` 等 UTC 午夜；`first_dollar` 按 `Retry-After` 等；`requests_per_second` 通常等 1 秒再发，不扣积分；`broad_boolean_query`、`wide_or_filter`、`semantic_search` 表示这类重请求发得太密，一条一条发；个别 429 没有 `reason`，照 `Retry-After` 等 |
| `500`、`503` | 临时故障 | 退避重试；`503` 按 `Retry-After` 等 |

**Unpaywall 的现状**：它 2025 年底并到了 OpenAlex 的数据库上，是同一份数据的旧格式，官方没有停用它的打算。按 DOI 查开放状态的接口还在：`https://api.unpaywall.org/v2/{DOI}?email=you@example.org`，其中邮箱是占位，换成读者自己的真实邮箱；`email` 必填，不带会得到 422（实测），官方请使用者每天不超过 100,000 次；它只覆盖 Crossref 登记的 DOI。按关键词检索的 `/v2/search` 已在 2026-09-18 停用，返回 410，改用 OpenAlex 的 `search` 加 `open_access.is_oa:true` 过滤即可（Unpaywall）。

## 3. Semantic Scholar API

Semantic Scholar 的接口叫学术图谱接口（Academic Graph API）。本节的规则与数值出自官方的产品页与接口说明，括号里标页名；标“实测”的是 2026-11-30 按本节示例发出的匿名请求。

### 地址、端点与标识符

基础地址 `https://api.semanticscholar.org/graph/v1`。标识一律放在路径里，前缀写法见下表；常用端点有 `/paper/search`（相关度检索）、`/paper/search/match`（只返回题名最匹配的一篇）、`/paper/search/bulk`（支持布尔语法的批量检索）、`/paper/{id}`（详情）、`/paper/{id}/citations`（谁引用了它）、`/paper/{id}/references`（它引用了谁）、`/author/search` 与 `/author/{id}/papers`（作者及其论文）（接口说明）。

| 路径里写 | 含义 | 例子 |
|---|---|---|
| `<paperId>` | Semantic Scholar 自己的论文标识，40 位十六进制串 | `/paper/a341536770fc149df10408865bfb58f76246cfdc` |
| `DOI:<doi>` | 用 DOI 取 | `/paper/DOI:10.3102/003465430298487` |
| `ARXIV:<id>`、`PMID:<id>`、`PMCID:<id>` | 用 arXiv 号、PMID、PMCID 取 | `/paper/ARXIV:2106.15928` |
| `CorpusId:<id>`、`MAG:<id>`、`ACL:<id>`、`URL:<url>` | 其他编号，或 Semantic Scholar、arXiv、ACL、ACM、bioRxiv 网站的论文页网址 | `/paper/URL:https://arxiv.org/abs/2106.15928v1` |

### 常用参数与返回字段

| 参数 | 作用 | 要点 |
|---|---|---|
| `query` | 检索词 | 纯文本，不支持特殊语法；带连字符的词查不到，改成空格 |
| `fields` | 指定返回字段，逗号分隔 | 不写只回 `paperId` 与 `title`；写了不存在的字段返回 400 |
| `limit`、`offset` | 每页条数与起点 | 默认 100；检索端点 `limit` 上限 100，引用与参考文献端点上限 1000 |
| `year`、`publicationDateOrYear` | 出版年份或日期区间 | 如 `2019`、`2016-2020`、`2010-`；日期写 `2015:2020` |
| `fieldsOfStudy`、`venue`、`publicationTypes` | 限定学科、期刊、出版类型 | 学科共 23 个，含 `Education`、`Psychology`、`Sociology`、`Economics` |
| `openAccessPdf`、`minCitationCount` | 只要有公开 PDF 的论文；最低被引数 | `openAccessPdf` 不带取值 |

核对题录看 `title`、`year`、`publicationDate`、`journal`（刊名、卷、页码）、`authors`、`externalIds`（其中的 `DOI`、`ArXiv`、`PubMed`、`PubMedCentral` 是转到别的库的钥匙）；判断有无免费全文看 `isOpenAccess`、`openAccessPdf`；计数看 `citationCount`、`referenceCount`、`influentialCitationCount`。`abstract` 因法律原因可能缺失；实测这篇论文的 `venue` 是空串，刊名在 `journal.name` 里（接口说明）。

### 认证、速率与额度

- **匿名**：多数端点不用认证，所有匿名用户共用每秒 1000 次，高峰期还会再限流；个别端点必须带 key（API 产品页）。实测匿名调用 `/paper/search` 当天反复得到 429，`/paper/search/match`、详情、引用与参考文献端点能通。
- **key**：在产品页的表单申请，官方通过邮件寄来，不要转给他人。起步限额是所有端点每秒 1 次；官方建议每个请求都带上 key，并说带 key 的用户有更高的限额，高到多少以官方说明为准（API 产品页）。
- **怎样传**：请求头 `x-api-key`，名称区分大小写（接口说明）。有 key 时给下面的命令加上 `-H "x-api-key: <邮件里收到的 key>"`。下载到的官方说明里没有 `mailto` 这类联系参数，也没有每日额度的说法。

### 最小示例

```bash
# 按题名搜
curl "https://api.semanticscholar.org/graph/v1/paper/search?query=power+of+feedback&limit=3&fields=title,year,externalIds"
# 按 DOI 取详情
curl "https://api.semanticscholar.org/graph/v1/paper/DOI:10.3102/003465430298487?fields=title,year,journal,externalIds,citationCount,referenceCount,isOpenAccess"
# 谁引用了它
curl "https://api.semanticscholar.org/graph/v1/paper/DOI:10.3102/003465430298487/citations?fields=title,year&limit=3"
# 它引用了谁
curl "https://api.semanticscholar.org/graph/v1/paper/DOI:10.3102/003465430298487/references?fields=title,year,externalIds&limit=3"
```

- **按题名搜**：按接口说明，返回 `total`（近似数，不要当精确计数）、`offset`、`next` 和 `data[]`；实测匿名请求返回 429。只找一篇时改用 `/paper/search/match?query=…`，它只返回 `data[]` 里题名最匹配的一篇并带 `matchScore`，没有匹配时返回 404；实测返回了“The Power of Feedback”，`matchScore` 约 75。
- **按 DOI 取详情**：返回一个论文对象。实测 `paperId` 是 `a341536770fc149df10408865bfb58f76246cfdc`，`year` 2007，`citationCount` 7722，`referenceCount` 163；`journal` 里刊名为 Review of Educational Research、卷 77，页码却写成 `112 - 81`，首尾颠倒，卷期页要以 Crossref 或原刊为准。
- **引用关系**：两个端点结构相同，都是 `offset`、`next`（没有下一页时缺省）和 `data[]`；`/citations` 的每项在 `citingPaper` 下，`/references` 的每项在 `citedPaper` 下。加 `fields=contexts,intents` 可以取引用上下文与引用意图。实测 `/references` 返回的前 3 条里有 2 条出版年份是 2008，晚于这篇论文的出版年，对不上，引用前要回到原文核对。

### 错误码与处理（接口说明；`429` 一行来自实测，官方说明没有列这个码）

| 状态码 | 含义 | 处理 |
|---|---|---|
| `400` | 参数或字段名不对 | `error` 里写明是哪个字段或参数；响应超过 10 MB 也是 400，把请求拆小，或用 `limit`、`offset` 分批 |
| `404` | 标识不存在 | 如 `Paper with id … not found`；换别的标识再试。它只说明这里没有，不等于文献不存在 |
| `429` | 被限流 | 匿名时常见。实测响应头里没有 `Retry-After`，按 §1 的指数退避处理，或申请 key |

## 4. Crossref API

Crossref 是 DOI 的登记机构之一，它的 REST API 提供出版者登记的题录。本节的规则与数值出自 Crossref 官网的文档和 Swagger 接口说明，括号里标页名；标“实测”的是 2026-11-30 不带邮箱的请求，落在公共池。

### 地址、端点与标识符

- 基础地址 `https://api.crossref.org/`，文档另一页的示例写作 `https://api.crossref.org/v1`，两种写法实测都能用。常用端点：`/works`（检索与筛选）、`/works/{doi}`（按 DOI 取一条）、`/works/{doi}/agency`（查这个 DOI 是哪家登记机构发的）、`/journals/{issn}/works`（某期刊的论文）（REST API、Tips and tricks）。
- DOI 放在路径里，斜杠照写或写成 `%2F` 都行，例如 `/works/10.1016%2FS0140-6736(07)61602-X`；在 `/works` 里用 `filter=doi:…` 指定。取单条的 `/works/{doi}` 里 DOI 只能放在路径里，这条路由不支持 `select`，带了会返回 400（Swagger 接口说明，实测）。
- 只想知道某个 DOI 在不在 Crossref，可以发 HEAD 请求：200 在，404 不在（Swagger 接口说明）。

### 常用参数与返回字段

| 参数 | 作用 | 要点 |
|---|---|---|
| `query.bibliographic` | 把一段引文整段当查询 | 只在引用时用到的字段里找：题名、作者、卷、刊名、出版年，适合核对一条参考文献 |
| `query.title`、`query.author` | 分别在题名、作者名里找 | 可以同时给，缩小范围；`query` 查所有字段 |
| `filter` | 精确筛选，逗号分隔 | 如 `type:journal-article`、`from-pub-date:2020-01-01,until-pub-date:2024-12-31`、`has-references:1`、`doi:…` |
| `rows` | 每次返回条数 | 默认 20，最多 1000；只要总数用 `rows=0` |
| `cursor`、`offset` | 翻页 | 游标先写 `cursor=*`，再带响应里的 `next-cursor`，5 分钟不用就失效；`offset` 最多 10,000 |
| `sort`、`order` | 排序 | 如 `sort=is-referenced-by-count`；`order` 取 `asc` 或 `desc`，默认 `desc` |
| `select` | 只返回点名字段 | 只在 `/works` 这类列表端点可用；条数字段要写 `references-count`（复数） |
| `mailto` | 联系邮箱 | 进礼貌池，见下一小节 |

以上出自 Tips and tricks、REST API filters 与 Swagger 接口说明，`select` 一行另有实测。响应顶层是 `status`、`message-type`、`message-version`、`message`；列表的 `message` 里有 `total-results` 和 `items[]`，取单条时 `message` 就是这篇作品。核对题录看 `DOI`、`title`（数组）、`author[]`（`given`、`family`）、`container-title`（刊名）、`volume`、`issue`、`page`、`issued`（年月日拆在 `date-parts` 里）、`type`、`publisher`、`ISSN`；`reference[]` 是出版者登记的参考文献表，`reference-count` 是它的条数，`is-referenced-by-count` 是被引次数；出版者登记了才有 `abstract`（字段名经实测核对）。

### 认证、速率与额度

- **匿名（公共池）**：不用注册。按 DOI 取单条每秒 5 次、并发 1；检索与筛选每秒 1 次、并发 1（Access and authentication）。实测响应头 `x-api-pool` 为 `public-single` 或 `public-array`，`x-rate-limit-limit` 为 5 或 1，`x-rate-limit-interval` 为 `1s`，`x-concurrency-limit` 为 1。
- **留联系方式（礼貌池）**：把邮箱放进 `mailto` 参数，或写进 User-Agent 请求头。按 DOI 取单条每秒 10 次、并发 3；检索与筛选每秒 3 次、并发 3。Crossref 靠这个邮箱在出问题时联系人，所以必须真实；官方同时要求设一个能标明自己与脚本的 User-Agent（Access and authentication）。
- **带 key（Metadata Plus）**：付费服务，请求头写 `crossref-api-key: Bearer` 加 key，全部请求每秒 150 次、不限并发（Access and authentication）。
- **本工作流的校验脚本**从环境变量 `CROSSREF_MAILTO` 读联系邮箱；设成作者常用的真实邮箱后进入礼貌池。下面的示例写的是占位邮箱 `you@example.org`，运行时换成读者自己的真实邮箱，不要原样发送。
- 超限返回 429；被封返回 403，可以联系 Crossref 解除。当前限额写在响应头 `x-rate-limit-limit`、`x-rate-limit-interval`、`x-concurrency-limit` 里（Access and authentication）。

### 最小示例

```bash
# 按题名加作者找文献
curl "https://api.crossref.org/works?query.title=the+power+of+feedback&query.author=hattie&rows=3&select=DOI,title,author,issued,container-title,is-referenced-by-count&mailto=you@example.org"
# 按 DOI 取详情
curl "https://api.crossref.org/works/10.3102/003465430298487?mailto=you@example.org"
# 看它引用了谁
curl "https://api.crossref.org/works?filter=doi:10.3102/003465430298487&select=DOI,title,reference,references-count,is-referenced-by-count&mailto=you@example.org"
```

- **按题名加作者**：`message.items[]` 按相关度排列。实测 `total-results` 为 34，第一条就是原文。只给一段题名加作者的文字、不加作者参数时，实测排在第一的是一篇斯洛文尼亚语译本，原文在第二条，所以不能只看第一条。
- **按 DOI 取详情**：`message` 是一条作品。实测 `title` 为“The Power of Feedback”，刊名 Review of Educational Research，卷 77、期 1、页 81–112，`reference-count` 152，`is-referenced-by-count` 10186。
- **引用关系**：Crossref 给出的是参考文献表，在 `message.items[0].reference[]` 里。每条有 `key`，出版者登记了 DOI 的条目带 `DOI`，没有结构化的只有一段 `unstructured` 字符串；实测 152 条里 105 条带 `DOI`。前向引用只给总数（`is-referenced-by-count`），不给列表；文档里的 `filter=relation.type:is-referenced-by,relation.object:…` 实测对这篇论文返回 0 条，不能当列表用。要前向引用列表，回到 OpenAlex（§2）或 Semantic Scholar（§3）。

### 错误码与处理（Swagger 接口说明、Access and authentication；`404` 一行与 `400` 一行另有实测）

| 状态码 | 含义 | 处理 |
|---|---|---|
| `404` | 这个 DOI 不在 Crossref | 响应文本是 `Resource not found.`。先查 `/works/{doi}/agency`：是别的机构登记的（如 DataCite，实测 `agency.id` 为 `datacite`），改查 OpenAlex；它不等于文献不存在 |
| `429` | 超过速率或并发 | 等一会儿，降低速率或减少并发后再发 |
| `403` | 被封 | 响应文本写明怎么办，可以联系 Crossref 支持 |
| `301` | 这条记录有重定向 | 按响应头 `Location` 重新取 |
| `400` | 参数不被这个端点接受 | 响应 `message` 里写明哪个参数、允许哪些值，改请求 |

---

## 5. Google Scholar（通过 WebSearch，无 API）

Google Scholar 覆盖最全（含知网索引页），但**无官方 API**、反爬严格。在 Claude Code 中用 `WebSearch` 工具间接检索：

### 搜索运算符

| 运算符 | 作用 | 示例 |
|--------|------|------|
| `"..."` | 精确短语 | `"翻转课堂"` |
| `author:` | 按作者 | `author:曹一鸣` |
| `source:` | 按期刊 | `source:数学教育学报` |
| `intitle:` | 标题含词 | `intitle:翻转课堂` |
| 年份范围 | 按时间 | `翻转课堂 2020..2024` |

### 引用追踪（前向引用）

Google Scholar 的 "Cited by" 链接可找后续引用，但需人工点击。批量需求改用 Semantic Scholar API 的 `/citations` 端点。

---

## 6. 标识符格式与互转

标识符抄错一个字符，接口就查不到，校验报告会多出一条“未搜到”。下表的出处是 DOI 手册 2025 版（条款号）、arXiv 的标识符页与 DOI 页、OpenAlex 与 Semantic Scholar 的接口说明（页名同 §2、§3）。

| 标识符 | 规范写法 | 注意 |
|---|---|---|
| DOI（Digital Object Identifier，数字对象标识符） | `10.3102/003465430298487`：目录指示符（directory indicator）`10`、登记者代码（registrant code）`3102`、斜杠、登记者自定的后缀 | 只有 ASCII 字母不分大小写（`A–Z` 与 `a–z` 等价），带变音符号的字母大小写不等价；系统自身不用校验位，抄错了算不出来（DOI 手册 4.3.1–4.3.5） |
| DOI 的网址与标签 | 网址 `https://doi.org/10.3102/003465430298487`；书面上可冠以小写的 `doi:` | `doi:` 只是标签，不属于 DOI 名；`https://dx.doi.org` 形式已弃用；DOI 名里有 `#`、空格等字符时，放进网址要先做百分号编码（percent-encoding）（DOI 手册 4.4.1、4.4.4、4.7） |
| OpenAlex 作品标识 | 短形式 `W2560140854`，或完整网址 `https://openalex.org/W2560140854` | 路径里两种都认，前缀不分大小写；过滤条件里 `filter=doi:…`、`filter=cites:W…` 有文档，`filter=pmid:29456894` 实测可用但 Filter 页没有列出（Get single entities、Filter、Work attributes） |
| Semantic Scholar 论文标识 | `paperId` 是 40 位十六进制串，如 `a341536770fc149df10408865bfb58f76246cfdc` | 路径里用前缀 `DOI:`、`ARXIV:`、`PMID:`、`PMCID:`，如 `DOI:10.3102/003465430298487`；文档里的 PMCID 例子只写数字，`PMCID:2323736`（接口说明） |
| arXiv 标识 | 2015 年 1 月起 `arXiv:YYMM.NNNNN`（序号 5 位）；2007 年 4 月至 2014 年 12 月是 `arXiv:YYMM.NNNN`（序号 4 位）；2007 年 3 月及以前带学科分类，如 `arXiv:hep-th/9711200` | 指定版本在末尾加 `v1`、`v2`；不带版本号指最新版。预印本与期刊版是两个 DOI，OpenAlex 把两者并成一条作品记录（arXiv 标识符页、Get single entities、Work DOIs） |
| PMID 与 PMCID | PMID 是纯数字，如 `29456894`；PMCID 以 `PMC` 开头，如 `PMC5815332` | 分别是 PubMed 与 PubMed Central 的编号，不能由一个推出另一个（接口说明；NCBI 实测） |

**按格式就能直接转的**

- DOI 名、`https://doi.org/` 网址、`doi:` 标签形式三者互换，加或去前缀即可。比较两个 DOI 之前，把 ASCII 字母统一成同一种大小写。
- arXiv 号、arXiv 网址、arXiv 的 DOI 按格式互换：`https://arxiv.org/abs/1706.03762v7` 去掉网址前缀是 arXiv 号，去掉 `v7` 就是“最新版”；DOI 是 `10.48550/arXiv.` 加上把冒号换成句点的号，如 `arXiv:2202.01037` 对应 `10.48550/arXiv.2202.01037`。这个 DOI 登记在 DataCite，Crossref 里查不到；期刊发表后的 DOI 只能查接口（arXiv DOI 页）。
- PMID、PMCID 加上 `PMID:`、`PMCID:` 前缀放进 Semantic Scholar 的路径；PMID 加上 `pmid:` 前缀，可以放进 OpenAlex 的路径，也可以写成过滤条件 `filter=pmid:…`。

**必须查接口才能转的**

```bash
# DOI 转成 OpenAlex 的 W 号
curl "https://api.openalex.org/works/doi:10.3102/003465430298487?select=id"
# DOI 转成 Semantic Scholar 的 paperId
curl "https://api.semanticscholar.org/graph/v1/paper/DOI:10.3102/003465430298487?fields=paperId"
# PMID 转成 PMCID 与 DOI（NCBI 的 E-utilities）
curl "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=29456894&retmode=json"
# arXiv 号转成题录，以及作者登记过的 DOI 与期刊信息（arXiv API，返回 Atom XML）
curl "https://export.arxiv.org/api/query?id_list=1706.03762&max_results=1"
```

- 前三条实测：OpenAlex 返回 `https://openalex.org/W2560140854`，Semantic Scholar 返回 `a341536770fc149df10408865bfb58f76246cfdc`；NCBI 返回的 `result` 里，`uids` 给出 PMID，以它为键的记录在 `articleids` 中同时列出 `pubmed`、`pmc`、`doi` 三个编号。E-utilities 的参数、速率与使用条件以 NCBI 官方手册为准（`https://www.ncbi.nlm.nih.gov/books/NBK25501/`）。
- 第四条实测返回 Atom XML，`<id>` 为 `http://arxiv.org/abs/1706.03762v7`（最新版）；`<arxiv:doi>`、`<arxiv:journal_ref>` 只有作者登记过才有，这条记录里就没有。arXiv 要求每 3 秒最多一次请求、只用一个连接（arXiv API 用户手册、arXiv API Terms of Use）。

---

## 7. 检索实操流程（Stage 3 建议）

```
1. 提取研究问题的 3-5 个关键词（中英文各一组）
   ↓
2. 英文文献：OpenAlex search（sort=cited_by_count:desc）→ 取 top 10
   ↓
3. 中文文献：OpenAlex search（中文题名）→ 命中的取用
   ↓ 未命中 → 秘塔 MCP（如已装，scope=paper）
   ↓ 仍无果 → 知网/万方 人工检索
   ↓
4. 查到 DOI → Aut_Sci_Download（如已装）自动路由下载全文 PDF
   ↓ 下载失败或无 DOI → Unpaywall 查 OA 版本，或人工获取
   ↓
5. 核心文献：Semantic Scholar 查 TLDR + 引用图谱，扩展相关文献
   ↓
6. 每条记录：题名、作者、年份、期刊、DOI（如有）+ PDF 路径（如有）
   ↓ 写入 refs/ 文献笔记
7. 建立文献矩阵（见 `deep-research-guide.md`「文献矩阵」一节）
```

### 7.1 实测经验

以下几条出自 2026-12-03 的一次实测，发出的请求（含 Europe PMC 检索接口的地址与参数）列在文末“依据”第 42–51 条。检索式是 `flipped classroom meta-analysis`：OpenAlex、Crossref、PubMed、Europe PMC 各取前十条，arXiv 取全部命中，Semantic Scholar 当天没有返回结果。样本只有一个检索式，表里的数字只代表这一次；可以照做的是“做法”一栏。

| 现象 | 实测 | 做法 |
|---|---|---|
| 各库给出的很少相同 | 四个库加 arXiv 共 41 条记录，其中两个库都查到的论文只有 3 篇，都是 OpenAlex 与 PubMed 共有的；arXiv 只命中 1 条 | 同一个检索式至少在两三个库各跑一遍再合并。只查一个库，别的库查到的大部分就看不到 |
| Europe PMC 默认给出的偏新 | 不带排序参数时，前十条都是 2026 年首次发表的记录；PubMed 按相关度（`sort=relevance`）给出的前十条发表于 2018–2025 年，两边没有一篇重合 | 各库的排法不同。合并之前先弄清每个库按什么排，别把排法上的差别当成覆盖上的差别 |
| Europe PMC 的检索式不限定字段会跑题 | 不加限定的检索式命中 1396 条，按被引排序（`sort=CITED desc`）排第一的是一篇讲抑郁患病率的论文；只给短语加引号仍有 778 条，排第一的还是它。改成 `TITLE:"flipped classroom" AND (TITLE:"meta-analysis" OR ABSTRACT:"meta-analysis")` 后命中 18 条，前十条都以翻转课堂为题，被引从 544 次往下排 | 把检索词限定在题名与摘要里（`TITLE:`、`ABSTRACT:`），再按被引排序，经典文献才排得上来 |
| Crossref 按相关度检索会混进不是论文的记录 | 不加限定时，前十条里 6 条是审稿意见与决定信（类型 `peer-review`），2 条是研究注册记录（类型 `report`），论文只有 2 条；加 `filter=type:journal-article` 后十条都是论文 | 用 `query` 检索（§4）时限定 `type`。按 DOI 取单条不经过排序，没有这个问题 |
| 题名一字不差，也可能是另一篇 | `query.title=Attention is all you need` 的前六条都是 2025 年的文献，其中五条的题名与 2017 年那篇原文完全相同。原文的 DOI 登记在 DataCite，Crossref 里查不到（§6） | 核对一条文献，DOI、题名、作者、年份一起对 |
| DOI 不同，题名相同 | 41 条按 DOI 合并后剩 38 条，再按题名合并是 33 条：同一篇稿件三轮审稿的 6 份记录，以及题名相同的一篇研究注册记录和一篇正式发表的元分析。另有 3 条记录没有 DOI | 合并各库的结果时 DOI 与题名都用上；要引的是正式发表版，就记它的 DOI |
| 标为开放获取的链接，取回的不一定是 PDF | 从 OpenAlex 标为开放获取、带 PDF 链接的作品里随机抽十条，逐个请求 `best_oa_location.pdf_url`：7 个是 PDF（文件开头为 `%PDF-`），2 个是返回 403 的网页，1 个 TLS 握手超时 | `open_access.is_oa`、`has_pdf_url` 只是线索。下载后看文件开头，再记“已获取全文” |
| Semantic Scholar 不带 key 能不能用，要看当天 | 对检索接口试了三次，回的都是 429；换成按 DOI、按 arXiv 号逐条取，隔几秒重试三轮，九次里八次 429、一次 404。§3 记的 2026-11-30 那天，按 DOI 取详情是通的 | 别把它排在必经的一步上，先走 OpenAlex 与 Crossref。429 是被限流，不是检索式写错了 |

**这些结果与校验的关系**：校验脚本对带 DOI 的条目先问 Crossref，DOI 查得到、题名也对得上才判“已核实”；Crossref 里没有的（如登记在 DataCite 的 arXiv DOI），再按 DOI 到 OpenAlex 取一次，题名对得上、记录也没被标成已撤稿才判“已核实”，被标成的与 Crossref 查到撤稿声明同样处理；两边都没有才判“DOI 不存在”。撤稿看的是 OpenAlex 记录里的 `is_retracted`：Retraction Watch 数据库把这个 DOI 列为已撤稿且没有恢复，或 Crossref、PubMed 记有它的撤稿，或题名以“Retracted”开头；这个标记每晚重建一次，比 Crossref 的更新记录晚出现。作者自己撤回的预印本不在这个撤稿标记里，OpenAlex 另记在 `is_pulled` 上；这个标记也含出版者、托管方下架，命中只归“需人工核实”，不等同于已撤稿。引 arXiv 预印本前，仍要到原始页面确认下架原因与可引用版本（Work attributes、Pulled works；实测取回一条被标撤稿的 arXiv 记录，请求见文末依据第 54 条）。按 DOI 取单条不计 OpenAlex 的额度（官方的费用说明把它列为免费，2026-12-03 实测响应头里这次用掉的积分也是 0；请求见文末依据第 52 条）。没有 DOI 的条目拿题名到 OpenAlex 搜，题名相近并且发表年份与著录相同才判“已核实”；年份不同，或库里没登记年份，归“需人工核实”，不阻断。这样上表“题名一字不差，也可能是另一篇”那种情况拦得住，但作者和出处仍然没对，在线发表与印刷期不在同一年的论文也会落到“需人工核实”。所以没有 DOI 的条目，作者要自己再对一遍作者、出处与年份。

---

## 8. 验证覆盖率意识（影响 Stage 7）

写作时对参考文献的可验证性有意识，能显著降低 Stage 7 `verify_references.py` 的"需人工核实"数量：

| 引用类型 | Stage 7 验证结果 | 写作建议 |
|---------|----------------|---------|
| 带 DOI 的英文/国际期刊论文 | ✅ 可自动验证 | 优先引用 |
| OpenAlex 收录的中文核心刊 | ✅ 可自动验证 | 优先引用 |
| OpenAlex 未收录的中文期刊 | ◐ 需人工核实（知网/万方） | 可用，但人工核实成本高 |
| 政策文件、课程标准 `[S]`/`[Z]` | — 跳过（不可库验） | 务必标注准确出处（文号、发布机关） |
| **AI 编造的文献**（DOI 指向另一篇 / DOI 不存在） | ⚠️❌ 自动检出 | **绝不引用未经检索确认的文献** |
| **已撤稿的文献**（带 DOI；Crossref 有撤稿声明，或 OpenAlex 的记录被标成了已撤稿） | ⚠️❌ 自动检出，算必须处理 | 不引；确要引（如为讨论撤稿本身），在题名后加注“（已撤稿）”后重新校验 |

**铁律**：任何由 AI 生成的参考文献，**必须经过上述数据库检索确认存在**后才能写入论文。无法确认的，标"需人工核实"并实际去知网核实——绝不可凭"看起来合理"就采用。

---

## 9. 秘塔 MCP（可选增强，补中文文献漏洞）

§0 已说明：本指南内置的三个数据库收录的以英文文献为主，中文期刊论文不一定查得到；知网没有开放 API。**秘塔 AI 搜索**对中文学术资源（开放获取期刊、网络可见学术内容）覆盖较好，可作为 Stage 3 中文文献发现的补充工具。

> **本仓库不预装、不强制要求**。下面是给终端用户的安装引导——是否启用由你（论文作者）决定。

### 9.1 能力边界（先读这一段，避免误用）

| 维度 | 是 / 否 |
|------|--------|
| 中文开放获取期刊 | ✅ 较好 |
| 中文核心刊（CSSCI/北大核心）题录 | ◐ 部分（取决于该刊是否有网络可见全文/摘要） |
| **知网博硕论文全文** | ❌ 不索引 |
| **闭源 CSSCI 全文** | ❌ 不索引 |
| 返回稳定 DOI/可校验 ID | ❌（返回 URL + 摘要） |
| 适合做参考文献"真实性"核验源 | ❌（不能喂 `verify_references.py`） |
| 适合做"中文文献发现 + 综述背景扫描" | ✅ |

**结论**：用秘塔**找线索**，找到后人工去知网/期刊官网核对原文，把可验证的题录（最好带 DOI）写入参考文献。

### 9.2 安装（远程 HTTP MCP，无需本地 server）

秘塔官方提供托管 MCP 端点，**不需要 pip / npm / Docker**，只在 MCP 客户端配置一段 URL+Bearer 即可。

**Step 1：申请 API Key**

1. 访问 https://metaso.cn/ 注册并登录
2. 进入 https://metaso.cn/search-api/api-keys
3. 创建新 Key，妥善保存（页面提示不要放在浏览器/客户端代码中——本指南配置走环境变量，不写明文）

**Step 2：在 Claude Code 客户端配置 MCP**

在你的用户级 `~/.claude.json`（或项目级 `.mcp.json`，按你的偏好）中添加：

```json
{
  "mcpServers": {
    "metaso": {
      "url": "https://metaso.cn/api/mcp",
      "headers": {
        "Authorization": "Bearer ${METASO_API_KEY}"
      }
    }
  }
}
```

并在 shell 环境（或 `.env`）里 `export METASO_API_KEY=sk-xxxxx`。重启 Claude Code 后，`/mcp` 命令应能看到 `metaso` 已连接。

**VSCode 用户**走 `.vscode/mcp.json`：

```json
{
  "servers": {
    "metaso": {
      "url": "https://metaso.cn/api/mcp",
      "type": "http",
      "headers": { "Authorization": "Bearer ${METASO_API_KEY}" }
    }
  },
  "inputs": []
}
```

### 9.3 三个工具与 Stage 3 调用模式

| 工具 | 用途 | Stage 3 推荐场景 |
|------|------|-----------------|
| `metaso_web_search` | 多 scope 搜索 | **主力**：`scope="paper"` 找中文论文线索 |
| `metaso_web_reader` | URL → markdown/json | 命中后取全文做精读 |
| `metaso_chat` | RAG 问答 | 选题初期"先扫一圈中文学术共识" |

**调用示例（在 Claude Code 对话中直接写）**：

```
# 1) 中文文献发现
请用 metaso_web_search 搜索 "翻转课堂 高中数学 元认知"，scope=paper, size=10, includeSummary=true，
列出题名/作者/年份/期刊/URL，标注哪些可能在知网博硕、哪些是开放获取期刊。

# 2) 命中后取全文
对其中第 3 条，用 metaso_web_reader 读取 URL，format=markdown，提取核心论点和方法部分。

# 3) 综述背景扫描（选题阶段慎用，结果需查证）
请用 metaso_chat 回答："近五年关于 XX 的中文研究有哪些主要流派？"——
仅作思路启发，所有事实主张必须回到 metaso_web_search 检索原文核对。
```

### 9.4 与现有工作流的分工

| 阶段 | 谁主力 | 秘塔角色 |
|------|--------|---------|
| Stage 3 research（英文 / 国际期刊） | OpenAlex / S2 / Crossref | — |
| Stage 3 research（**中文文献发现**） | **秘塔 `paper` scope** | 主力 |
| Stage 3 research（中文博硕、闭源全文） | 知网/万方人工 | — |
| Stage 7 verify（参考文献真实性） | `verify_references.py` + Crossref/OpenAlex | **不参与** |

### 9.5 故障排查

| 现象 | 排查 |
|------|------|
| `/mcp` 看不到 metaso | 检查 `${METASO_API_KEY}` 是否被 shell 真正展开（在 Windows PowerShell 下 `$env:METASO_API_KEY`），重启 Claude Code |
| 401 Unauthorized | Key 失效或拼写错（必须 `Bearer ` 开头，注意空格） |
| 配额耗尽 | 在 https://metaso.cn/search-api 控制台查用量；考虑降低 `size` 或在选题确定后才大量调 |
| `paper` scope 返回少 | 中文核心刊/闭源资源本就不在索引内，转知网人工检索 |

### 9.6 不推荐的用法

- ❌ 把秘塔结果直接写进 `refs/` 当参考文献——必须人工去原期刊/数据库核对，至少补全题名/作者/年份/刊名/卷期页
- ❌ 在 `verify_references.py` 里加秘塔做第四数据源——返回结构无 DOI 主键，会破坏校验逻辑
- ❌ 用 `metaso_chat` 的回答直接当文献综述写入论文——RAG 输出仍是 AI 生成，存在编造风险，必须回到 `metaso_web_search` 找原文

---

## 10. Aut_Sci_Download（可选增强，按 DOI 下载全文 PDF）

§0–§8 解决了"去哪搜、怎么查元数据"的问题，但拿到 DOI 后**如何获取全文 PDF** 一直靠人工。Aut_Sci_Download 填补了这个缺口：根据 DOI / arXiv ID / PMID / 关键词，从 8 个学术平台自动路由下载论文 PDF——包括**知网**（需高校账号）。

> **本仓库不预装、不强制要求**。下面是给终端用户的安装引导——是否启用由你（论文作者）决定。

### 10.1 支持的数据源与认证方式

| 数据源 | DOI 前缀 / 输入类型 | 认证 | 覆盖 |
|--------|-------------------|------|------|
| Elsevier / ScienceDirect | `10.1016/...` | 免费 API Key | Elsevier 期刊 |
| Springer Nature | `10.1038/...` / `10.1007/...` | 免费 API Key | Springer / Nature 开放获取 |
| IEEE Xplore | `10.1109/...` | 免费 API Key | IEEE / IET 期刊与会议 |
| arXiv | arXiv ID（如 `2301.07041`） | 无需认证 | 物理、CS、数学预印本 |
| Unpaywall | 任意 DOI | 仅需邮箱 | 任意 DOI 的开放获取版本 |
| Semantic Scholar | DOI / arXiv ID / 关键词 | 无需认证 | 跨库 OA PDF 聚合 |
| PubMed Central | PMCID / PMID / DOI | 无需认证 | 生物医学开放获取 |
| **CNKI 知网** | 中文关键词 / 知网文献号 | **高校账号（FSSO 或 WebVPN）** | **中文期刊、学位论文** |

### 10.2 能力边界

| 维度 | 是 / 否 |
|------|--------|
| 拿到 DOI 后下载开放获取全文 PDF | ✅ 自动路由 8 源 |
| 知网中文论文 PDF | ✅ **但需高校账号**（FSSO 统一认证或 WebVPN） |
| 非开放获取且无高校权限的付费论文 | ❌ 只能拿元数据，PDF 需人工通过学校图书馆获取 |
| 文献发现（题名/关键词检索） | ◐ S2 / IEEE / arXiv / 知网支持关键词搜索，但不如 OpenAlex/秘塔全面 |
| 参考文献"真实性"校验 | ❌ 不做校验，不能替代 `verify_references.py` |

**定位**：本指南 §1–§8 解决"查到"，秘塔 MCP §9 补"中文发现"，**Aut_Sci_Download 解决"拿到全文"**——三层互补，不重叠。

### 10.3 安装

**Step 1：克隆仓库并安装依赖**

```bash
git clone https://github.com/ShZhao27208/Aut_Sci_Download.git
cd Aut_Sci_Download
pip install -r requirements.txt
```

**Step 2：配置 API Key**

所有密钥保存在 `~/.aut-sci-download/.env`：

```bash
# 必需（按你实际使用的源配置，不用全填）
ELSEVIER_API_KEY=your-key          # https://dev.elsevier.com/
SPRINGER_API_KEY=your-key          # https://dev.springernature.com/
IEEE_API_KEY=your-key              # https://developer.ieee.org/
UNPAYWALL_EMAIL=your@email.com     # Unpaywall 只需邮箱

# 可选
NCBI_API_KEY=your-key              # PubMed，无 key 也能用但速率低
```

通用配置保存在 `~/.aut-sci-download/config.json`：

```json
{
  "download_dir": "~/Downloads/papers",
  "proxy": null
}
```

**Step 3：知网配置（可选，需高校账号）**

```bash
# FSSO 模式（推荐，大部分高校支持）
python scripts/cnki_download.py set-mode fsso
python scripts/cnki_download.py status    # 检查认证状态
python scripts/cnki_download.py check     # 测试连通性

# WebVPN 模式（FSSO 不可用时）
python scripts/cnki_download.py set-mode webvpn
```

**Step 4：Claude Code skill 集成**

仓库自带 `.claude/skills/sci-download.md`。将 `Aut_Sci_Download` 仓库放在你的工作目录或 Claude Code 可识别的 skill 目录下，Claude 即可在对话中自动选择并调用下载脚本。

### 10.4 在 Stage 3 的调用模式

Aut_Sci_Download 不是 MCP 服务，是 CLI 脚本。在 Claude Code 对话中的使用方式：

```
# 1) 按 DOI 下载（自动路由到对应数据源）
请运行 python scripts/elsevier_download.py "10.1016/j.cell.2024.01.029"
# 或让 Claude 自动判断 DOI 前缀选脚本

# 2) arXiv 预印本
请运行 python scripts/arxiv_download.py "2301.07041"

# 3) 关键词搜索 + 下载（IEEE/S2/arXiv/知网支持）
请运行 python scripts/ieee_download.py --search "transformer attention mechanism" --limit 5
请运行 python scripts/semantic_scholar_download.py --search "flipped classroom" --limit 10

# 4) 知网中文检索（需先配置 FSSO/WebVPN）
请运行 python scripts/cnki_download.py search "翻转课堂 元认知" --limit 10
请运行 python scripts/cnki_download.py download ZGTB202401001 --dbcode CJFD
```

**自动路由逻辑**（让 Claude 判断）：

| 输入 | 优先源 |
|------|--------|
| `10.1016/...` | Elsevier |
| `10.1038/...` / `10.1007/...` | Springer Nature |
| `10.1109/...` | IEEE Xplore |
| arXiv ID | arXiv |
| PMCID / PMID | PubMed Central |
| 中文关键词 / 知网文献号 | CNKI 知网 |
| 其他 DOI | Unpaywall → Semantic Scholar |

### 10.5 与现有工作流的分工

| 阶段 | 谁主力 | Aut_Sci_Download 角色 |
|------|--------|---------------------|
| Stage 3 文献**发现**（英文） | OpenAlex / S2 | — |
| Stage 3 文献**发现**（中文） | 秘塔 MCP（§9） | ◐ 知网搜索（需高校账号） |
| Stage 3 文献**获取**（下载全文 PDF） | **Aut_Sci_Download** | 主力 |
| Stage 7 verify（参考文献真实性） | `verify_references.py` + Crossref/OpenAlex | **不参与** |

### 10.6 不推荐的用法

- ❌ 用它替代 OpenAlex/秘塔做文献发现——它的搜索能力有限，核心价值是**下载**
- ❌ 在 `verify_references.py` 里集成——它不做真实性校验
- ❌ 把下载的 PDF 内容直接当参考文献条目——PDF 是阅读材料，参考文献条目仍需从数据库（Crossref/OpenAlex）获取结构化元数据（作者/年份/卷期页/DOI）
- ❌ 在没有高校账号的情况下指望知网下载——FSSO/WebVPN 认证是硬性前提

---

## 11. 依据


1. OPENALEX. OpenAlex Help: API Overview[EB/OL]. [2026-11-30]. https://help.openalex.org/api/.
2. OPENALEX. OpenAlex Help: Endpoints[EB/OL]. [2026-11-30]. https://help.openalex.org/api/endpoints/.
3. OPENALEX. OpenAlex Help: Authentication[EB/OL]. [2026-11-30]. https://help.openalex.org/api/authentication/.
4. OPENALEX. OpenAlex agent authentication[EB/OL]. (2026-10-15)[2026-11-30]. https://help.openalex.org/auth.md.
5. OPENALEX. OpenAlex Help: Error Handling[EB/OL]. [2026-11-30]. https://help.openalex.org/api/errors/.
6. OPENALEX. OpenAlex Help: Example costs[EB/OL]. [2026-11-30]. https://help.openalex.org/access/example-costs/.
7. OPENALEX. OpenAlex Help: Pricing[EB/OL]. [2026-11-30]. https://help.openalex.org/access/pricing/.
8. OPENALEX. OpenAlex Help: Deprecations[EB/OL]. [2026-11-30]. https://help.openalex.org/api/deprecations/.
9. OPENALEX. OpenAlex Help: Page through Results[EB/OL]. [2026-11-30]. https://help.openalex.org/api/paging/.
10. OPENALEX. OpenAlex Help: Search[EB/OL]. [2026-11-30]. https://help.openalex.org/api/searching/.
11. OPENALEX. OpenAlex Help: Filter[EB/OL]. [2026-11-30]. https://help.openalex.org/api/filtering/.
12. OPENALEX. OpenAlex Help: Get single entities[EB/OL]. [2026-11-30]. https://help.openalex.org/api/get-single-entities/.
13. OPENALEX. OpenAlex Help: Select Fields[EB/OL]. [2026-11-30]. https://help.openalex.org/api/selecting-fields/.
14. OPENALEX. OpenAlex Help: Sort[EB/OL]. [2026-11-30]. https://help.openalex.org/api/sorting/.
15. OPENALEX. OpenAlex Help: Work attributes[EB/OL]. [2026-11-30]. https://help.openalex.org/data/works/attributes/.
16. OPENALEX. OpenAlex Help: Citations[EB/OL]. [2026-11-30]. https://help.openalex.org/data/works/citations/.
17. OPENALEX. OpenAlex Help: DOIs[EB/OL]. [2026-11-30]. https://help.openalex.org/data/works/dois/.
18. OPENALEX. OpenAlex Help: Reference lists[EB/OL]. [2026-11-30]. https://help.openalex.org/data/works/references/.
19. OPENALEX. OpenAlex Help: Open access[EB/OL]. [2026-11-30]. https://help.openalex.org/data/works/open-access/.
20. OPENALEX. OpenAlex Help: Languages[EB/OL]. [2026-11-30]. https://help.openalex.org/data/languages/.
21. OPENALEX. OpenAlex Help: How it's built[EB/OL]. [2026-11-30]. https://help.openalex.org/data/how-its-built/.
22. OPENALEX. OpenAlex Help: Unpaywall[EB/OL]. [2026-11-30]. https://help.openalex.org/access/unpaywall/.
23. OPENALEX. OpenAlex API[DB/OL]. [2026-11-30]. https://api.openalex.org/works/doi:10.3102/003465430298487.
24. UNPAYWALL. Unpaywall REST API[EB/OL]. [2026-11-30]. https://unpaywall.org/products/api.
25. CROSSREF. REST API[EB/OL]. (2020-04-08)[2026-11-30]. https://www.crossref.org/documentation/retrieve-metadata/rest-api/.
26. CROSSREF. Tips and tricks[EB/OL]. (2025-10-24)[2026-11-30]. https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/.
27. CROSSREF. Access and authentication[EB/OL]. (2025-10-16)[2026-11-30]. https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/.
28. CROSSREF. REST API filters[EB/OL]. (2025-10-16)[2026-11-30]. https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters/.
29. CROSSREF. Crossref REST API: 接口描述（Swagger，版本 4.11.3）[EB/OL]. [2026-11-30]. https://api.crossref.org/swagger-docs.
30. CROSSREF. Crossref REST API[DB/OL]. [2026-11-30]. https://api.crossref.org/works/10.3102/003465430298487.
31. SEMANTIC SCHOLAR. Semantic Scholar Academic Graph API[EB/OL]. [2026-11-30]. https://www.semanticscholar.org/product/api.
32. SEMANTIC SCHOLAR. Academic Graph API: 接口描述（Swagger）[EB/OL]. [2026-11-30]. https://api.semanticscholar.org/graph/v1/swagger.json.
33. SEMANTIC SCHOLAR. Academic Graph API[DB/OL]. [2026-11-30]. https://api.semanticscholar.org/graph/v1/paper/DOI:10.3102/003465430298487.
34. ARXIV. arXiv API user's manual[EB/OL]. [2026-11-30]. https://info.arxiv.org/help/api/user-manual.html.
35. ARXIV. arXiv API terms of use[EB/OL]. [2026-11-30]. https://info.arxiv.org/help/api/tou.html.
36. ARXIV. arXiv identifier[EB/OL]. [2026-11-30]. https://info.arxiv.org/help/arxiv_identifier.html.
37. ARXIV. Understanding arXiv assigned DOIs[EB/OL]. [2026-11-30]. https://info.arxiv.org/help/doi.html.
38. ARXIV. arXiv API[DB/OL]. [2026-11-30]. https://export.arxiv.org/api/query?id_list=1706.03762.
39. NATIONAL CENTER FOR BIOTECHNOLOGY INFORMATION. E-utilities: esummary[DB/OL]. [2026-11-30]. https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=29456894&retmode=json.
40. DOI FOUNDATION. DOI handbook: 2025 edition[M/OL]. (2025-09)[2026-11-30]. https://www.doi.org/the-identifier/resources/handbook/.
41. CROSSREF. Crossref REST API[DB/OL]. [2026-12-03]. https://api.crossref.org/works?filter=updates:10.1016/S0140-6736(97)11096-0.
42. OPENALEX. OpenAlex API[DB/OL]. [2026-12-03]. https://api.openalex.org/works?search=flipped%20classroom%20meta-analysis&per-page=10.
43. OPENALEX. OpenAlex API[DB/OL]. [2026-12-03]. https://api.openalex.org/works?filter=is_oa:true,has_pdf_url:true,type:article&sample=10&seed=7.
44. CROSSREF. Crossref REST API[DB/OL]. [2026-12-03]. https://api.crossref.org/works?query=flipped+classroom+meta-analysis&rows=10.
45. CROSSREF. Crossref REST API[DB/OL]. [2026-12-03]. https://api.crossref.org/works?query.title=attention+is+all+you+need&rows=6.
46. SEMANTIC SCHOLAR. Academic Graph API[DB/OL]. [2026-12-03]. https://api.semanticscholar.org/graph/v1/paper/search?query=flipped+classroom+meta-analysis&limit=10.
47. NATIONAL CENTER FOR BIOTECHNOLOGY INFORMATION. E-utilities: esearch[DB/OL]. [2026-12-03]. https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=flipped+classroom+meta-analysis&sort=relevance&retmax=10&retmode=json.
48. EUROPE PMC. Europe PMC REST API: search[DB/OL]. [2026-12-03]. https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=flipped%20classroom%20meta-analysis&sort=CITED%20desc&format=json&resultType=lite&pageSize=10.
49. EUROPE PMC. Europe PMC REST API: search[DB/OL]. [2026-12-03]. https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE:%22flipped%20classroom%22%20AND%20(TITLE:%22meta-analysis%22%20OR%20ABSTRACT:%22meta-analysis%22)&sort=CITED%20desc&format=json&resultType=lite&pageSize=10.
50. ARXIV. arXiv API[DB/OL]. [2026-12-03]. http://export.arxiv.org/api/query?search_query=all:%22flipped%20classroom%22%20AND%20all:meta&max_results=10.
51. DATACITE. DataCite REST API[DB/OL]. [2026-12-03]. https://api.datacite.org/dois/10.48550/arXiv.1706.03762.
52. OPENALEX. OpenAlex API[DB/OL]. [2026-12-03]. https://api.openalex.org/works/https://doi.org/10.48550/arXiv.1706.03762.
53. OPENALEX. OpenAlex Help: Pulled works[EB/OL]. [2026-12-03]. https://help.openalex.org/data/works/pulled/.
54. OPENALEX. OpenAlex API[DB/OL]. [2026-12-03]. https://api.openalex.org/works/https://doi.org/10.48550/arXiv.2306.08997.
