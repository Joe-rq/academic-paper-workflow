"""参考文献真实性校验用的学术数据库客户端（只用标准库）。

调用方是参考文献真实性校验脚本。它对每条文献这样用本模块：

1. 用 normalize_reference 把 GB/T 7714 文献整理成统一写法，再用 extract_doi 取 DOI；
2. 有 DOI：调 query_crossref_doi，拿返回的 title_match 核对库中题名；对得上的再调
   query_crossref_updates，看这篇有没有撤稿声明；Crossref 里没有的 DOI 再调
   query_openalex_doi，到 OpenAlex 按 DOI 取一次，拿返回的 retracted 看有没有被标成撤稿，
   再拿 pulled 看有没有作者撤回、出版者或托管方下架的标记；
3. 没有 DOI：调 query_openalex_title 按题名搜索，拿返回的 db_year 核对发表年份。

据此调用方把文献归为"已核实 / DOI 不存在 / DOI 真实但题名不符 / 已撤稿 / 库里没搜到 /
接口不可用"。所以本模块把两件事严格分开：没查到（resolved=False、hit=False 或
retracted=False）是查询得出的结论；接口不可用（抛 ApiUnavailable）是这次没问成。
后者不能被当成前者，否则网络一抖，真实文献就会被判成"不存在"。

调用方用线程池（默认 3 个线程）并发校验，所以所有函数都可以在多线程里同时调用。
本模块不缓存查询结果，不打印、不写日志——调用方的输出是一份报告，不能被搅乱。

两个可选的环境变量，每次构造请求时现读，不设也能用：

OPENALEX_API_KEY
    OpenAlex 的 API key。设了（值非空）就以 api_key 查询参数带上。不带 key 只能
    用一份与他人共享的小额度，容易被限流。
CROSSREF_MAILTO
    联系邮箱。设了且值里含 @ 才以 mailto 查询参数带给 Crossref，请求会被放进
    为"留了真实联系方式的人"准备的通道。

查询参数里可能有 key 和邮箱，所以 ApiUnavailable 的消息只写主机名和原因，绝不
带 URL；维护本模块时请保持这一点。
"""

import difflib
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class ApiUnavailable(Exception):
    """数据库接口不可用：网络错误、持续 429、5xx、其它 4xx、响应不是 JSON 对象。

    含义是"这次没问成"，不是"文献不存在"。调用方应把它单独归为"接口不可用"，
    不要吞掉后当成 resolved=False / hit=False 继续往下判。

    消息里只有主机名和原因（状态码或异常类型）：调用方会把消息原样写进报告，而
    请求 URL 的查询串里可能带着 API key 和联系邮箱，所以不要把 URL 拼进消息。
    """


# ------------------------------------------------------------------ DOI 提取

# 裸 DOI：10. + 4–9 位数字 + / + 后缀。后缀到空白、引号、尖括号、左方括号为止——
# 再往后的内容是文献类型标记（[J]、[A]）、HTML 引用写法或句子的其它部分，不属于
# DOI；DOI 内部的圆括号、连字符、点号则都在允许之列，不能切掉。
# 数字只认 ASCII：DOI 的 registrant code 里不会出现全角或其它文字的数字。
# 前瞻断言排除 x10.1000/abc 这种嵌在标识符中间的数字串。
_DOI_BARE_RE = re.compile(r'(?<![A-Za-z0-9_])10\.[0-9]{4,9}/[^\s"<>\[]*')
# doi.org 链接里的 DOI。标记不分大小写；dx.doi.org 也包含它，所以不锚定。
_DOI_LINK_RE = re.compile(r'doi\.org/([^\s"<>\[]*)', re.IGNORECASE)
# 截取、解码之后必须仍是一个完整的 DOI（斜杠后至少一个非空白字符），否则不算。
_DOI_RE = re.compile(r"10\.[0-9]{4,9}/\S+")
_DOI_END_RE = re.compile(r'[\s"<>\[]')
# 粘在结尾的句末标点和包裹符号不属于 DOI。链接常被包在方括号里引用、或放在表格
# 单元格里，结尾会多出 ] 或 |，所以链接形态多去掉这两种。
_BARE_TRAILING = ".,;)"
_LINK_TRAILING = ".,;)]|"


