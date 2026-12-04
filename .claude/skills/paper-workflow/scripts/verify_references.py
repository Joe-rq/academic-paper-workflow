"""参考文献真实性校验：检查一篇 Markdown 论文的参考文献表，找出疑似 AI 编造的文献。

每条文献先做格式检查（不联网），再按情况做存在性检查（联网，请求全部经由同目录的
_academic_db 模块发出）。有 DOI 的先问 Crossref，那里没有的再问 OpenAlex；没有 DOI 的
只拿题名到 OpenAlex 搜，题名相近且发表年份一致才算核实。库里查不到不等于文献不存在，
只提示人工核对；能当作编造证据的只有“DOI 在 Crossref 与 OpenAlex 都查不到”和“DOI 已注册
但题名对不上”两种。核对上之后再看撤稿：在 Crossref 核对上的，查一次 Crossref 有没有这篇的
撤稿声明；只在 OpenAlex 核对上的，看 OpenAlex 记录里的撤稿标记。已撤稿的算必须处理；著录里
已写明“已撤稿”或“RETRACTED”的不算，只在报告里提示。

用法：
  python verify_references.py --input paper.md            格式检查 + 存在性检查（联网）
  python verify_references.py --input paper.md --offline   只做格式检查，不联网
  python verify_references.py --input paper.md --json      结果以 JSON 打印到标准输出

退出码：0 通过（没有必须处理的问题，也没有因接口不可用没能核实的条目）；1 有必须处理的问题
（格式错误、DOI 不存在、DOI 与题名不符、已撤稿）；3 没有必须处理的问题，但有因接口不可用
没能核实的条目，不能算通过；2 参数或输入文件有问题。
"""

import argparse
import json
import math
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import NoReturn

import _academic_db
import validate_citations

# 十个状态标识和文本报告里的标签，别的程序和文档要认，不能改写。
STATUS_LABELS = {
    "verified": "已核实",
    "retracted": "已撤稿",
    "retracted_noted": "已撤稿（著录已注明）",
    "suspect": "DOI 不存在（疑似编造）",
    "mismatch": "DOI 与题名不符",
    "manual": "需人工核实",
    "skip": "跳过",
    "offline": "接口不可用",
    "format_error": "格式错误",
    "format_ok": "格式通过",
}
MUST_FIX = ("format_error", "suspect", "mismatch", "retracted")
# 这些类型的文献本来就不进学术数据库，查了也是白查。
SKIP_TYPES = frozenset({"S", "Z", "R", "P", "A", "EB", "DB", "CP", "EB/OL", "DB/OL", "CP/OL"})
HIGH, MEDIUM = "HIGH", "MEDIUM"

REFS_HEADING_RE = re.compile(r"^#+\s*参考文献\s*$")
HEADING_RE = re.compile(r"^#+\s")
ENTRY_RE = re.compile(r"^\[(\d+)\]\s+(.+)$")
NUMBER_PREFIX_RE = re.compile(r"^\[\d+\]\s*")
TYPE_MARK_RE = re.compile(r"\[([A-Z]+(?:/[A-Z]+)?)\]")
# 年份前后不能挨着单词字符（字母、数字、下划线、汉字都算）。
YEAR_RE = re.compile(r"(?<!\w)[0-9]{4}(?!\w)")
PENDING_RE = re.compile(r"\[(?:待人工核验|待补充|待确认|待完善)[^\]]*\]")
# 著录里写了这几个字，说明作者知道这篇文献已撤稿。英文只认全大写或首字母大写的写法：
# 题名里小写的 retracted 是在谈论撤稿这件事，不是标注。
RETRACTED_NOTE_RE = re.compile(r"RETRACTED|Retracted|撤稿")
URL_RE = re.compile(r"https?://\S+")
DIGITS_RE = re.compile(r"[0-9]+")

YEAR_RANGE = (1900, 2099)
DEFAULT_TIMEOUT = 8.0
DEFAULT_PARALLEL = 3


