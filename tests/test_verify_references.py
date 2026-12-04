"""verify_references.py 的测试：假的 _academic_db（查询函数按剧本返回）+ 真的 validate_citations。

运行（在仓库根目录，全程不联网）：
  uv run python tests/test_verify_references.py
"""

import ast
import contextlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / ".claude" / "skills" / "paper-workflow" / "scripts"
SCRIPT = SCRIPTS / "verify_references.py"
sys.path.insert(0, str(SCRIPTS))

import _academic_db as real_db  # noqa: E402
import validate_citations  # noqa: E402
import verify_references as vr  # noqa: E402


# ---------------------------------------------------------------- 假的 _academic_db

CR_MISS = {"resolved": False, "title_match": False, "db_title": None}
OA_MISS = {"hit": False, "db_title": None, "db_year": None}
OA_DOI_MISS = {
    "resolved": False,
    "title_match": False,
    "db_title": None,
    "retracted": False,
    "pulled": False,
}
# 剧本里的这个值在返回前换成查询传入的年份：命中而没写年份，就是“年份与著录一致”。
ANY_YEAR = object()


def cr_hit(title):
    return {"resolved": True, "title_match": True, "db_title": title}


def cr_mismatch(title=None):
    return {"resolved": True, "title_match": False, "db_title": title}


def oa_hit(title, year=ANY_YEAR):
    return {"hit": True, "db_title": title, "db_year": year}


def oa_doi_hit(title, retracted=False, pulled=False):
    return {
        "resolved": True,
        "title_match": True,
        "db_title": title,
        "retracted": retracted,
        "pulled": pulled,
    }


def oa_doi_mismatch(title=None):
    return {"resolved": True, "title_match": False, "db_title": title}


UPD_NONE = {"retracted": False, "notice": None}


def upd_retracted(notice):
    return {"retracted": True, "notice": notice}


class FakeDb:
    """假的 _academic_db：七个名字齐全；查询函数按剧本返回，记下每次调用的参数和并发数。

    剧本是个 dict：键是 DOI（crossref、updates、openalex_doi）或题名（openalex），值是
    返回的 dict 或要抛的异常；键 "*" 是没单独指定的键的默认结果。
    """

    def __init__(self, crossref=None, openalex=None, updates=None, openalex_doi=None, delay=0.0):
        self.crossref = crossref or {}
        self.openalex = openalex or {}
        self.updates = updates or {}
        self.openalex_doi = openalex_doi or {}
        self.delay = delay
        self.lock = threading.Lock()
        self.calls = []  # 每项是 (函数名, 位置参数元组, 关键字参数 dict)
        self.in_flight = 0
        self.max_in_flight = 0
        mod = types.ModuleType("_academic_db")
        mod.ApiUnavailable = type("ApiUnavailable", (Exception,), {})
        mod.extract_doi = real_db.extract_doi
        mod.normalize_reference = real_db.normalize_reference
        mod.query_crossref_doi = self.query_crossref_doi
        mod.query_openalex_title = self.query_openalex_title
        mod.query_openalex_doi = self.query_openalex_doi
        mod.query_crossref_updates = self.query_crossref_updates
        self.module = mod
        self.ApiUnavailable = mod.ApiUnavailable

    def _serve(self, name, plan, default, key, args, kwargs):
        with self.lock:
            self.calls.append((name, args, dict(kwargs)))
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            if self.delay:
                time.sleep(self.delay)
            outcome = plan.get(key, plan.get("*", default))
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome
        finally:
            with self.lock:
                self.in_flight -= 1

    def query_crossref_doi(self, *args, **kwargs):
        return self._serve("crossref", self.crossref, CR_MISS, args[0], args, kwargs)

    def query_openalex_title(self, *args, **kwargs):
        outcome = self._serve("openalex", self.openalex, OA_MISS, args[0], args, kwargs)
        if isinstance(outcome, dict) and outcome.get("db_year") is ANY_YEAR:
            outcome = {**outcome, "db_year": args[1]}
        return outcome

    def query_openalex_doi(self, *args, **kwargs):
        return self._serve("openalex_doi", self.openalex_doi, OA_DOI_MISS, args[0], args, kwargs)

    def query_crossref_updates(self, *args, **kwargs):
        return self._serve("updates", self.updates, UPD_NONE, args[0], args, kwargs)

    def called(self, name):
        return [call for call in self.calls if call[0] == name]

    def keys(self, name):
        return sorted(call[1][0] for call in self.called(name))

    def timeouts(self):
        return {call[2].get("timeout") for call in self.calls}


def run_cli(args, fake=None, out=None, err=None):
    """以 __main__ 跑一遍脚本。返回 (退出码, 标准输出流, 标准错误流)。"""
    saved_argv = sys.argv
    saved_module = sys.modules.get("_academic_db")
    sys.modules.pop("_academic_db", None)
    if fake is not None:
        sys.modules["_academic_db"] = fake.module
    out = out if out is not None else io.StringIO()
    err = err if err is not None else io.StringIO()
    code = None
    sys.argv = [str(SCRIPT)] + [str(arg) for arg in args]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                runpy.run_path(str(SCRIPT), run_name="__main__")
            except SystemExit as exc:
                code = exc.code
    finally:
        sys.argv = saved_argv
        sys.modules.pop("_academic_db", None)
        if saved_module is not None:
            sys.modules["_academic_db"] = saved_module
    if code is None:
        code = 0
    elif not isinstance(code, int):
        code = 1  # SystemExit 带的是消息文本，按惯例算失败
    return code, out, err


# ---------------------------------------------------------------- 样例论文

DOI_2 = "10.1000/abc.123"
DOI_4 = "10.48550/arXiv.2005.14165"
TITLE_1 = "高校教师工作负担研究"
TITLE_5 = "在线期刊论文"

BASE_ENTRIES = [
    "[1] 张三, 李四. 高校教师工作负担研究[J]. 高等教育研究, 2021, 40(3): 45-52.",
    "[2] Wang L, Chen H. Deep learning in education[J]. Nature Education, 2019, 15(2): 112-130. "
    "DOI: 10.1000/abc.123.",
    "[3] 教育部. 2023年统计公报[EB/OL]. (2024-03-01)[2024-05-01]. https://example.org/a.html.",
    "[4] Brown T, et al. Language models are few-shot learners[C]. NeurIPS, 2020. "
    "https://doi.org/10.48550/arXiv.2005.14165.",
    "[5] 褚一. 在线期刊论文[J/OL]. 某期刊, 2019(2): 1-2. https://example.org/b.",
    "[6] 陈二.中文期刊论文[J].教育研究,2020(2):1-10.",
    "[7] 孙七. 一本没有年份的书[M]. 北京: 某出版社.",
    "[8] 一篇没有类型标记的论文, 2020.",
]

CLEAN_ENTRIES = [
    "[1] 张三, 李四. 高校教师工作负担研究[J]. 高等教育研究, 2021, 40(3): 45-52.",
    "[2] Wang L, Chen H. Deep learning in education[J]. Nature Education, 2019, 15(2): 112-130. "
    "DOI: 10.1000/abc.123.",
    "[3] Brown T, et al. Language models are few-shot learners[C]. NeurIPS, 2020. "
    "https://doi.org/10.48550/arXiv.2005.14165.",
    "[4] 褚一. 在线期刊论文[J/OL]. 某期刊, 2019(2): 1-2. https://example.org/b.",
    "[5] Smith J. Deep nets[J]. NeurIPS, 2019.",
]


def paper(entries, body="正文一^[1]。正文二^[2,3]。", heading="## 参考文献", tail=""):
    lines = ["# 标题", "", body, "", heading, ""]
    lines += list(entries) + [""]
    return "\n".join(lines) + tail


# 规格第 7 节的样例表：原始正文、类型标记、年份、作者、题名、DOI、格式问题。
# 格式问题按说明文字的开头对照。
KEYWORDS = {
    "type": "缺类型标记",
    "year": "缺年份",
    "range": "年份越界",
    "pending": "带未核对标记",
    "author": "作者为空",
    "title": "题名为空",
}
SAMPLES = [
    ("张三, 李四. 高校教师工作负担研究[J]. 高等教育研究, 2021, 40(3): 45-52.",
     "J", 2021, "张三, 李四", "高校教师工作负担研究", None, []),
    ("Wang L, Chen H. Deep learning in education[J]. Nature Education, 2019, 15(2): 112-130. "
     "DOI: 10.1000/abc.123.",
     "J", 2019, "WANG L, CHEN H", "Deep learning in education", "10.1000/abc.123", []),
    ("王五. 教育研究方法[M]. 2版. 北京: 教育科学出版社, 2018: 55-60.",
     "M", 2018, "王五", "教育研究方法", None, []),
    ("教育部. 2023年统计公报[EB/OL]. (2024-03-01)[2024-05-01]. https://example.org/a.html.",
     "EB/OL", 2024, "教育部", "2023年统计公报", None, []),
    ("一篇没有类型标记的论文, 2020.",
     None, 2020, "", "", None, ["HIGH:type"]),
    ("孙七. 一本没有年份的书[M]. 北京: 某出版社.",
     "M", None, "孙七", "一本没有年份的书", None, ["HIGH:year"]),
    ("周八. 超前的论文[J]. 某期刊, 2095(1): 1-2.",
     "J", 2095, "周八", "超前的论文", None, ["HIGH:range"]),
    ("吴九. 明年出版的论文[J]. 某期刊, 2027(1): 1-2.",
     "J", 2027, "吴九", "明年出版的论文", None, []),
    ("王一. 标题待定的论文[J]. 某期刊, 2020(2): 3. [待人工核验]",
     "J", 2020, "王一", "标题待定的论文", None, ["HIGH:pending"]),
    ("Brown T, et al. Language models are few-shot learners[C]. NeurIPS, 2020. "
     "https://doi.org/10.48550/arXiv.2005.14165.",
     "C", 2020, "BROWN T, ET AL", "Language models are few-shot learners",
     "10.48550/arXiv.2005.14165", []),
    ("刘一. 知网风格的论文[J]. 中国教育学刊, 2019(5): 10-14. DOI=10.16400/j.cnki.2019.05.002[A].",
     "J", 2019, "刘一", "知网风格的论文", "10.16400/j.cnki.2019.05.002", []),
    ("陈二.中文期刊论文[J].教育研究,2020(2):1-10.",
     "J", 2020, "陈二.中文期刊论文", "", None, ["MEDIUM:title"]),
    ("[J]. 某期刊, 2020(1): 1.",
     "J", 2020, "", "", None, ["MEDIUM:author", "MEDIUM:title"]),
    (".", None, None, "", "", None, ["HIGH:type", "HIGH:year"]),
    ("褚一. 在线期刊论文[J/OL]. 某期刊, 2019(2): 1-2. https://example.org/b.",
     "J/OL", 2019, "褚一", "在线期刊论文", None, []),
    ("Zhang Y. Using BERT [CLS] for classification[J]. ACL, 2020.",
     "CLS", 2020, "ZHANG Y", "Using BERT", None, []),
]