def _link_fragment(raw: str) -> str:
    """把 doi.org/ 之后的原文整理成 DOI 片段：URL 解码、截到结束字符、去尾。"""
    decoded = urllib.parse.unquote(raw)
    # 解码可能把 %20、%3C 之类还原成空白或尖括号，DOI 同样到此为止。
    end = _DOI_END_RE.search(decoded)
    if end is not None:
        decoded = decoded[: end.start()]
    return decoded.rstrip(_LINK_TRAILING)


def extract_doi(text: str) -> str | None:
    """从一条参考文献文本里取出最先出现的 DOI；找不到返回 None。

    裸 DOI 和 doi.org 链接两种写法都找，再按起点排序。同一处 DOI 两种写法都会
    命中，但链接写法的起点是 doi.org 标记，更靠前，所以链接优先——它会做 URL
    解码（%2F 还原成 /），才能还原出带斜杠的 DOI。

    排在前面、但整理后不是完整 DOI 的候选（如 doi.org/10.1/short）直接跳过，
    继续看后面的：它不是 DOI，不该挡住真正的那个。返回值保持原文大小写，便于
    在报告里与原文献逐字对照。
    """
    if not text:
        return None
    candidates: list[tuple[int, str]] = []
    for match in _DOI_LINK_RE.finditer(text):
        candidates.append((match.start(), _link_fragment(match.group(1))))
    for match in _DOI_BARE_RE.finditer(text):
        candidates.append((match.start(), match.group(0).rstrip(_BARE_TRAILING)))
    candidates.sort(key=lambda item: item[0])
    for _, doi in candidates:
        if _DOI_RE.fullmatch(doi):
            return doi
    return None


# 下面两个函数（normalize_reference 与 normalize_english_authors）是参考文献的归一化规则，
# build_academic_docx.py 与调用本模块的校验脚本共用同一份：改了这里，两边的写法会一起变。
# 作用：把一条参考文献整理成统一写法——全角逗号、冒号、括号转半角，压缩空白，
# 规范 [J] 这类类型标记前的空格，西文作者姓全大写、名字缩写不带点，句末补句点。
# 调用方会在文本前面加上 "[编号] " 再传进来；normalize_reference 依赖模块级的 re
# 与本文件里对 normalize_english_authors 的定义，所以 import re 不能换成别的写法。
def normalize_reference(text: str) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    text = text.replace("：", ":")
    text = text.replace("，", ",")
    text = text.replace("（", "(").replace("）", ")")
    text = text.replace(" (Eds.)", "")
    text = re.sub(r"\s+\[([A-Z]+(?:/[A-Z]+)?)\]", r"[\1]", text)
    text = re.sub(r"\]\s+\.", "].", text)
    text = re.sub(r"\s*:\s*", ": ", text)
    text = re.sub(r"\s*,\s*", ", ", text)
    text = normalize_english_authors(text)
    if not text.endswith("."):
        text += "."
    return text


def normalize_english_authors(text: str) -> str:
    """GB/T 7714 style: uppercase western surnames and keep initials undotted."""
    if not re.match(r"^\[\d+\]\s+[A-Za-z]", text):
        return text
    prefix, rest = text.split("] ", 1)
    author_part, sep, title_part = rest.partition(". ")
    if not sep:
        return text

    normalized_authors = []
    for author in author_part.split(", "):
        author = author.strip()
        match = re.match(r"^([A-Za-z][A-Za-z'\- ]*?)\s+([A-Z](?:\s+[A-Z])*)$", author)
        if match:
            surname = match.group(1).upper()
            initials = match.group(2).replace(".", "")
            normalized_authors.append(f"{surname} {initials}")
        else:
            normalized_authors.append(author.upper() if re.match(r"^[A-Za-z'\- ]+$", author) else author)
    return f"{prefix}] {', '.join(normalized_authors)}. {title_part}"