class Bail(Exception):
    """带着退出码和一句说明中止，由 main 统一打印到标准错误。"""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Format:
    """一条文献的格式检查结果。"""

    type_mark: str | None
    year: int | None
    author: str
    title: str
    doi: str | None
    issues: list[tuple[str, str]]

    @property
    def blocked(self) -> bool:
        return any(tier == HIGH for tier, _ in self.issues)


@dataclass
class Reference:
    """一条文献的最终结果。"""

    num: int
    raw: str
    fmt: Format | None
    status: str
    evidence: str
    action: str

    def to_dict(self) -> dict:
        fmt = self.fmt
        return {
            "num": self.num,
            "raw": self.raw,
            "type": fmt.type_mark if fmt else None,
            "year": fmt.year if fmt else None,
            "doi": fmt.doi if fmt else None,
            "format_issues": [list(issue) for issue in fmt.issues] if fmt else [],
            "status": self.status,
            "evidence": self.evidence,
            "action": self.action,
        }


def hide_urls(text: object) -> str:
    """异常消息里万一带着请求地址，报告里不能出现，换成占位。"""
    return URL_RE.sub("[地址略]", str(text).strip())


def describe(exc: BaseException) -> str:
    """异常的类型名和消息；消息为空就只有类型名。"""
    message = hide_urls(exc)
    return f"{type(exc).__name__}：{message}" if message else type(exc).__name__


def clip(text: object, limit: int) -> str:
    """截到 limit 个字符以内，超了就留出一个省略号；空的或不是字符串返回空串。"""
    if not isinstance(text, str) or not text.strip():
        return ""
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def head(text: str, count: int) -> str:
    """带出题名的前 count 个字符；被截断时在后面加省略号。"""
    return text[:count] + ("…" if len(text) > count else "")


# ---------------------------------------------------------------- 命令行


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.exit(2, f"参数不合法：{message}\n")