class Base(unittest.TestCase):
    def write(self, text, name="paper.md", encoding="utf-8"):
        workdir = Path(tempfile.mkdtemp(prefix="apw_"))
        self.addCleanup(shutil.rmtree, workdir, ignore_errors=True)
        path = workdir / name
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding=encoding)
        return path

    def run_json(self, args, fake=None):
        """跑 --json，断言标准输出恰好是一个 JSON 对象、标准错误为空。"""
        code, out, err = run_cli(["--json"] + list(args), fake)
        self.assertEqual(err.getvalue(), "")
        self.assertTrue(out.getvalue().strip().startswith("{"), out.getvalue())
        return code, json.loads(out.getvalue())

    def ref(self, report, num):
        return next(item for item in report["references"] if item["num"] == num)


# ---------------------------------------------------------------- 导入与风格


class ImportAndStyleTest(Base):
    def test_import_has_no_side_effects(self):
        fake = FakeDb()
        out, err = io.StringIO(), io.StringIO()
        saved = sys.modules.get("_academic_db")
        sys.modules["_academic_db"] = fake.module
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                namespace = runpy.run_path(str(SCRIPT), run_name="not_main")
        finally:
            sys.modules.pop("_academic_db", None)
            if saved is not None:
                sys.modules["_academic_db"] = saved
        self.assertEqual(fake.calls, [])
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")
        self.assertIn("main", namespace)

    def test_style(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for number, line in enumerate(source.splitlines(), 1):
            self.assertLessEqual(len(line), 100, f"第 {number} 行超过 100 字符")
        tree = ast.parse(source)
        imported = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported[alias.asname or alias.name.split(".")[0]] = node.lineno
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imported[alias.asname or alias.name] = node.lineno
        used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        self.assertEqual([name for name in imported if name not in used], [])
        doc = ast.get_docstring(tree)
        for token in ("--input", "--offline", "--json"):
            self.assertIn(token, doc)

    def test_runs_as_a_real_script(self):
        path = self.write(paper([BASE_ENTRIES[0], BASE_ENTRIES[1]]))
        command = [sys.executable, "-B", str(SCRIPT), "--input", str(path), "--offline", "--json"]
        proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(json.loads(proc.stdout)["total"], 2)
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--help"], capture_output=True, text=True
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--input", proc.stdout)


# ---------------------------------------------------------------- 4.1 找条目


class SectionParsingTest(unittest.TestCase):
    def entries_of(self, text):
        lines = vr.find_section_lines(text)
        return None if lines is None else vr.parse_entries(lines)

    def test_heading_variants(self):
        for heading in ("## 参考文献", "#参考文献", "  # 参考文献  ", "######参考文献", "\t### 参考文献"):
            with self.subTest(heading=heading):
                entries = self.entries_of(f"{heading}\n[1] a. b[J]. 2020.")
                self.assertEqual(entries, [(1, "a. b[J]. 2020.")])

    def test_heading_must_be_exact(self):
        for heading in ("## 参考文献（References）", "## 注释", "## 参考文献 #", "参考文献", "## 参考文献表"):
            with self.subTest(heading=heading):
                self.assertIsNone(vr.find_section_lines(f"{heading}\n[1] a"))

    def test_first_heading_wins_and_next_heading_ends(self):
        text = "\n".join([
            "## 参考文献", "[2] 两条。", "## 附录 A", "[1] 附录里的。", "## 参考文献", "[3] 第二处。",
        ])
        self.assertEqual(self.entries_of(text), [(2, "两条。")])

    def test_only_hash_lines_with_space_end_the_section(self):
        text = "## 参考文献\n[1] 一。\n#tag 不是标题\n#\n---\n[2] 二。\n"
        self.assertEqual(self.entries_of(text), [(1, "一。"), (2, "二。")])

    def test_entries_sorted_and_other_lines_ignored(self):
        text = "\n".join([
            "## 参考文献", "[3] 三。", "[01] 一。", "[4]", "[5]x", "  - [6] 六。", "[a] 不是", "[2] 二。",
        ])
        self.assertEqual(self.entries_of(text), [(1, "一。"), (2, "二。"), (3, "三。")])

    def test_duplicate_numbers_kept_in_file_order(self):
        text = "## 参考文献\n[1] 甲。\n[1] 乙。\n"
        self.assertEqual(self.entries_of(text), [(1, "甲。"), (1, "乙。")])

    def test_crlf_and_section_to_end_of_file(self):
        text = "# 标题\r\n\r\n## 参考文献\r\n[1] 甲。\r\n"
        self.assertEqual(self.entries_of(text), [(1, "甲。")])


# ---------------------------------------------------------------- 4.2 格式检查


class FormatCheckTest(unittest.TestCase):
    def check(self, raw, num=1, this_year=2026):
        return vr.check_format(num, raw, this_year)

    def test_spec_sample_table(self):
        self.assertEqual(len(SAMPLES), 16)
        for raw, type_mark, year, author, title, doi, expected in SAMPLES:
            with self.subTest(raw=raw):
                fmt = self.check(raw, num=len(raw))
                self.assertEqual(fmt.type_mark, type_mark)
                self.assertEqual(fmt.year, year)
                self.assertEqual(fmt.author, author)
                self.assertEqual(fmt.title, title)
                self.assertEqual(fmt.doi, doi)
                got = [
                    f"{tier}:{keyword}"
                    for tier, text in fmt.issues
                    for keyword, word in KEYWORDS.items()
                    if text.startswith(word)
                ]
                self.assertEqual(got, expected, fmt.issues)
                self.assertEqual(fmt.blocked, any(item.startswith("HIGH") for item in expected))
                if "HIGH:pending" in expected:
                    self.assertIn("[待人工核验]", fmt.issues[0][1])

    def test_year_boundaries(self):
        self.assertEqual(self.check("甲. 乙[J]. 2027(1).").issues, [])
        fmt = self.check("甲. 乙[J]. 2028(1).")
        self.assertEqual([tier for tier, _ in fmt.issues], ["HIGH"])
        self.assertIn("越界", fmt.issues[0][1])
        for body in ("2100", "1899", "2020年", "abc2020", "2020_x", "12020", "20200", "（2020）"):
            with self.subTest(body=body):
                fmt = self.check(f"甲. 乙[J]. {body}.")
                self.assertEqual(fmt.year, 2020 if body == "（2020）" else None, body)

    def test_pending_markers(self):
        for marker in ("[待补充]", "[待确认：作者]", "[待完善题名]", "[待人工核验 xyz]"):
            with self.subTest(marker=marker):
                fmt = self.check(f"甲. 乙[J]. 2020. {marker}")
                self.assertIn(marker, fmt.issues[0][1])
                self.assertEqual(fmt.issues[0][0], "HIGH")
        fmt = self.check("甲. 乙[J]. 2020. [已核对]")
        self.assertEqual(fmt.issues, [])

    def test_multiple_issues_keep_order(self):
        fmt = self.check("[J]. 2020. [待补充]")
        self.assertEqual([tier for tier, _ in fmt.issues], ["HIGH", "MEDIUM", "MEDIUM"])
        self.assertIn("[待补充]", fmt.issues[0][1])


# ---------------------------------------------------------------- 输入文件与参数


class InputAndArgsTest(Base):
    def test_missing_file(self):
        for extra in ([], ["--json"], ["--offline"]):
            with self.subTest(extra=extra):
                fake = FakeDb()
                code, out, err = run_cli(["--input", str(Path(tempfile.gettempdir()) / "nope.md")] + extra, fake)
                self.assertEqual(code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("不存在", err.getvalue())
                self.assertEqual(fake.calls, [])

    def test_input_is_a_directory(self):
        code, out, err = run_cli(["--input", str(tempfile.gettempdir())], FakeDb())
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("目录", err.getvalue())

    def test_input_not_utf8(self):
        path = self.write(b"# \xff\xfe\x00\r\n## \xb2\xce\xbf\xbc\r\n[1] x\r\n")
        code, out, err = run_cli(["--input", str(path), "--json"], FakeDb())
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("UTF-8", err.getvalue())

    def test_utf8_bom_is_tolerated(self):
        path = self.write("\ufeff# 参考文献\n[1] 甲. 乙[J]. 2020.\n")
        code, report = self.run_json(["--input", str(path), "--offline"])
        self.assertEqual(code, 0)
        self.assertEqual(report["total"], 1)

    def test_no_reference_section(self):
        path = self.write("# 标题\n\n正文。\n")
        for extra in ([], ["--json"]):
            with self.subTest(extra=extra):
                fake = FakeDb()
                code, out, err = run_cli(["--input", str(path)] + extra, fake)
                self.assertEqual(code, 1)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("参考文献", err.getvalue())
                self.assertEqual(fake.calls, [])

    def test_section_without_entries(self):
        texts = [
            "## 参考文献\n\n没有条目。\n[1]没有空格\n[] 空编号\n",
            "## 参考文献\n",
            "## 参考文献\n### 下一节\n[1] x\n",
        ]
        for text in texts:
            with self.subTest(text=text):
                path = self.write(text)
                fake = FakeDb()
                code, out, err = run_cli(["--input", str(path)], fake)
                self.assertEqual(code, 1)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("条目", err.getvalue())
                self.assertEqual(fake.calls, [])

    def test_bad_numeric_args_exit_2_without_requests(self):
        path = self.write(paper(CLEAN_ENTRIES))
        bad = [
            ["--timeout", "0"], ["--timeout", "-1"], ["--timeout", "abc"], ["--timeout", "nan"],
            ["--timeout", "inf"], ["--timeout"], ["--max-parallel", "0"], ["--max-parallel", "-1"],
            ["--max-parallel", "2.5"], ["--max-parallel", "abc"], ["--max-parallel"],
        ]
        for extra in bad:
            with self.subTest(extra=extra):
                fake = FakeDb()
                code, out, err = run_cli(["--input", str(path), "--json"] + extra, fake)
                self.assertEqual(code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("参数不合法", err.getvalue())
                self.assertEqual(len(err.getvalue().strip().splitlines()), 1, err.getvalue())
                self.assertEqual(fake.calls, [])

    def test_missing_or_unknown_option_exit_2(self):
        for args in (["--offline"], [], ["--input", "x", "--bogus"]):
            with self.subTest(args=args):
                code, out, err = run_cli(args, FakeDb())
                self.assertEqual(code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("参数不合法", err.getvalue())

    def test_help_exits_0(self):
        code, out, err = run_cli(["--help"], FakeDb())
        self.assertEqual(code, 0)
        self.assertIn("--input", out.getvalue())
        self.assertIn("--offline", out.getvalue())

    def test_input_echoed_verbatim(self):
        path = self.write(paper([BASE_ENTRIES[0]]))
        old_cwd = os.getcwd()
        os.chdir(path.parent)
        self.addCleanup(os.chdir, old_cwd)
        code, report = self.run_json(["--input", "paper.md", "--offline"])
        self.assertEqual(code, 0)
        self.assertEqual(report["input"], "paper.md")
        code, report = self.run_json(["--input=./paper.md", "--offline"])
        self.assertEqual(report["input"], "./paper.md")


# ---------------------------------------------------------------- 离线


class OfflineTest(Base):
    def test_offline_makes_no_requests_and_reports_json(self):
        path = self.write(paper(BASE_ENTRIES))
        fake = FakeDb()
        code, report = self.run_json(["--input", str(path), "--offline"], fake)
        self.assertEqual(fake.calls, [])
        self.assertEqual(code, 1)
        self.assertEqual(
            report,
            {
                "input": str(path),
                "offline": True,
                "numbering_issues": 5,
                "total": 8,
                "counts": {"format_error": 2, "format_ok": 6},
                "hard_fail": 2,
                "references": report["references"],
            },
        )
        self.assertEqual([item["num"] for item in report["references"]], list(range(1, 9)))
        self.assertEqual(
            [item["status"] for item in report["references"]],
            ["format_ok"] * 6 + ["format_error", "format_error"],
        )
        first = report["references"][0]
        self.assertEqual(
            list(first),
            ["num", "raw", "type", "year", "doi", "format_issues", "status", "evidence", "action"],
        )
        self.assertIsNone(first["doi"])
        self.assertEqual(first["format_issues"], [])
        bad = self.ref(report, 7)
        self.assertEqual(bad["evidence"], "缺年份，著录里找不到 1900 到 2099 之间的年份，请补上出版年份")
        self.assertEqual(bad["action"], "")
        self.assertEqual(bad["format_issues"], [["HIGH", bad["evidence"]]])
        medium = self.ref(report, 6)
        self.assertEqual(medium["status"], "format_ok")
        self.assertEqual([tier for tier, _ in medium["format_issues"]], ["MEDIUM"])
        self.assertIn("离线", first["evidence"])
        self.assertEqual(first["action"], "")

    def test_offline_text_report(self):
        path = self.write(paper(BASE_ENTRIES))
        code, out, err = run_cli(["--input", str(path), "--offline"], FakeDb())
        text = out.getvalue()
        self.assertEqual(code, 1)
        self.assertEqual(err.getvalue(), "")
        self.assertIn("没有 0 条", text)
        self.assertIn("没引 5 条", text)
        self.assertIn("不影响结论", text)
        self.assertIn("共 8 条", text)
        self.assertIn("格式错误 2", text)
        self.assertIn("格式通过 6", text)
        self.assertIn("结论：有 2 条必须处理（格式错误 2）：[7] [8]", text)
        self.assertNotIn("接口不可用", text)
        self.assertIn("格式错误：缺年份", text)
        self.assertIn("提醒：题名为空", text)
        lines = text.splitlines()
        self.assertEqual(lines[-1].startswith("结论："), True)
        self.assertEqual(lines[0], f"文件：{path}")

    def test_offline_clean_paper_exits_0(self):
        path = self.write(paper(CLEAN_ENTRIES))
        code, report = self.run_json(["--input", str(path), "--offline"])
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"], {"format_ok": 5})
        self.assertEqual(report["hard_fail"], 0)
        code, out, _ = run_cli(["--input", str(path), "--offline"])
        self.assertEqual(code, 0)
        self.assertIn("结论：没有必须处理的问题。", out.getvalue())

    def test_spec_table_through_the_cli(self):
        entries = [f"[{i}] {raw}" for i, (raw, *_rest) in enumerate(SAMPLES, 1)]
        path = self.write(paper(entries))
        code, report = self.run_json(["--input", str(path), "--offline"])
        self.assertEqual(code, 1)
        self.assertEqual(report["total"], 16)
        self.assertEqual(report["counts"], {"format_error": 5, "format_ok": 11})
        self.assertEqual(report["hard_fail"], 5)
        self.assertEqual(
            [item["num"] for item in report["references"] if item["status"] == "format_error"],
            [5, 6, 7, 9, 14],
        )


# ---------------------------------------------------------------- 在线：查询怎么发


class QueryDispatchTest(Base):
    def test_timeout_reaches_both_queries(self):
        path = self.write(paper(CLEAN_ENTRIES))
        for value, expected in (("5", 5.0), ("2.5", 2.5), ("1e1", 10.0), (None, 8.0)):
            with self.subTest(value=value):
                fake = FakeDb(crossref={"*": cr_hit("t")}, openalex={"*": oa_hit("t")})
                extra = [] if value is None else ["--timeout", value]
                code, report = self.run_json(["--input", str(path)] + extra, fake)
                self.assertEqual(code, 0)
                self.assertEqual(report["counts"], {"verified": 5})
                self.assertEqual(fake.timeouts(), {expected})
                self.assertEqual(fake.keys("crossref"), sorted([DOI_2, DOI_4]))
                self.assertEqual(fake.keys("openalex"), sorted([TITLE_1, TITLE_5, "Deep nets"]))
                self.assertEqual(
                    sorted(call[1] for call in fake.called("crossref")),
                    sorted([(DOI_2, "Deep learning in education"),
                            (DOI_4, "Language models are few-shot learners")]),
                )
                self.assertEqual(
                    sorted(call[1] for call in fake.called("openalex")),
                    sorted([(TITLE_1, 2021), (TITLE_5, 2019), ("Deep nets", 2019)]),
                )
                for _name, _args, kwargs in fake.calls:
                    self.assertEqual(list(kwargs), ["timeout"])

    def test_max_parallel_caps_concurrency(self):
        entries = [
            f"[{i}] Author A. Title {i}[J]. Journal, 2020. DOI: 10.1000/t{i}." for i in range(1, 7)
        ]
        path = self.write(paper(entries))
        for value, expected in (("1", 1), ("2", 2), (None, 3), ("8", 6)):
            with self.subTest(value=value):
                fake = FakeDb(crossref={"*": CR_MISS}, delay=0.2)
                extra = [] if value is None else ["--max-parallel", value]
                code, _report = self.run_json(["--input", str(path)] + extra, fake)
                self.assertEqual(code, 1)
                # Crossref 未注册的条目再到 OpenAlex 按 DOI 取一次，每个库各 6 次调用。
                self.assertEqual(len(fake.called("crossref")), 6)
                self.assertEqual(len(fake.called("openalex_doi")), 6)
                self.assertEqual(fake.max_in_flight, expected)

    def test_blocked_and_offline_entries_are_not_queried(self):
        path = self.write(paper(BASE_ENTRIES))
        fake = FakeDb(crossref={"*": cr_hit("t")}, openalex={"*": oa_hit("t")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        self.assertEqual(fake.keys("crossref"), sorted([DOI_2, DOI_4]))
        self.assertEqual(fake.keys("openalex"), sorted([TITLE_1, TITLE_5]))
        statuses = {item["num"]: item["status"] for item in report["references"]}
        self.assertEqual(
            statuses,
            {1: "verified", 2: "verified", 3: "skip", 4: "verified", 5: "verified",
             6: "manual", 7: "format_error", 8: "format_error"},
        )
        self.assertEqual(
            report["counts"], {"verified": 4, "skip": 1, "manual": 1, "format_error": 2}
        )
        self.assertEqual(report["hard_fail"], 2)

    def test_skip_types(self):
        skip_types = ["S", "Z", "R", "P", "A", "EB", "DB", "CP", "EB/OL", "DB/OL", "CP/OL"]
        entries = [
            f"[{i}] 单位. 文件{i}[{mark}]. 2020. DOI: 10.1000/s{i}."
            for i, mark in enumerate(skip_types, 1)
        ]
        entries.append("[12] 褚一. 在线期刊论文[J/OL]. 某期刊, 2019(2): 1-2.")
        path = self.write(paper(entries))
        fake = FakeDb(openalex={TITLE_5: oa_hit(TITLE_5)})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(fake.keys("crossref"), [])
        self.assertEqual(fake.keys("openalex"), [TITLE_5])
        self.assertEqual(report["counts"], {"skip": 11, "verified": 1})
        skip = report["references"][0]
        self.assertEqual(skip["type"], "S")
        self.assertIn("[S]", skip["evidence"])
        self.assertIn("原始发布渠道", skip["action"])
        self.assertEqual(self.ref(report, 12)["type"], "J/OL")

    def test_non_skip_types_are_queried(self):
        entries = [f"[{i}] 甲. 乙{i}[{mark}]. 2020." for i, mark in enumerate("JCDGNM", 1)]
        path = self.write(paper(entries))
        fake = FakeDb(openalex={"*": oa_hit("t")})
        _code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(len(fake.calls), 6)
        self.assertEqual(report["counts"], {"verified": 6})


# ---------------------------------------------------------------- 在线：判定


class DecisionTest(Base):
    def one(self, entry, **plans):
        path = self.write(paper([entry]))
        fake = FakeDb(**plans)
        code, report = self.run_json(["--input", str(path)], fake)
        return code, report["references"][0], fake

    def test_doi_branch(self):
        entry = BASE_ENTRIES[1]
        code, ref, fake = self.one(entry, crossref={DOI_2: CR_MISS})
        self.assertEqual((code, ref["status"]), (1, "suspect"))
        self.assertIn("疑似编造", ref["evidence"])
        self.assertIn("核对", ref["action"])
        self.assertEqual(fake.keys("openalex"), [])
        # Crossref 查不到时按 DOI 到 OpenAlex 再取一次；不按题名搜。
        self.assertEqual(fake.keys("openalex_doi"), [DOI_2])

        code, ref, _ = self.one(entry, crossref={DOI_2: cr_hit("Deep learning in education")})
        self.assertEqual((code, ref["status"]), (0, "verified"))
        self.assertIn("DOI", ref["evidence"])
        self.assertEqual(ref["action"], "")

        long_title = "A Very Long Title That Goes On" * 3  # 90 个字符
        code, ref, _ = self.one(entry, crossref={DOI_2: cr_mismatch(long_title)})
        self.assertEqual((code, ref["status"]), (1, "mismatch"))
        self.assertIn("张冠李戴", ref["evidence"])
        self.assertIn(long_title[:39] + "…", ref["evidence"])
        self.assertNotIn(long_title[:41], ref["evidence"])
        self.assertIn("核对", ref["action"])

        _code, ref, _ = self.one(entry, crossref={DOI_2: cr_mismatch(None)})
        self.assertEqual(ref["status"], "mismatch")
        self.assertIn("库里没有登记题名", ref["evidence"])

    def test_doi_resolved_but_title_empty_is_manual(self):
        entry = "[1] Some Title[J]. Journal, 2020. DOI: 10.1000/ok.1."
        code, ref, fake = self.one(entry, crossref={"10.1000/ok.1": cr_mismatch("Some Title")})
        self.assertEqual(fake.called("crossref")[0][1], ("10.1000/ok.1", ""))
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("没切出题名、没法比对（库中题名《Some Title》）", ref["evidence"])
        self.assertNotIn("张冠李戴", ref["evidence"])
        self.assertIn("题名为空", ref["format_issues"][0][1])

    def test_doi_missing_from_crossref_is_fetched_from_openalex(self):
        entry = BASE_ENTRIES[3]  # arXiv 预印本：DOI 登记在 DataCite，Crossref 里没有
        title = "Language models are few-shot learners"
        plans = {"crossref": {DOI_4: CR_MISS}, "openalex_doi": {DOI_4: oa_doi_hit(title)}}
        code, ref, fake = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "verified"))
        self.assertEqual(
            ref["evidence"],
            f"DOI {DOI_4} 在 Crossref 未注册，在 OpenAlex 有记录，库中题名与著录题名一致",
        )
        self.assertEqual(ref["action"], "")
        # 先问 Crossref、再按 DOI 问 OpenAlex，到此为止：不按题名搜，也不查 Crossref 的更新记录。
        self.assertEqual([call[0] for call in fake.calls], ["crossref", "openalex_doi"])
        self.assertEqual(fake.called("openalex_doi")[0][1:], ((DOI_4, title), {"timeout": 8.0}))

        plans["openalex_doi"] = {DOI_4: oa_doi_mismatch("Other Title")}
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (1, "mismatch"))
        self.assertIn(f"DOI {DOI_4} 在 Crossref 未注册，在 OpenAlex 有记录", ref["evidence"])
        self.assertIn("《Other Title》", ref["evidence"])
        self.assertIn("张冠李戴", ref["evidence"])

        # 著录里没切出题名：没法比对，不算编造证据。
        entry = "[1] Some Title[J]. Journal, 2020. DOI: 10.1000/ok.1."
        plans = {"crossref": {"*": CR_MISS}, "openalex_doi": {"*": oa_doi_mismatch("Some Title")}}
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("没切出题名、没法比对（库中题名《Some Title》）", ref["evidence"])

        # 两个库里都没有，才当作编造证据。
        plans["openalex_doi"] = {"*": OA_DOI_MISS}
        code, ref, fake = self.one(BASE_ENTRIES[3], **plans)
        self.assertEqual((code, ref["status"]), (1, "suspect"))
        self.assertIn(f"DOI {DOI_4} 在 Crossref 与 OpenAlex 都查不到，高度疑似编造", ref["evidence"])
        self.assertEqual(fake.keys("openalex_doi"), [DOI_4])

    def test_openalex_retraction_flag_is_checked_without_another_request(self):
        # 这条路径查不了 Crossref 的更新记录：撤稿看 OpenAlex 记录自带的标记，取记录时一并带回。
        entry = BASE_ENTRIES[3]
        title = "Language models are few-shot learners"
        plans = {"crossref": {DOI_4: CR_MISS}}
        plans["openalex_doi"] = {DOI_4: oa_doi_hit(title, retracted=True)}
        code, ref, fake = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (1, "retracted"))
        self.assertEqual(
            ref["evidence"],
            f"DOI {DOI_4} 在 Crossref 未注册，在 OpenAlex 有记录，库中题名与著录题名一致，"
            "但记录被 OpenAlex 标成了已撤稿",
        )
        self.assertIn("在题名后面加注“（已撤稿）”", ref["action"])
        self.assertEqual([call[0] for call in fake.calls], ["crossref", "openalex_doi"])

        # 著录里已写明：只在报告里提示，不计入必须处理。
        entry = BASE_ENTRIES[3].replace(title, f"{title}（已撤稿）")
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "retracted_noted"))
        self.assertEqual(
            ref["evidence"],
            f"DOI {DOI_4} 在 Crossref 未注册，在 OpenAlex 有记录，库中题名与著录题名一致；"
            "这篇文献已撤稿（记录被 OpenAlex 标成了已撤稿），著录里已注明",
        )
        self.assertEqual(ref["action"], "")

    def test_openalex_pulled_flag_is_manual_and_retraction_takes_precedence(self):
        entry = BASE_ENTRIES[3]
        title = "Language models are few-shot learners"
        plans = {"crossref": {DOI_4: CR_MISS}}
        plans["openalex_doi"] = {DOI_4: oa_doi_hit(title, pulled=True)}
        code, ref, fake = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertEqual(
            ref["evidence"],
            f"DOI {DOI_4} 在 Crossref 未注册，在 OpenAlex 有记录，库中题名与著录题名一致，"
            "但 OpenAlex 记录显示该作品已下架（is_pulled）；这不等同于已撤稿",
        )
        self.assertEqual(
            ref["action"],
            "请到原始发布页面确认是作者撤回，还是出版者、托管方下架，并核对是否应改引其他版本",
        )
        self.assertEqual([call[0] for call in fake.calls], ["crossref", "openalex_doi"])

        # 两个标记同时为 True 时仍按已撤稿处理，不能降成人工核实。
        plans["openalex_doi"] = {DOI_4: oa_doi_hit(title, retracted=True, pulled=True)}
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (1, "retracted"))

    def test_openalex_doi_failure_is_not_evidence(self):
        entry = BASE_ENTRIES[3]
        # 接口不可用：这条没核实完，归“接口不可用”，退出码 3。
        fake = FakeDb(crossref={DOI_4: CR_MISS})
        fake.openalex_doi[DOI_4] = fake.ApiUnavailable("api.openalex.org 返回 HTTP 429")
        path = self.write(paper([entry]))
        code, report = self.run_json(["--input", str(path), "--timeout", "2.5"], fake)
        self.assertEqual((code, report["counts"], report["hard_fail"]), (3, {"offline": 1}, 0))
        self.assertIn("api.openalex.org 返回 HTTP 429", report["references"][0]["evidence"])
        self.assertEqual(fake.called("openalex_doi")[0][2], {"timeout": 2.5})

        # 返回值畸形或抛出别的异常：按“没能核实”处理，同样不当编造证据。
        plans = {"crossref": {DOI_4: CR_MISS}}
        for outcome in (None, {}, [1], {"resolved": "maybe"}, RuntimeError("boom")):
            with self.subTest(outcome=outcome):
                code, ref, _ = self.one(entry, openalex_doi={DOI_4: outcome}, **plans)
                self.assertEqual((code, ref["status"]), (0, "manual"))
                self.assertIn("Error", ref["evidence"])

    def test_title_branch(self):
        entry = BASE_ENTRIES[0]
        code, ref, fake = self.one(entry, openalex={TITLE_1: oa_hit(TITLE_1)})
        self.assertEqual((code, ref["status"]), (0, "verified"))
        self.assertIn("题名", ref["evidence"])
        self.assertEqual(fake.keys("crossref"), [])

        code, ref, _ = self.one(entry, openalex={"*": OA_MISS})
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("不等于不存在", ref["evidence"])
        self.assertIn("中文", ref["action"])
        self.assertIn(TITLE_1, ref["action"])

        code, ref, _ = self.one(
            "[1] Smith J. Deep nets[J]. NeurIPS, 2019.", openalex={"*": OA_MISS}
        )
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("学术搜索引擎", ref["action"])
        self.assertIn("Deep nets", ref["action"])
        self.assertNotIn("知网", ref["action"])

        long_title = "一个非常非常长的中文题名" * 5  # 60 个字符
        code, ref, _ = self.one(f"[1] 甲. {long_title}[J]. 2020.", openalex={"*": OA_MISS})
        self.assertEqual(ref["status"], "manual")
        self.assertIn(long_title[:30], ref["action"])
        self.assertNotIn(long_title[:31], ref["action"])

        code, ref, _ = self.one("[1] 甲. 5G 时代的课堂[J]. 2020.", openalex={"*": OA_MISS})
        self.assertIn("中文期刊数据库", ref["action"])

    def test_title_hit_needs_the_same_year(self):
        entry = BASE_ENTRIES[0]  # 著录年份 2021
        plans = {"openalex": {TITLE_1: oa_hit(TITLE_1)}}
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "verified"))
        self.assertIn(f"按题名在 OpenAlex 搜到《{TITLE_1}》，发表年份与著录一致", ref["evidence"])
        self.assertEqual(ref["action"], "")

        # 题名一字不差、年份不同：多半是同名的另一篇。不算已核实，但也不是编造证据。
        plans["openalex"][TITLE_1] = oa_hit(TITLE_1, 2025)
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("2025", ref["evidence"])
        self.assertIn("2021", ref["evidence"])
        self.assertIn("另一篇", ref["evidence"])
        self.assertNotIn("不等于不存在", ref["evidence"])
        self.assertIn("核对", ref["action"])

        plans["openalex"][TITLE_1] = oa_hit(TITLE_1, None)
        code, ref, _ = self.one(entry, **plans)
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("没登记发表年份", ref["evidence"])
        self.assertIn("核对", ref["action"])

    def test_no_doi_and_no_title_is_manual_without_query(self):
        entry = BASE_ENTRIES[5]
        code, ref, fake = self.one(entry, openalex={"*": oa_hit("t")})
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertEqual(fake.calls, [])
        self.assertIn("题名", ref["evidence"])
        self.assertEqual(ref["type"], "J")
        self.assertEqual(ref["year"], 2020)
        self.assertEqual(ref["doi"], None)

    def test_api_unavailable_is_offline(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb()
        fake.crossref = {"*": fake.ApiUnavailable("api.crossref.org 返回 HTTP 404")}
        fake.openalex = {"*": fake.ApiUnavailable("api.openalex.org 请求失败（TimeoutError）")}
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 3)
        self.assertEqual(report["counts"], {"offline": 5})
        self.assertEqual(report["hard_fail"], 0)
        self.assertIn("api.crossref.org 返回 HTTP 404", self.ref(report, 2)["evidence"])
        self.assertIn("TimeoutError", self.ref(report, 1)["evidence"])
        self.assertIn("稍后", self.ref(report, 1)["action"])

    def test_other_exception_is_manual_with_type_and_message(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb(crossref={"*": RuntimeError("boom")}, openalex={"*": ValueError("bad json")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"], {"manual": 5})
        evidence = self.ref(report, 2)["evidence"]
        self.assertIn("RuntimeError", evidence)
        self.assertIn("boom", evidence)
        self.assertIn("ValueError", self.ref(report, 1)["evidence"])
        self.assertIn("bad json", self.ref(report, 1)["evidence"])
        self.assertIn("人工核对", self.ref(report, 2)["action"])

    def test_malformed_query_result_is_manual_not_suspect(self):
        entry = BASE_ENTRIES[1]
        for outcome in (None, {}, {"resolved": "maybe"}, [1, 2]):
            with self.subTest(outcome=outcome):
                _code, ref, _ = self.one(entry, crossref={DOI_2: outcome})
                self.assertEqual(ref["status"], "manual")
                self.assertIn("Error", ref["evidence"])

    def test_urls_never_reach_the_report(self):
        entry = BASE_ENTRIES[1]
        url = "https://api.crossref.org/works/10.1000/abc.123?mailto=a@b.c"
        for mode in ([], ["--json"]):
            with self.subTest(mode=mode):
                path = self.write(paper([entry]))
                fake = FakeDb(crossref={DOI_2: RuntimeError(f"failed: {url} (timeout)")})
                code, out, err = run_cli(["--input", str(path)] + mode, fake)
                self.assertEqual(code, 0)
                self.assertNotIn("http", out.getvalue())
                self.assertIn("RuntimeError", out.getvalue())
                self.assertEqual(err.getvalue(), "")

    def test_exception_in_one_entry_does_not_abort_others(self):
        path = self.write(paper([BASE_ENTRIES[0], BASE_ENTRIES[1], BASE_ENTRIES[4]]))
        fake = FakeDb(
            openalex={TITLE_1: oa_hit(TITLE_1), TITLE_5: RuntimeError("boom")},
            crossref={DOI_2: cr_hit("Deep learning in education")},
        )
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"], {"verified": 2, "manual": 1})
        # 带 DOI 且题名一致的那条多查一次撤稿记录，所以共 4 次调用。
        self.assertEqual(len(fake.calls), 4)


# ---------------------------------------------------------------- 在线：撤稿检查

DOI_GONE = "10.1000/gone.1"
GONE_TITLE = "A retracted paper"
NOTICE = "Retraction—A retracted paper"


class RetractionTest(Base):
    def one(self, entry, **plans):
        path = self.write(paper([entry]))
        fake = FakeDb(**plans)
        code, report = self.run_json(["--input", str(path)], fake)
        return code, report["references"][0], fake

    def test_retracted_is_must_fix(self):
        entry = f"[1] Author A. {GONE_TITLE}[J]. Journal, 1998. DOI: {DOI_GONE}."
        path = self.write(paper([entry], body="正文^[1]。"))
        fake = FakeDb(crossref={"*": cr_hit(GONE_TITLE)}, updates={"*": upd_retracted(NOTICE)})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        self.assertEqual(report["counts"], {"retracted": 1})
        self.assertEqual(report["hard_fail"], 1)
        ref = report["references"][0]
        self.assertIn(DOI_GONE, ref["evidence"])
        self.assertIn(f"但已有撤稿声明《{NOTICE}》", ref["evidence"])
        self.assertIn("已撤稿", ref["action"])
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        text = out.getvalue()
        self.assertIn("!! [1] Author A. A retracted paper", text)
        self.assertIn(f"    已撤稿：DOI {DOI_GONE} 在 Crossref 已注册", text)
        self.assertIn(
            "汇总：共 1 条，可核实 1 条，已核实 0，已撤稿 1（必须处理 1，著录已注明 0），"
            "疑似编造 0，需人工处理 0，跳过 0，格式错误 0。",
            text,
        )
        self.assertEqual(text.splitlines()[-1], "结论：有 1 条必须处理（已撤稿 1）：[1]。")

    def test_noted_retraction_only_prompts(self):
        entries = [
            f"[1] Author A. {GONE_TITLE}（已撤稿）[J]. Journal, 1998. DOI: {DOI_GONE}.",
            f"[2] Author B. RETRACTED: {GONE_TITLE}[J]. Journal, 1998. DOI: 10.1000/gone.2.",
            f"[3] Author C. {GONE_TITLE}[J]. Journal, 1998. DOI: 10.1000/gone.3. (Retracted)",
        ]
        path = self.write(paper(entries, body="正文^[1,2]。^[3]。"))
        fake = FakeDb(crossref={"*": cr_hit(GONE_TITLE)}, updates={"*": upd_retracted(NOTICE)})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"], {"retracted_noted": 3})
        self.assertEqual(report["hard_fail"], 0)
        for ref in report["references"]:
            self.assertIn(f"这篇文献已撤稿（撤稿声明《{NOTICE}》），著录里已注明", ref["evidence"])
            self.assertEqual(ref["action"], "")
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertNotIn("!! ", text)
        self.assertEqual(text.count("    已撤稿（著录已注明）："), 3)
        self.assertIn("已核实 0，已撤稿 3（必须处理 0，著录已注明 3）", text)
        self.assertEqual(text.splitlines()[-1], "结论：没有必须处理的问题。")

    def test_lowercase_word_in_title_is_not_a_note(self):
        entry = "[1] Author A. Why papers get retracted[J]. Journal, 1998. DOI: 10.1000/gone.1."
        _code, ref, _ = self.one(
            entry,
            crossref={"*": cr_hit("Why papers get retracted")},
            updates={"*": upd_retracted(NOTICE)},
        )
        self.assertEqual(ref["status"], "retracted")

    def test_clean_doi_costs_one_updates_query(self):
        entry = BASE_ENTRIES[1]
        code, ref, fake = self.one(entry, crossref={DOI_2: cr_hit("Deep learning in education")})
        self.assertEqual((code, ref["status"]), (0, "verified"))
        self.assertEqual(ref["action"], "")
        self.assertEqual([call[:2] for call in fake.called("updates")], [("updates", (DOI_2,))])
        self.assertEqual([call[2] for call in fake.called("updates")], [{"timeout": 8.0}])
        self.assertEqual([call[0] for call in fake.calls], ["crossref", "updates"])

    def test_updates_are_not_queried_off_the_verified_path(self):
        cases = [
            (BASE_ENTRIES[1], {"crossref": {DOI_2: CR_MISS}}, "suspect"),
            (BASE_ENTRIES[1], {"crossref": {DOI_2: cr_mismatch("Other Title")}}, "mismatch"),
            (
                "[1] Some Title[J]. Journal, 2020. DOI: 10.1000/ok.1.",
                {"crossref": {"10.1000/ok.1": cr_mismatch("Some Title")}},
                "manual",
            ),
            (BASE_ENTRIES[0], {"openalex": {TITLE_1: oa_hit(TITLE_1)}}, "verified"),
            (BASE_ENTRIES[2], {}, "skip"),
        ]
        for entry, plans, status in cases:
            with self.subTest(status=status):
                _code, ref, fake = self.one(entry, **plans)
                self.assertEqual(ref["status"], status)
                self.assertEqual(fake.called("updates"), [])
        path = self.write(paper([BASE_ENTRIES[1]]))
        fake = FakeDb()
        _code, _out, _err = run_cli(["--input", str(path), "--offline"], fake)
        self.assertEqual(fake.calls, [])

    def test_updates_unavailable_is_offline(self):
        path = self.write(paper([BASE_ENTRIES[1]]))
        fake = FakeDb(crossref={DOI_2: cr_hit("Deep learning in education")})
        fake.updates[DOI_2] = fake.ApiUnavailable("api.crossref.org 持续返回 HTTP 429")
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 3)
        self.assertEqual(report["counts"], {"offline": 1})
        self.assertEqual(report["hard_fail"], 0)
        ref = report["references"][0]
        self.assertIn("api.crossref.org 持续返回 HTTP 429", ref["evidence"])
        self.assertIn("稍后", ref["action"])
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 3)
        self.assertIn("注意：[2] 共 1 条因接口不可用没能核实", out.getvalue())
        self.assertIn(
            "结论：没有必须处理的问题；有 1 条因接口不可用没能核实，不能算通过。", out.getvalue()
        )

    def test_updates_error_is_manual(self):
        entry = BASE_ENTRIES[1]
        code, ref, _ = self.one(
            entry, crossref={DOI_2: cr_hit("t")}, updates={DOI_2: RuntimeError("boom")}
        )
        self.assertEqual((code, ref["status"]), (0, "manual"))
        self.assertIn("查库时出错（RuntimeError：boom）", ref["evidence"])
        self.assertIn("人工核对", ref["action"])
        # 返回值缺键或类型不对：不能当成“没有撤稿”，按出错处理。
        for outcome in (None, {}, [1], {"notice": "x"}, {"retracted": True}):
            with self.subTest(outcome=outcome):
                _code, ref, _ = self.one(
                    entry, crossref={DOI_2: cr_hit("t")}, updates={DOI_2: outcome}
                )
                self.assertEqual(ref["status"], "manual")
                self.assertIn("Error", ref["evidence"])

    def test_mixed_report_counts_retractions(self):
        entries = [
            CLEAN_ENTRIES[0],
            f"[2] Author A. {GONE_TITLE}[J]. Journal, 1998. DOI: {DOI_GONE}.",
            f"[3] Author B. {GONE_TITLE}（已撤稿）[J]. Journal, 1998. DOI: 10.1000/gone.2.",
            "[4] Brown T, et al. Language models are few-shot learners[C]. NeurIPS, 2020. "
            "https://doi.org/10.48550/arXiv.2005.14165.",
        ]
        path = self.write(paper(entries, body="正文^[1]。^[2]。^[3]。^[4]。"))
        fake = FakeDb(
            crossref={"*": cr_hit(GONE_TITLE), DOI_4: CR_MISS},
            openalex={TITLE_1: oa_hit(TITLE_1)},
            updates={"*": upd_retracted(NOTICE)},
        )
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        self.assertEqual(
            report["counts"], {"verified": 1, "retracted": 1, "retracted_noted": 1, "suspect": 1}
        )
        self.assertEqual(report["hard_fail"], 2)
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        text = out.getvalue()
        self.assertIn(
            "已核实 1，已撤稿 2（必须处理 1，著录已注明 1），"
            "疑似编造 1（DOI 不存在 1，DOI 与题名不符 0）",
            text,
        )
        self.assertEqual(
            text.splitlines()[-1],
            "结论：有 2 条必须处理（DOI 不存在（疑似编造） 1，已撤稿 1）：[2] [4]。",
        )
        self.assertEqual(
            [line[:3] for line in text.splitlines() if line[3:4] == "["], ["   ", "!! ", "   ", "!! "]
        )


class CrossrefUpdatesTest(unittest.TestCase):
    """真的 _academic_db.query_crossref_updates：只把出网点换成按剧本返回的替身。"""

    def setUp(self):
        self.requests = []  # 每次出网的 (地址, 关键字参数)
        self.payload = {}
        real_get = real_db._http_get_json

        def fake_get(url, timeout=8.0, interval=None):
            self.requests.append((url, {"timeout": timeout, "interval": interval}))
            return self.payload

        real_db._http_get_json = fake_get
        self.addCleanup(setattr, real_db, "_http_get_json", real_get)
        self.addCleanup(os.environ.pop, "CROSSREF_MAILTO", None)
        os.environ.pop("CROSSREF_MAILTO", None)

    @staticmethod
    def update(kind, title):
        return {
            "message": {
                "total-results": 1,
                "items": [
                    {
                        "DOI": "10.1000/notice.1",
                        "title": [title],
                        "update-to": [{"type": kind, "DOI": "10.1000/gone.1"}],
                    }
                ],
            }
        }

    def test_requests_the_updates_filter_and_defaults_to_no_retraction(self):
        self.payload = {"message": {"total-results": 0, "items": []}}
        result = real_db.query_crossref_updates("10.1000/a(1)?b c")
        self.assertEqual(result, {"retracted": False, "notice": None})
        self.assertEqual(
            self.requests,
            [
                (
                    "https://api.crossref.org/works?filter=updates%3A10.1000%2Fa%281%29%3Fb+c",
                    {"timeout": 8.0, "interval": real_db._CROSSREF_LIST_INTERVAL},
                )
            ],
        )

    def test_empty_doi_makes_no_request(self):
        for doi in ("", None):
            self.assertEqual(
                real_db.query_crossref_updates(doi), {"retracted": False, "notice": None}
            )
        self.assertEqual(self.requests, [])

    def test_other_update_types_alone_are_not_retractions(self):
        # 除前两种外，都是 2026-12-03 从 Crossref 的更新记录里抽样见到的类型。
        for kind in (
            "correction",
            "erratum",
            "expression_of_concern",
            "withdrawal",
            "new_version",
            "new_edition",
        ):
            with self.subTest(kind=kind):
                self.payload = self.update(kind, "Some editorial notice")
                self.assertEqual(
                    real_db.query_crossref_updates("10.1000/gone.1"),
                    {"retracted": False, "notice": None},
                )

    def test_retraction_is_reported_with_its_notice_title(self):
        correction = self.update("correction", "Correction to: A retracted paper")
        retraction = self.update("retraction", NOTICE)
        again = self.update("retraction", "Retraction of the retraction notice")
        self.payload = {
            "message": {
                "items": [
                    correction["message"]["items"][0],
                    retraction["message"]["items"][0],
                    again["message"]["items"][0],
                ]
            }
        }
        self.assertEqual(
            real_db.query_crossref_updates("10.1000/gone.1"), {"retracted": True, "notice": NOTICE}
        )

    def test_retraction_without_a_title_still_counts(self):
        self.payload = self.update("retraction", "x")
        self.payload["message"]["items"][0]["title"] = []
        self.assertEqual(
            real_db.query_crossref_updates("10.1000/gone.1"), {"retracted": True, "notice": None}
        )

    def test_odd_payloads_mean_no_updates(self):
        payloads = (
            {},  # 404 时传输层返回的空对象
            {"message": {}},
            {"message": None},
            {"message": {"items": "x"}},
            {"message": {"items": [None, 3, {}, {"update-to": []}]}},
            {"message": {"items": [{"update-to": "retraction"}]}},
            {"message": {"items": [{"update-to": [None, 5, {"type": 7}]}]}},
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                self.payload = payload
                self.assertEqual(
                    real_db.query_crossref_updates("10.1000/gone.1"),
                    {"retracted": False, "notice": None},
                )

    def test_mailto_and_timeout_travel_with_the_request(self):
        os.environ["CROSSREF_MAILTO"] = "someone@example.org"
        real_db.query_crossref_updates("10.1000/x.1", timeout=3.5)
        real_db.query_crossref_updates("10.1000/x.2")
        os.environ.pop("CROSSREF_MAILTO")
        real_db.query_crossref_updates("10.1000/x.3")
        self.assertEqual(
            self.requests[0],
            (
                "https://api.crossref.org/works?filter=updates%3A10.1000%2Fx.1"
                "&mailto=someone%40example.org",
                {"timeout": 3.5, "interval": real_db._CROSSREF_LIST_INTERVAL},
            ),
        )
        self.assertEqual(
            self.requests[1],
            (
                "https://api.crossref.org/works?filter=updates%3A10.1000%2Fx.2"
                "&mailto=someone%40example.org",
                {"timeout": 8.0, "interval": real_db._CROSSREF_LIST_INTERVAL},
            ),
        )
        self.assertEqual(
            self.requests[2],
            (
                "https://api.crossref.org/works?filter=updates%3A10.1000%2Fx.3",
                {"timeout": 8.0, "interval": real_db._CROSSREF_LIST_INTERVAL},
            ),
        )


class OpenAlexLookupTest(unittest.TestCase):
    """真的 _academic_db：按题名搜、按 DOI 取，只把出网点换成按剧本返回的替身。"""

    ARXIV_DOI = "10.48550/arXiv.1706.03762"
    TITLE = "Attention is all you need"
    WORKS = "https://api.openalex.org/works"
    BY_DOI = f"{WORKS}/https://doi.org/"
    PLAIN_REQUEST = {"timeout": 8.0, "interval": None}

    def setUp(self):
        self.requests = []  # 每次出网的 (地址, 关键字参数)
        self.payload = {}
        real_get = real_db._http_get_json

        def fake_get(url, timeout=8.0, interval=None):
            self.requests.append((url, {"timeout": timeout, "interval": interval}))
            return self.payload

        real_db._http_get_json = fake_get
        self.addCleanup(setattr, real_db, "_http_get_json", real_get)
        self.addCleanup(os.environ.pop, "OPENALEX_API_KEY", None)
        os.environ.pop("OPENALEX_API_KEY", None)

    def test_doi_goes_into_the_path_and_the_title_is_compared(self):
        self.payload = {"title": "Attention Is All You Need", "publication_year": 2017}
        result = real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE)
        self.assertEqual(
            result,
            {
                "resolved": True,
                "title_match": True,
                "db_title": "Attention Is All You Need",
                "retracted": False,
                "pulled": False,
            },
        )
        other = "Scaling laws for neural language models"
        self.payload = {"title": other}
        result = real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE)
        self.assertEqual(
            result,
            {
                "resolved": True,
                "title_match": False,
                "db_title": other,
                "retracted": False,
                "pulled": False,
            },
        )
        # 题名、撤稿与下架标记一次取回，不多发请求。
        self.assertEqual(
            self.requests,
            [
                (
                    f"{self.BY_DOI}{self.ARXIV_DOI}?select=title%2Cis_retracted%2Cis_pulled",
                    self.PLAIN_REQUEST,
                ),
                (
                    f"{self.BY_DOI}{self.ARXIV_DOI}?select=title%2Cis_retracted%2Cis_pulled",
                    self.PLAIN_REQUEST,
                ),
            ],
        )

    def test_retraction_flag_is_read_strictly(self):
        # OpenAlex 的 is_retracted 是布尔值；缺失或不是 True 都按“没标撤稿”处理。
        for payload, retracted in (
            ({"title": self.TITLE, "is_retracted": True}, True),
            ({"title": self.TITLE, "is_retracted": False}, False),
            ({"title": self.TITLE}, False),
            ({"title": self.TITLE, "is_retracted": "true"}, False),
            ({"title": self.TITLE, "is_retracted": 1}, False),
        ):
            with self.subTest(payload=payload):
                self.payload = payload
                result = real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE)
                self.assertEqual(
                    result,
                    {
                        "resolved": True,
                        "title_match": True,
                        "db_title": self.TITLE,
                        "retracted": retracted,
                        "pulled": False,
                    },
                )

    def test_pulled_flag_is_read_strictly(self):
        # is_pulled 同样只认布尔值 True；缺字段时按没标下架处理。
        for payload, pulled in (
            ({"title": self.TITLE, "is_pulled": True}, True),
            ({"title": self.TITLE, "is_pulled": False}, False),
            ({"title": self.TITLE}, False),
            ({"title": self.TITLE, "is_pulled": "true"}, False),
            ({"title": self.TITLE, "is_pulled": 1}, False),
        ):
            with self.subTest(payload=payload):
                self.payload = payload
                result = real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE)
                self.assertEqual(result.get("pulled"), pulled)

    def test_not_found_and_records_without_a_usable_title(self):
        self.payload = {}  # 404 时传输层返回的空对象
        self.assertEqual(real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE), OA_DOI_MISS)
        # 有这条记录、但没有可比的题名：算查到了，题名对不上。
        payloads = (
            {"id": "https://openalex.org/W1"},
            {"title": None},
            {"title": "  "},
            {"title": ["x"]},
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                self.payload = payload
                self.assertEqual(
                    real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE),
                    {
                        "resolved": True,
                        "title_match": False,
                        "db_title": None,
                        "retracted": False,
                        "pulled": False,
                    },
                )
        # 著录里没切出题名时，库中题名照常带回，只是没法比对。
        self.payload = {"title": self.TITLE}
        for title in (None, ""):
            with self.subTest(title=title):
                result = real_db.query_openalex_doi(self.ARXIV_DOI, title)
                self.assertEqual(
                    result,
                    {
                        "resolved": True,
                        "title_match": False,
                        "db_title": self.TITLE,
                        "retracted": False,
                        "pulled": False,
                    },
                )

    def test_empty_doi_makes_no_request(self):
        for doi in ("", None):
            self.assertEqual(real_db.query_openalex_doi(doi, self.TITLE), OA_DOI_MISS)
        self.assertEqual(self.requests, [])

    def test_api_key_and_timeout_travel_with_the_request(self):
        os.environ["OPENALEX_API_KEY"] = "k1 x/2"
        real_db.query_openalex_doi("10.1000/a(1)?b c", self.TITLE, timeout=3.5)
        os.environ.pop("OPENALEX_API_KEY")
        real_db.query_openalex_doi(self.ARXIV_DOI, self.TITLE)
        self.assertEqual(
            self.requests,
            [
                (
                    f"{self.BY_DOI}10.1000/a%281%29%3Fb%20c?select=title%2Cis_retracted%2Cis_pulled&api_key=k1+x%2F2",
                    {"timeout": 3.5, "interval": None},
                ),
                (f"{self.BY_DOI}{self.ARXIV_DOI}?select=title%2Cis_retracted%2Cis_pulled", self.PLAIN_REQUEST),
            ],
        )

    def test_title_search_brings_back_the_year_of_the_candidate_chosen(self):
        self.payload = {
            "results": [
                {"title": self.TITLE, "publication_year": 2025},
                {"title": "Attention Is All You Need", "publication_year": 2017},
            ]
        }
        picked = real_db.query_openalex_title(self.TITLE, 2017)
        self.assertEqual(
            picked, {"hit": True, "db_title": "Attention Is All You Need", "db_year": 2017}
        )
        # 不带年份，或带了没有的年份：两个候选同分，取在结果里先出现的那个。
        for year in (None, 2020):
            with self.subTest(year=year):
                picked = real_db.query_openalex_title(self.TITLE, year)
                self.assertEqual(picked, {"hit": True, "db_title": self.TITLE, "db_year": 2025})
        self.assertEqual(
            self.requests[0],
            (
                f"{self.WORKS}?search=Attention+is+all+you+need&per-page=5"
                "&select=title%2Cpublication_year",
                self.PLAIN_REQUEST,
            ),
        )

    def test_title_search_miss_and_candidates_without_a_year(self):
        payloads = (
            {},  # 404 时传输层返回的空对象
            {"results": []},
            {"results": [{"title": "Deep nets", "publication_year": 2017}]},
            {"results": [{"publication_year": 2017}]},
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                self.payload = payload
                self.assertEqual(
                    real_db.query_openalex_title(self.TITLE, 2017),
                    {"hit": False, "db_title": None, "db_year": None},
                )
        # 命中但库里没登记年份、或登记的不是整数：照样算命中，年份记 None，由调用方去判。
        for value in ("<missing>", None, "2017"):
            with self.subTest(value=value):
                record = {"title": self.TITLE}
                if value != "<missing>":
                    record["publication_year"] = value
                self.payload = {"results": [record]}
                self.assertEqual(
                    real_db.query_openalex_title(self.TITLE, 2017),
                    {"hit": True, "db_title": self.TITLE, "db_year": None},
                )

    def test_empty_title_makes_no_request(self):
        for title in ("", None):
            self.assertEqual(
                real_db.query_openalex_title(title, 2017),
                {"hit": False, "db_title": None, "db_year": None},
            )
        self.assertEqual(self.requests, [])


# ---------------------------------------------------------------- 在线：场景与文本报告


class ScenarioTest(Base):
    def test_all_found(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb(crossref={"*": cr_hit("t")}, openalex={"*": oa_hit("t")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"], {"verified": 5})
        self.assertEqual(report["hard_fail"], 0)
        self.assertFalse(report["offline"])
        hit_all = FakeDb(crossref={"*": cr_hit("t")}, openalex={"*": oa_hit("t")})
        code, out, _ = run_cli(["--input", str(path)], hit_all)
        self.assertEqual(code, 0)
        self.assertIn("可核实 5 条", out.getvalue())
        self.assertIn("疑似编造 0", out.getvalue())
        self.assertIn("需人工处理 0", out.getvalue())
        self.assertIn("跳过 0", out.getvalue())
        self.assertIn("结论：没有必须处理的问题。", out.getvalue())

    def test_all_not_found(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb(crossref={"*": CR_MISS}, openalex={"*": OA_MISS})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        self.assertEqual(report["counts"], {"suspect": 2, "manual": 3})
        self.assertEqual(report["hard_fail"], 2)

    def test_all_api_unavailable(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb()
        fake.crossref = {"*": fake.ApiUnavailable("api.crossref.org 持续返回 HTTP 429")}
        fake.openalex = {"*": fake.ApiUnavailable("api.openalex.org 请求失败（URLError）")}
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 3)
        self.assertEqual(report["counts"], {"offline": 5})
        code, out, err = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 3)
        self.assertEqual(err.getvalue(), "")
        text = out.getvalue()
        self.assertIn("汇总：共 5 条，可核实 5 条，已核实 0，已撤稿 0，疑似编造 0，需人工处理 5（需人工核实 0，接口不可用 5），跳过 0，格式错误 0。", text)
        self.assertIn("注意：[1] [2] [3] [4] [5] 共 5 条因接口不可用没能核实", text)
        # 这一行还点明 OpenAlex 匿名额度用尽时的情形和出路。
        self.assertIn(
            "注意：[1] [2] [3] [4] [5] 共 5 条因接口不可用没能核实，不能算通过；请稍后重新运行，"
            "或先人工核对。OpenAlex 的匿名额度每天有限，用完时会一直这样：等额度重置，"
            "或设置 OPENALEX_API_KEY 后再跑。",
            text,
        )
        self.assertIn("结论：没有必须处理的问题；有 5 条因接口不可用没能核实，不能算通过。", text)
        self.assertEqual(text.count("    接口不可用："), 5)

    def test_all_other_exceptions(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb(crossref={"*": KeyError("resolved")}, openalex={"*": TypeError("oops")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"], {"manual": 5})
        self.assertEqual(report["hard_fail"], 0)

    def test_mixed(self):
        path = self.write(paper(CLEAN_ENTRIES))
        fake = FakeDb(
            crossref={DOI_2: cr_hit("Deep learning in education"), DOI_4: CR_MISS},
            openalex={TITLE_1: oa_hit(TITLE_1), "Deep nets": RuntimeError("boom")},
        )
        fake.openalex[TITLE_5] = fake.ApiUnavailable("api.openalex.org 返回 HTTP 503")
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        self.assertEqual(report["counts"], {"verified": 2, "suspect": 1, "manual": 1, "offline": 1})
        self.assertEqual(report["hard_fail"], 1)
        self.assertEqual(
            {item["num"]: item["status"] for item in report["references"]},
            {1: "verified", 2: "verified", 3: "suspect", 4: "offline", 5: "manual"},
        )
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        text = out.getvalue()
        self.assertIn("可核实 5 条", text)
        self.assertIn("已核实 2", text)
        self.assertIn("疑似编造 1（DOI 不存在 1，DOI 与题名不符 0）", text)
        self.assertIn("需人工处理 2（需人工核实 1，接口不可用 1）", text)
        self.assertIn("结论：有 1 条必须处理（DOI 不存在（疑似编造） 1）：[3]", text)
        self.assertIn("注意：[4] 共 1 条因接口不可用没能核实", text)
        self.assertEqual(text.splitlines()[-1].startswith("结论："), True)

    def test_text_report_layout(self):
        path = self.write(paper(BASE_ENTRIES))
        fake = FakeDb(
            crossref={DOI_2: cr_mismatch("Other Title"), DOI_4: CR_MISS},
            openalex={TITLE_1: OA_MISS, TITLE_5: oa_hit(TITLE_5)},
        )
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 1)
        lines = out.getvalue().splitlines()
        labels = {
            "verified": "已核实", "suspect": "DOI 不存在（疑似编造）", "mismatch": "DOI 与题名不符",
            "manual": "需人工核实", "skip": "跳过", "offline": "接口不可用",
            "format_error": "格式错误", "format_ok": "格式通过",
            "retracted": "已撤稿", "retracted_noted": "已撤稿（著录已注明）",
        }
        self.assertEqual(labels, vr.STATUS_LABELS)
        by_num = {}
        for index, line in enumerate(lines):
            if line[:1] in "! " and line[3:4] == "[":
                number = int(line[4 : line.index("]")])
                by_num[number] = lines[index + 1]
        self.assertEqual(sorted(by_num), list(range(1, 9)))
        expected = {
            1: "需人工核实", 2: "DOI 与题名不符", 3: "跳过", 4: "DOI 不存在（疑似编造）",
            5: "已核实", 6: "需人工核实", 7: "格式错误", 8: "格式错误",
        }
        for number, label in expected.items():
            with self.subTest(number=number):
                self.assertTrue(by_num[number].lstrip().startswith(label + "："), by_num[number])
        self.assertIn("可核实 7 条", out.getvalue())
        self.assertIn("已核实 1", out.getvalue())
        self.assertIn("疑似编造 2（DOI 不存在 1，DOI 与题名不符 1）", out.getvalue())
        self.assertIn("需人工处理 2（需人工核实 2，接口不可用 0）", out.getvalue())
        self.assertIn("跳过 1", out.getvalue())
        self.assertIn("格式错误 2", out.getvalue())
        self.assertIn(
            "结论：有 4 条必须处理（格式错误 2，DOI 不存在（疑似编造） 1，DOI 与题名不符 1）"
            "：[2] [4] [7] [8]。",
            out.getvalue(),
        )
        self.assertNotIn("注意：", out.getvalue())
        self.assertIn("[1] 张三, 李四. 高校教师工作负担研究[J]", out.getvalue())

    def test_numbering_issues_are_informational(self):
        entries = [BASE_ENTRIES[0], BASE_ENTRIES[1], BASE_ENTRIES[4]]
        body = "引一^[1]。引九^[9]。"
        path = self.write(paper(entries, body=body))
        fake = FakeDb(crossref={DOI_2: cr_hit("t")}, openalex={"*": oa_hit("t")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertEqual(report["numbering_issues"], 3)
        code, out, _ = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertIn("没有 1 条", out.getvalue())
        self.assertIn("没引 2 条", out.getvalue())

    def test_numbering_check_failure_is_survived(self):
        path = self.write(paper(CLEAN_ENTRIES))
        real_validate = validate_citations.validate

        def broken(_md_text):
            raise RuntimeError("编号检查坏了")

        validate_citations.validate = broken
        self.addCleanup(setattr, validate_citations, "validate", real_validate)
        fake = FakeDb(crossref={"*": cr_hit("t")}, openalex={"*": oa_hit("t")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual((code, report["numbering_issues"]), (0, 0))
        code, out, err = run_cli(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        self.assertIn("引文编号检查没能完成", err.getvalue())
        self.assertNotIn("引文编号提示", out.getvalue())


# ---------------------------------------------------------------- 编码与退出


class EncodingAndExitTest(Base):
    def test_gbk_console_does_not_crash(self):
        path = self.write(paper(["[1] 张三. 带 emoji 的论文😀[J]. 某期刊, 2020."]))
        for extra in ([], ["--json"], ["--offline"]):
            with self.subTest(extra=extra):
                buffer = io.BytesIO()
                out = io.TextIOWrapper(buffer, encoding="gbk", errors="strict")
                err = io.StringIO()
                args = ["--input", str(path)] + extra
                code, out, _err = run_cli(args, FakeDb(), out=out, err=err)
                out.flush()
                decoded = buffer.getvalue().decode("gbk")
                self.assertEqual(code, 0, decoded)
                self.assertNotIn("😀", decoded)
                if "--json" in extra:
                    report = json.loads(decoded)
                    self.assertEqual(report["total"], 1)
                    self.assertIn("?", report["references"][0]["raw"])

    def test_json_keeps_chinese_unescaped(self):
        path = self.write(paper([BASE_ENTRIES[0]]))
        _code, out, _err = run_cli(["--input", str(path), "--offline", "--json"])
        self.assertIn("张三", out.getvalue())
        self.assertNotIn("\\u", out.getvalue())
        self.assertEqual(out.getvalue().count("\n{"), 0)

    def test_exit_code_is_never_a_traceback(self):
        path = self.write(paper([BASE_ENTRIES[0], BASE_ENTRIES[1]]))
        fake = FakeDb(crossref={DOI_2: SystemExit("从查询函数里退出了")}, openalex={"*": oa_hit("t")})
        code, report = self.run_json(["--input", str(path)], fake)
        self.assertEqual(code, 0)
        # 一条查询里冒出 SystemExit 也只算这一条出错，其余条目照常出结果。
        self.assertEqual(report["counts"], {"verified": 1, "manual": 1})
        self.assertIn("SystemExit", self.ref(report, 2)["evidence"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