# ------------------------------------------------------------------ 题名比较

# 版次括号：括号里含 ed.、edition 或 版 的整个括号。同一本书不同版次的题名相同，
# 算不算同一个题名时，不该因为版次标注而判负；其余括号（如丛书名）是题名的
# 一部分，保留。全角括号也要认，中文文献写的是"（第3版）"。
_EDITION_PAREN_RE = re.compile(r"\([^()]*\)|（[^（）]*）")
# ed. 与 edition 必须是独立的词：expedition、Red. 这类词里恰好含着同样的字母，
# 不是版次标注。版 是汉字，没有词边界可讲，按子串认（第N版、修订版都算）。
_EDITION_WORD_RE = re.compile(r"\bed\.|\bedition\b", re.IGNORECASE)
# 题名里的这些标点当作空格：期刊与数据库对冒号、破折号、括号、下划线的写法
# 不统一，比较时不该让它们造成差异。
_PUNCT_TO_SPACE = str.maketrans({ch: " " for ch in ".,;:!?()[]\"'—–-_/"})
# 英文冠词。参考文献里的题名常省略开头的 The / A / An，所以比较时不参与。
_ENGLISH_ARTICLES = frozenset({"the", "a", "an"})
# 两个题名算"同一个"的合格线。
_TITLE_THRESHOLD = 0.70
# OpenAlex 候选的发表年份与期望年份相同时的加分，用来在同分候选里偏向对的那条。
_YEAR_BONUS = 0.05


def _drop_edition_parens(title: str) -> str:
    """去掉版次括号，其它括号原样保留。"""

    def drop_if_edition(match: re.Match[str]) -> str:
        inner = match.group(0)[1:-1]
        if _EDITION_WORD_RE.search(inner) or "版" in inner:
            return ""
        return match.group(0)

    return _EDITION_PAREN_RE.sub(drop_if_edition, title)


def _title_key(title: str) -> str:
    """题名的比较用规范串：去版次括号、不分大小写、标点当空格、去掉英文冠词。

    比较的是整理后的整串而不是词集合：中文题名没有空格，按词切分的做法对中文
    不成立。
    """
    text = _drop_edition_parens(title).casefold().translate(_PUNCT_TO_SPACE)
    # split() 顺带把连续空白压成一个分隔、去掉首尾空白。
    words = [word for word in text.split() if word not in _ENGLISH_ARTICLES]
    return " ".join(words)


def _title_similarity(a: str | None, b: str | None) -> float:
    """两个题名的相似度（0 到 1）。任一方缺失或整理后为空记 0。

    只剩冠词或标点的题名（如 "The"）整理后是空串，没有可比的内容，不能当成
    两个空串相等。
    """
    if not a or not b:
        return 0.0
    key_a, key_b = _title_key(a), _title_key(b)
    if not key_a or not key_b:
        return 0.0
    return difflib.SequenceMatcher(None, key_a, key_b).ratio()


# ------------------------------------------------------------------ 查询

# 两个接口的入口地址；主机名同时是限速表的键。Crossref 有两个：按 DOI 取单条，
# 以及带筛选条件的列表（查更新记录用）。
_CROSSREF_WORKS_URL = "https://api.crossref.org/works/"
_CROSSREF_LIST_URL = "https://api.crossref.org/works"
_OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def _first_title(message: object) -> str | None:
    """取 Crossref message.title 的第一个元素；缺失、为空或类型不对时返回 None。

    接口返回的 JSON 不归本模块控制，类型不对时应当按"没有题名"处理，而不是
    让一次校验因 TypeError 中断。
    """
    if not isinstance(message, dict):
        return None
    titles = message.get("title")
    if not isinstance(titles, list) or not titles:
        return None
    first = titles[0]
    # 空白题名等于没有题名：否则调用方会在报告里看到一个"有题名但不符"的假象。
    return first if isinstance(first, str) and first.strip() else None