def parse_timeout(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError:
        seconds = math.nan
    # nan、inf 都不算“正数秒”。
    if not (math.isfinite(seconds) and seconds > 0):
        raise Bail(2, f"参数不合法：--timeout 要是正数秒（可带小数），收到的是“{value}”")
    return seconds


def parse_parallel(value: str) -> int:
    if not DIGITS_RE.fullmatch(value) or int(value) < 1:
        raise Bail(2, f"参数不合法：--max-parallel 要是不小于 1 的整数，收到的是“{value}”")
    return int(value)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = Parser(description="检查 Markdown 论文的参考文献表，找出疑似 AI 编造的文献。")
    parser.add_argument("--input", required=True, metavar="文件", help="Markdown 论文，UTF-8 编码")
    parser.add_argument("--offline", action="store_true", help="只做格式检查，不联网")
    parser.add_argument("--json", action="store_true", help="结果以 JSON 打印到标准输出")
    parser.add_argument(
        "--timeout",
        default=str(DEFAULT_TIMEOUT),
        metavar="秒",
        help="单次请求的超时秒数，可带小数（默认 8）",
    )
    parser.add_argument(
        "--max-parallel",
        default=str(DEFAULT_PARALLEL),
        metavar="个数",
        help="存在性检查同时进行的查询数（默认 3）",
    )
    args = parser.parse_args(argv)
    args.timeout = parse_timeout(args.timeout)
    args.max_parallel = parse_parallel(args.max_parallel)
    return args


def relax_streams() -> None:
    # Windows 的 GBK 控制台编不出的字符用替代字符显示，不让程序崩。
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def read_paper(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise Bail(2, f"输入文件不是 UTF-8 文本：{path}（{exc.reason}）") from None
    except FileNotFoundError:
        raise Bail(2, f"输入文件不存在：{path}") from None
    except IsADirectoryError:
        raise Bail(2, f"输入路径是目录，不是文件：{path}") from None
    except OSError as exc:
        raise Bail(2, f"读不了输入文件 {path}（{type(exc).__name__}）") from None


# ---------------------------------------------------------------- 找条目


def find_section_lines(md_text: str) -> list[str] | None:
    """取“参考文献”标题到下一个标题之间的行；没有这个标题返回 None。"""
    lines = md_text.splitlines()
    start = next(
        (i + 1 for i, line in enumerate(lines) if REFS_HEADING_RE.match(line.strip())),
        None,
    )
    if start is None:
        return None
    end = next(
        (j for j in range(start, len(lines)) if HEADING_RE.match(lines[j].strip())),
        len(lines),
    )
    return lines[start:end]


def parse_entries(section_lines: list[str]) -> list[tuple[int, str]]:
    """形如“[编号] 正文”的行各算一条，按编号升序；别的行不看。"""
    entries = []
    for line in section_lines:
        match = ENTRY_RE.match(line.strip())
        if match:
            entries.append((int(match.group(1)), match.group(2)))
    entries.sort(key=lambda entry: entry[0])
    return entries


# ---------------------------------------------------------------- 格式检查


def find_year(text: str) -> int | None:
    for match in YEAR_RE.finditer(text):
        number = int(match.group(0))
        if YEAR_RANGE[0] <= number <= YEAR_RANGE[1]:
            return number
    return None


def check_format(num: int, raw: str, this_year: int) -> Format:
    # 整理：带上编号交给现成模块，再把编号去掉。
    normalized = _academic_db.normalize_reference(f"[{num}] {raw}")
    text = NUMBER_PREFIX_RE.sub("", normalized, count=1)

    mark = TYPE_MARK_RE.search(text)
    type_mark = mark.group(1) if mark else None
    year = find_year(text)

    author = title = ""
    if mark:
        author, _, title = text[: mark.start()].partition(". ")
        author, title = author.strip(), title.strip()

    doi = _academic_db.extract_doi(text)

    issues: list[tuple[str, str]] = []
    if type_mark is None:
        issues.append((HIGH, "缺类型标记，著录里没有 [J]、[M] 这类类型标记，请补上"))
    if year is None:
        issues.append((HIGH, "缺年份，著录里找不到 1900 到 2099 之间的年份，请补上出版年份"))
    elif year > this_year + 1:
        issues.append((HIGH, f"年份越界，{year} 晚于 {this_year + 1}（今年加一），请核对年份"))
    pending = PENDING_RE.findall(raw)
    if pending:
        issues.append((HIGH, f"带未核对标记，{'、'.join(pending)}，请核对后删掉标记"))
    if mark:
        if not author:
            issues.append((MEDIUM, "作者为空，类型标记前面没有作者，请补上"))
        if not title:
            issues.append((MEDIUM, "题名为空，没能切出题名（作者和题名之间应是句点加空格），请检查"))
    return Format(type_mark, year, author, title, doi, issues)


# ---------------------------------------------------------------- 存在性检查


def manual_by_title(fmt: Format) -> tuple[str, str, str]:
    # 题名搜不到：英文文献和中文文献给不同的核对渠道。
    first = fmt.title[:1]
    if first.isascii() and first.isalpha():
        evidence = "按题名在 OpenAlex 没搜到；搜不到不等于不存在"
        action = f"请用 Google Scholar 等学术搜索引擎按题名核对：{head(fmt.title, 30)}"
    else:
        evidence = "按题名在 OpenAlex 没搜到；中文文献收录不全，搜不到不等于不存在"
        action = f"请到知网、万方等中文期刊数据库按题名检索核对：{head(fmt.title, 30)}"
    return "manual", evidence, action


def decide(fmt: Format, noted: bool, timeout: float) -> tuple[str, str, str]:
    # 只做判定和发查询；异常由 check_existence 接住。noted 是著录里有没有写明已撤稿。
    if fmt.type_mark in SKIP_TYPES:
        return (
            "skip",
            f"类型 [{fmt.type_mark}] 是标准、报告、网页一类，不进学术数据库，没查库",
            "请到原始发布渠道核对",
        )
    if fmt.doi:
        where = f"DOI {fmt.doi} 在 Crossref 已注册"
        result = _academic_db.query_crossref_doi(fmt.doi, fmt.title, timeout=timeout)
        via_openalex = not result["resolved"]
        if via_openalex:
            # Crossref 不是唯一的 DOI 登记机构：arXiv 这类预印本的 DOI 登记在 DataCite，
            # 在 Crossref 查不到，不等于 DOI 是编的。所以再按 DOI 到 OpenAlex 取一次
            # （不计额度），两个库里都没有才当作编造证据。
            result = _academic_db.query_openalex_doi(fmt.doi, fmt.title, timeout=timeout)
            if not result["resolved"]:
                return (
                    "suspect",
                    f"DOI {fmt.doi} 在 Crossref 与 OpenAlex 都查不到，高度疑似编造",
                    "请核对 DOI；确实查不到就删掉这条，或换成真实文献",
                )
            where = f"DOI {fmt.doi} 在 Crossref 未注册，在 OpenAlex 有记录"
        if result["title_match"]:
            base = f"{where}，库中题名与著录题名一致"
            if via_openalex:
                # 这条路径查不了 Crossref 的更新记录，撤稿看 OpenAlex 记录自带的标记：取记录
                # 时一并带回，不多发请求。标记每晚重建一次，比 Crossref 的更新记录晚出现。
                retracted = result["retracted"]
                mark = how = "记录被 OpenAlex 标成了已撤稿"
            else:
                # 存在与题名都对上了，再看有没有撤稿声明：被撤稿的文献不查出来，等于放行。
                updates = _academic_db.query_crossref_updates(fmt.doi, timeout=timeout)
                retracted = updates["retracted"]
                how = f"撤稿声明《{clip(updates['notice'], 60)}》"
                mark = f"已有{how}"
            if not retracted:
                if via_openalex and result["pulled"]:
                    return (
                        "manual",
                        f"{base}，但 OpenAlex 记录显示该作品已下架（is_pulled）；这不等同于已撤稿",
                        "请到原始发布页面确认是作者撤回，还是出版者、托管方下架，"
                        "并核对是否应改引其他版本",
                    )
                return "verified", base, ""
            if noted:
                return "retracted_noted", f"{base}；这篇文献已撤稿（{how}），著录里已注明", ""
            return (
                "retracted",
                f"{base}，但{mark}",
                "请确认这条文献还要不要引：不引就删掉；确要引用（如为讨论撤稿本身），"
                "在题名后面加注“（已撤稿）”后重新校验",
            )
        db_title = clip(result.get("db_title"), 40) or "库里没有登记题名"
        if not fmt.title:
            # 没切出题名就没法比对：不是比对不上，不能当成编造证据。
            return (
                "manual",
                f"{where}，但著录里没切出题名、没法比对（库中题名《{db_title}》）",
                "请对照库中题名修正著录，再重新校验",
            )
        return (
            "mismatch",
            f"{where}，但库中题名《{db_title}》与著录题名不一致，高度疑似张冠李戴",
            "请核对 DOI 指向的是不是这篇文献；不是就改正 DOI 或题名",
        )
    if not fmt.title:
        return (
            "manual",
            "没有 DOI，也没能从著录里取出题名，没法查库",
            "请人工核对，并把题名补进著录",
        )
    result = _academic_db.query_openalex_title(fmt.title, fmt.year, timeout=timeout)
    if result["hit"]:
        found = f"按题名在 OpenAlex 搜到《{clip(result.get('db_title'), 40)}》"
        db_year = result.get("db_year")
        # 题名相近不等于同一篇：题名一字不差的另一篇也搜得到，年份也对得上才算核实；
        # 对不上只提示人工核对，不是编造证据。
        if db_year == fmt.year:
            return "verified", f"{found}，发表年份与著录一致", ""
        if db_year is None:
            return (
                "manual",
                f"{found}，但库里这条没登记发表年份，没法确认是同一篇",
                "请对照作者和出处人工核对；确认是这一篇就不用改",
            )
        return (
            "manual",
            f"{found}，但它的发表年份是 {db_year}，与著录的 {fmt.year} 不一致，"
            "可能是同名的另一篇",
            "请对照作者和出处人工核对：引错了就改正题名，年份写错了就改正年份",
        )
    return manual_by_title(fmt)


def check_existence(fmt: Format, timeout: float, noted: bool) -> tuple[str, str, str]:
    try:
        return decide(fmt, noted, timeout)
    except _academic_db.ApiUnavailable as exc:
        reason = hide_urls(exc) or "原因未说明"
        return (
            "offline",
            f"这次没问成（{reason}），没能核实",
            "请稍后重新运行；等不及就先人工核对",
        )
    except BaseException as exc:
        # 退出和中断归主线程管；工作线程里冒出来的任何异常都只算这一条出错。
        return (
            "manual",
            f"查库时出错（{describe(exc)}），没能核实",
            "请人工核对这条文献",
        )


# ---------------------------------------------------------------- 串起来


def examine(num: int, raw: str, this_year: int, offline: bool, timeout: float) -> Reference:
    """查一条文献：格式检查 → 定状态；没有阻断问题且在线时再查库。"""
    try:
        fmt = check_format(num, raw, this_year)
    except Exception as exc:
        evidence = f"检查著录时出错（{describe(exc)}），没能核实"
        return Reference(num, raw, None, "manual", evidence, "请人工核对这条文献")
    if fmt.blocked:
        return Reference(num, raw, fmt, "format_error", fmt.issues[0][1], "")
    if offline:
        return Reference(num, raw, fmt, "format_ok", "格式没有阻断问题；这次离线运行，没查存在性", "")
    noted = RETRACTED_NOTE_RE.search(raw) is not None
    status, evidence, action = check_existence(fmt, timeout, noted)
    return Reference(num, raw, fmt, status, evidence, action)


def query_all(
    entries: list[tuple[int, str]], this_year: int, timeout: float, max_parallel: int
) -> list[Reference]:
    # 线程池并发查库；单条的异常都在 examine 里接住，这里拿到的永远是一条条结果。
    with ThreadPoolExecutor(max_workers=max_parallel) as pool:
        futures = [
            pool.submit(examine, num, raw, this_year, False, timeout) for num, raw in entries
        ]
        return [future.result() for future in futures]


def check_numbering(md_text: str, quiet: bool) -> tuple[list[int], list[int]]:
    try:
        result = validate_citations.validate(md_text)
        return list(result["missing_refs"]), list(result["uncited_refs"])
    except Exception as exc:
        # 编号检查只供参考，坏了也不该拖垮整次校验。
        if not quiet:
            print(f"引文编号检查没能完成（{describe(exc)}）", file=sys.stderr)
        return [], []


def group(total_name: str, parts: list[tuple[str, int]]) -> str:
    # 合计为 0 只写合计；不为 0 时把分项也写出来。
    total = sum(count for _, count in parts)
    if total == 0:
        return f"{total_name} 0"
    detail = "，".join(f"{name} {count}" for name, count in parts)
    return f"{total_name} {total}（{detail}）"


def summarize(report: dict) -> str:
    counts = Counter(report["counts"])  # 没出现过的状态按 0 计
    parts = [f"共 {report['total']} 条"]
    if report["offline"]:
        parts += [f"格式错误 {counts['format_error']}", f"格式通过 {counts['format_ok']}"]
    else:
        fabricated = [("DOI 不存在", counts["suspect"]), ("DOI 与题名不符", counts["mismatch"])]
        retracted = [("必须处理", counts["retracted"]), ("著录已注明", counts["retracted_noted"])]
        pending = [("需人工核实", counts["manual"]), ("接口不可用", counts["offline"])]
        parts += [
            f"可核实 {report['total'] - counts['skip']} 条",
            f"已核实 {counts['verified']}",
            group("已撤稿", retracted),
            group("疑似编造", fabricated),
            group("需人工处理", pending),
            f"跳过 {counts['skip']}",
            f"格式错误 {counts['format_error']}",
        ]
    return "汇总：" + "，".join(parts) + "。"


def conclude(report: dict) -> str:
    counts = report["counts"]
    if not report["hard_fail"]:
        unfixed = counts.get("offline", 0)
        if unfixed:
            return f"结论：没有必须处理的问题；有 {unfixed} 条因接口不可用没能核实，不能算通过。"
        return "结论：没有必须处理的问题。"
    bits = [
        f"{STATUS_LABELS[status]} {counts[status]}"
        for status in MUST_FIX
        if counts.get(status)
    ]
    numbers = " ".join(
        f"[{ref['num']}]" for ref in report["references"] if ref["status"] in MUST_FIX
    )
    return f"结论：有 {report['hard_fail']} 条必须处理（{'，'.join(bits)}）：{numbers}。"


def render_text(report: dict, missing: list[int], uncited: list[int]) -> str:
    mode = "仅格式检查（离线）" if report["offline"] else "格式检查 + 存在性检查（联网）"
    lines = [f"文件：{report['input']}", f"模式：{mode}"]
    if report["numbering_issues"]:
        lines.append(
            f"引文编号提示：正文引了但文献表里没有 {len(missing)} 条，文献表里有但正文没引 "
            f"{len(uncited)} 条；只供参考，不影响结论。"
        )
    lines.append("-" * 72)
    for ref in report["references"]:
        flag = "!! " if ref["status"] in MUST_FIX else "   "
        lines.append(f"{flag}[{ref['num']}] {clip(ref['raw'], 100)}")
        lines.append(f"    {STATUS_LABELS[ref['status']]}：{ref['evidence']}")
        if ref["action"]:
            lines.append(f"        下一步：{ref['action']}")
        highs = [text for tier, text in ref["format_issues"] if tier == HIGH]
        for text in highs[1:]:
            lines.append(f"        另有：{text}")
        for tier, text in ref["format_issues"]:
            if tier == MEDIUM:
                lines.append(f"        提醒：{text}")
    lines.append("-" * 72)
    lines.append(summarize(report))
    offline_numbers = [
        f"[{ref['num']}]" for ref in report["references"] if ref["status"] == "offline"
    ]
    if offline_numbers:
        lines.append(
            f"注意：{' '.join(offline_numbers)} 共 {len(offline_numbers)} 条因接口不可用没能核实，"
            "不能算通过；请稍后重新运行，或先人工核对。"
            "OpenAlex 的匿名额度每天有限，用完时会一直这样：等额度重置，或设置 "
            "OPENALEX_API_KEY 后再跑。"
        )
    lines.append(conclude(report))
    return "\n".join(lines)


def run(argv: list[str] | None = None) -> int:
    relax_streams()
    args = parse_args(argv)
    md_text = read_paper(args.input)
    section = find_section_lines(md_text)
    if section is None:
        raise Bail(1, f"没找到标题文字为“参考文献”的 Markdown 标题：{args.input}")
    entries = parse_entries(section)
    if not entries:
        raise Bail(1, f"“参考文献”一节里没有形如“[1] 正文”的条目：{args.input}")

    missing, uncited = check_numbering(md_text, quiet=args.json)
    this_year = date.today().year
    if args.offline:
        refs = [examine(num, raw, this_year, True, args.timeout) for num, raw in entries]
    else:
        refs = query_all(entries, this_year, args.timeout, args.max_parallel)

    counts = Counter(ref.status for ref in refs)
    report = {
        "input": args.input,
        "offline": args.offline,
        "numbering_issues": len(missing) + len(uncited),
        "total": len(refs),
        "counts": {status: counts[status] for status in STATUS_LABELS if counts.get(status)},
        "hard_fail": sum(counts[status] for status in MUST_FIX),
        "references": [ref.to_dict() for ref in refs],
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_text(report, missing, uncited))
    if report["hard_fail"]:
        return 1
    # 没有必须处理的问题，但有条目因接口不可用没能核实：不能算通过。
    return 3 if counts["offline"] else 0


def main(argv: list[str] | None = None) -> int:
    try:
        return run(argv)
    except Bail as exc:
        print(exc.message, file=sys.stderr)
        return exc.code
    except SystemExit:
        raise  # 只有 argparse 的 --help（0）和参数错误（2）会走到这里
    except KeyboardInterrupt:
        print("校验被中断，没有完成", file=sys.stderr)
        return 2
    except BaseException as exc:  # 任何路径都以退出码收尾（0、1、2、3），不把异常抛给作者
        print(f"校验没能完成（{describe(exc)}）", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