def query_crossref_doi(
    doi: str, title: str | None, timeout: float | None = None
) -> dict:
    """按 DOI 查 Crossref，返回 resolved / title_match / db_title 三个键。

    resolved=False 表示 Crossref 里没有这个 DOI，不等于它未注册（arXiv 一类的 DOI
    登记在别的机构）；resolved=True 时 db_title 是库中第一个题名
    （没有则 None），title_match 表示库中题名和传入的 title 算不算同一个题名。
    title 为 None 或空串时 title_match 为 False，db_title 照常返回。
    接口不可用时 ApiUnavailable 原样向外传播，由调用方归为"接口不可用"。
    timeout 是单次请求的超时秒数；不传时用传输层的默认超时。
    """
    unresolved = {"resolved": False, "title_match": False, "db_title": None}
    # 空 DOI 不发请求：/works/ 后面什么都没有时打到的是 Crossref 的列表接口，
    # 会返回 200 并被误判成"DOI 已注册"。
    if not doi:
        return unresolved
    # DOI 放在路径里：斜杠保持原样，空格、?、#、非 ASCII 字符按路径规则编码，
    # 否则它们会被当成 URL 结构的一部分。
    url = _CROSSREF_WORKS_URL + urllib.parse.quote(doi, safe="/")
    mailto = os.environ.get("CROSSREF_MAILTO", "").strip()
    if "@" in mailto:
        url += "?" + urllib.parse.urlencode({"mailto": mailto})
    data = _http_get_json(url) if timeout is None else _http_get_json(url, timeout)
    # 404 时传输层返回空对象，即 Crossref 里没有这个 DOI。
    if not isinstance(data, dict) or not data:
        return unresolved
    db_title = _first_title(data.get("message"))
    return {
        "resolved": True,
        "title_match": _title_similarity(title, db_title) >= _TITLE_THRESHOLD,
        "db_title": db_title,
    }


def _is_retraction(item: object) -> bool:
    """这条 Crossref 记录是不是撤稿声明：update-to 里有一项的类型是 retraction。

    更新记录的类型还有更正（correction）、勘误（erratum）、关注声明
    （expression_of_concern）、撤回（withdrawal）等；只有 retraction 算撤稿。
    """
    if not isinstance(item, dict):
        return False
    targets = item.get("update-to")
    if not isinstance(targets, list):
        return False
    return any(
        isinstance(target, dict) and target.get("type") == "retraction" for target in targets
    )


def query_crossref_updates(doi: str, timeout: float | None = None) -> dict:
    """按 DOI 查 Crossref 里更新过这篇文献的记录，返回 retracted 与 notice 两个键。

    更新记录是事后发布的另一篇文献（更正、撤稿声明一类），它的 update-to 指向被更新的
    那篇；被撤稿那篇自己的记录里没有标准的撤稿字段，所以得另外查一次。其中有撤稿声明
    时 retracted=True，notice 是先出现的那份撤稿声明的题名（没有题名则 None）；没有
    更新记录、或只有更正一类时 retracted=False，notice 为 None。
    接口不可用时 ApiUnavailable 原样向外传播，由调用方归为"接口不可用"。
    timeout 是单次请求的超时秒数；不传时用传输层的默认超时。
    """
    clean = {"retracted": False, "notice": None}
    if not doi:
        return clean
    params = {"filter": f"updates:{doi}"}
    mailto = os.environ.get("CROSSREF_MAILTO", "").strip()
    if "@" in mailto:
        params["mailto"] = mailto
    url = _CROSSREF_LIST_URL + "?" + urllib.parse.urlencode(params)
    if timeout is None:
        data = _http_get_json(url, interval=_CROSSREF_LIST_INTERVAL)
    else:
        data = _http_get_json(url, timeout, _CROSSREF_LIST_INTERVAL)
    message = data.get("message") if isinstance(data, dict) else None
    items = message.get("items") if isinstance(message, dict) else None
    for item in items if isinstance(items, list) else ():
        if _is_retraction(item):
            return {"retracted": True, "notice": _first_title(item)}
    return clean


def _pick_candidate(results: object, title: str, year: int | None) -> dict | None:
    """在 OpenAlex 的候选里挑出得分最高的那条；没有合格候选返回 None。"""
    best: dict | None = None
    best_score = 0.0
    items = results if isinstance(results, list) else ()
    for item in items:
        if not isinstance(item, dict):
            continue
        db_title = item.get("title")
        # 题名为 None、缺失或不是字符串的候选不参与。
        if not isinstance(db_title, str):
            continue
        score = _title_similarity(title, db_title)
        if score < _TITLE_THRESHOLD:
            continue
        if year is not None and item.get("publication_year") == year:
            score += _YEAR_BONUS
        # 严格大于才替换：得分相同时保留先出现的那个。
        if best is None or score > best_score:
            best, best_score = item, score
    return best


def query_openalex_title(
    title: str | None, year: int | None = None, timeout: float | None = None
) -> dict:
    """按题名搜 OpenAlex，返回 hit / db_title / db_year 三个键。

    候选里题名相似度达标的才参与挑选；得分是相似度加年份加成（候选年份与 year
    相同加 0.05），得分相同取在结果里先出现的。hit=True 时 db_title 是该候选
    题名的原文，db_year 是它的发表年份（库里没登记、或登记的不是整数，就是
    None）。年份加成只决定挑中哪一条，挑中之后年份对不对得上由调用方判断。
    题名为 None 或空串时不发请求，直接返回未命中。
    接口不可用时 ApiUnavailable 原样向外传播。
    timeout 是单次请求的超时秒数；不传时用传输层的默认超时。
    """
    miss = {"hit": False, "db_title": None, "db_year": None}
    if not title:
        return miss
    # 检索词去掉版次括号：拿"Machine Learning（第3版）"去搜不如拿书名去搜。
    search = _drop_edition_parens(title).strip()
    # 检索词为空（题名只有版次括号或空白）时，任何候选的相似度都是 0，发请求也
    # 必然未命中，所以不发，省下额度。
    if not search:
        return miss
    params: dict[str, str] = {
        "search": search,
        "per-page": "5",
        "select": "title,publication_year",
    }
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if api_key:
        params["api_key"] = api_key
    url = _OPENALEX_WORKS_URL + "?" + urllib.parse.urlencode(params)
    data = _http_get_json(url) if timeout is None else _http_get_json(url, timeout)
    results = data.get("results") if isinstance(data, dict) else None
    picked = _pick_candidate(results, title, year)
    if picked is None:
        return miss
    db_year = picked.get("publication_year")
    if not isinstance(db_year, int):
        db_year = None
    return {"hit": True, "db_title": picked["title"], "db_year": db_year}


def query_openalex_doi(doi: str, title: str | None, timeout: float | None = None) -> dict:
    """按 DOI 从 OpenAlex 取一条记录，返回 resolved / title_match / db_title / retracted / pulled。

    用在 Crossref 里查不到的 DOI 上：DOI 不都登记在 Crossref（arXiv 的预印本登记在
    DataCite），Crossref 查不到不等于 DOI 是编的。前三个键的含义与 query_crossref_doi
    的返回值相同。retracted 是这条记录的 is_retracted：Retraction Watch 把这个 DOI 列为
    已撤稿且没有恢复，或 Crossref、PubMed 记有它的撤稿，或题名以“Retracted”开头时为
    True。pulled 是 is_pulled：作者撤回、出版者或托管方下架时为 True，只作人工核实线索，
    不等同于已撤稿。题名为 None 或空串时 title_match 是 False，db_title 照常返回。
    取单条不计额度：2026-12-03 实测响应头里的 x-ratelimit-credits-used 是 0，与
    OpenAlex 帮助中心的费用说明一致。
    接口不可用时 ApiUnavailable 原样向外传播。
    timeout 是单次请求的超时秒数；不传时用传输层的默认超时。
    """
    unresolved = {
        "resolved": False,
        "title_match": False,
        "db_title": None,
        "retracted": False,
        "pulled": False,
    }
    # 空 DOI 不发请求，理由同 query_crossref_doi：/works/ 后面什么都没有时打到的是列表接口。
    if not doi:
        return unresolved
    # DOI 是这条记录的 ID，跟在 /works/ 后面；只取题名、撤稿和下架标记，别的字段用不上。
    params: dict[str, str] = {"select": "title,is_retracted,is_pulled"}
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if api_key:
        params["api_key"] = api_key
    url = (
        _OPENALEX_WORKS_URL
        + "/https://doi.org/"
        + urllib.parse.quote(doi, safe="/")
        + "?"
        + urllib.parse.urlencode(params)
    )
    data = _http_get_json(url) if timeout is None else _http_get_json(url, timeout)
    # 404 时传输层返回空对象，也就是 OpenAlex 里没有这个 DOI。
    if not isinstance(data, dict) or not data:
        return unresolved
    db_title = data.get("title")
    if not isinstance(db_title, str) or not db_title.strip():
        db_title = None
    return {
        "resolved": True,
        "title_match": _title_similarity(title, db_title) >= _TITLE_THRESHOLD,
        "db_title": db_title,
        # 只认布尔值 True：字段缺失或类型不对，都当没标撤稿。
        "retracted": data.get("is_retracted") is True,
        # 下架标记同样只认布尔值 True；它只触发人工核实，不等同于已撤稿。
        "pulled": data.get("is_pulled") is True,
    }


# ------------------------------------------------------------------ 传输层

# 同一主机相邻两次请求的开始时刻至少相隔这么多秒，这是对对方服务的礼貌，也
# 避免 3 个线程并发时触发限流。不同主机互不等待。
_HOST_MIN_INTERVALS = {"api.crossref.org": 0.2, "api.openalex.org": 0.15}
_DEFAULT_MIN_INTERVAL = 1.0
# Crossref 的列表接口在公共通道里限速更严：响应头写的是每秒 1 次，按 DOI 取单条是
# 每秒 5 次（2026-12-03 实测）。查更新记录走列表接口，所以单独给它一个间隔。
_CROSSREF_LIST_INTERVAL = 1.0
# 429 与 5xx 多半是对方暂时过载：等 2 秒再试，最多重试 3 次（共请求 4 次）。
# 固定 2 秒而不是指数退避：总等待上限 6 秒可预期，批量校验时不至于被一个
# 接口拖住太久。
_RETRY_WAIT = 2.0
_MAX_RETRIES = 3
# User-Agent 写明产品名，接口方据此识别请求来源。不放邮箱、用户名或本机路径：
# 联系方式只经 CROSSREF_MAILTO 以查询参数传递。
_USER_AGENT = "academic-paper-workflow"

# 每个主机一把锁：持锁期间"等间隔 + 发请求"是一个整体，同一主机的请求因此
# 被串行化，间隔不会被并发线程绕过；不同主机各用各的锁，互不等待。
_host_locks: dict[str, threading.Lock] = {}
_host_locks_guard = threading.Lock()
# 各主机下一次允许发请求的时刻（time.monotonic 读数），只由持该主机锁的线程读写。
_next_allowed: dict[str, float] = {}


def _lock_for(host: str) -> threading.Lock:
    """取某主机的限速锁，没有就建一把。"""
    with _host_locks_guard:
        lock = _host_locks.get(host)
        if lock is None:
            lock = _host_locks[host] = threading.Lock()
        return lock


def _send(
    request: urllib.request.Request, host: str, interval: float, timeout: float
) -> http.client.HTTPResponse:
    """等到该主机的发送窗口再把请求发出去，返回响应对象（响应体尚未读取）。

    发请求必须在持锁期间进行，不能"先预约一个时刻、放锁后再等"：那样多个
    线程会各自等待、各自发送，预约的先后与实际发送的先后对不上，间隔就守不住。
    响应体的读取放在锁外，慢响应不会连带拖住同主机的其它请求。
    """
    with _lock_for(host):
        while True:
            remaining = _next_allowed.get(host, 0.0) - time.monotonic()
            if remaining <= 0:
                break
            # 循环而不是只睡一次：sleep 偶尔提前返回时再补足。
            time.sleep(remaining)
        _next_allowed[host] = time.monotonic() + interval
        return urllib.request.urlopen(request, timeout=timeout)


def _host_of(url: str) -> str:
    """URL 里的主机名（小写）；没有主机名时返回空串，按"其它主机"限速。"""
    return urllib.parse.urlsplit(url).hostname or ""


def _is_transient(status: int) -> bool:
    """这个状态码值不值得重试：限流与服务端错误多半是暂时的。"""
    return status == 429 or 500 <= status < 600


def _http_get_json(url: str, timeout: float = 8.0, interval: float | None = None) -> dict:
    """GET 一个返回 JSON 对象的地址，返回解析后的 dict。本模块唯一的出网点。

    - 404 返回空对象：调用方把它当作"没查到"，这不是错误。
    - 429 与 5xx 等 2 秒后重试，最多重试 3 次；仍失败抛 ApiUnavailable。
    - 其它 4xx 不重试；网络层问题（解析失败、连不上、超时、连接被断开等）也不
      重试——重试只对"对方暂时忙"有意义。
    - 响应体不是合法 JSON、顶层不是对象、或为空，抛 ApiUnavailable。
    - interval 是同一主机相邻两次请求的最小间隔秒数；不传时按主机查限速表，限速
      比主机默认值更严的接口（如 Crossref 的列表接口）由调用方自己指定。

    有底层异常时用 raise ... from 保留原因链，消息只写主机名与原因。
    不缓存结果：同一个地址查两次就发两次请求，校验要的是当下的真实情况。
    """
    host = _host_of(url)
    label = host or "未知主机"
    if interval is None:
        interval = _HOST_MIN_INTERVALS.get(host, _DEFAULT_MIN_INTERVAL)
    # 每次尝试都新建 Request：重试时不沿用上一次可能被 opener 的处理器改动过的对象。
    for attempt in range(1, _MAX_RETRIES + 2):
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/json", "User-Agent": _USER_AGENT},
            method="GET",
        )
        try:
            response = _send(request, host, interval, timeout)
            with response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return {}
            if not _is_transient(exc.code):
                raise ApiUnavailable(f"{label} 返回 HTTP {exc.code}") from exc
            if attempt > _MAX_RETRIES:
                raise ApiUnavailable(
                    f"{label} 持续返回 HTTP {exc.code}"
                    f"（已重试 {_MAX_RETRIES} 次仍失败）"
                ) from exc
            time.sleep(_RETRY_WAIT)
        # URLError 是 OSError 的子类，TimeoutError、连接被断开也都是 OSError；
        # http.client 的异常（状态行不合法、读到一半连接断开）不是，要单独列出。
        except (OSError, http.client.HTTPException) as exc:
            # 只写异常类型名：有些异常的消息里带着 URL 的路径或查询串。
            raise ApiUnavailable(f"{label} 请求失败（{type(exc).__name__}）") from exc
        else:
            break
    try:
        data = json.loads(body.decode("utf-8"))
    # JSONDecodeError 与 UnicodeDecodeError 都是 ValueError 的子类。
    except ValueError as exc:
        raise ApiUnavailable(
            f"{label} 的响应不是合法的 UTF-8 JSON（{type(exc).__name__}）"
        ) from exc
    # 顶层类型名（list、str 等）可以写进消息，值不行——值可能回显了请求内容。
    if not isinstance(data, dict):
        kind = type(data).__name__
        raise ApiUnavailable(f"{label} 的响应 JSON 顶层不是对象（{kind}）")
    return data
