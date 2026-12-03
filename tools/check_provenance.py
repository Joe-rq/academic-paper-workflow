#!/usr/bin/env python3
"""来源检查：找出本仓库文本里与指定上游目录逐字相同的连续串（只读，不改任何文件）。

做法: 把本仓库全部文本文件归一化后拼成语料、建 K 元组索引，再逐个扫上游文本文件。
上游某处连续 K 个字符在本仓库出现过，就向右延伸得到一条共有串，并记下它来自哪个上游文件。
扫完后按本地位置归并: 同一起点取最长，被另一条完全盖住的丢弃，它的出处并入盖住它的那条。
两条相邻的共有串不会仅因为在本地相邻就拼在一起——拼出来的串得在上游里也存在才算数。

归一化: 全角标点转半角、小写、去空白；占位符（{{X}}）原样保留。长度一律指归一化后的字符数。

默认只报两类命中:
  NL  含 >= 3 个汉字的串（自然语言）
  ID  汉字不足 3 个，但含 >= 10 个字母且不在通用词表里的拉丁词的串（标识符 / 键名）
表格语法、路径、通用英文词不报；--show-all 可以全部列出。

用法:
  python -I tools/check_provenance.py --upstream <上游目录> [--upstream <上游目录> ...] [选项]

上游目录由调用者提供（克隆或本机缓存）。本工具不联网、不进 CI，只能对照调用者手头的上游版本。
命中不等于抄袭: 命中是线索，是不是别人的表达要逐条看。--fail-over 只适合在人工分类之后当回归阈值用。

退出码: 0 正常结束；1 有超过 --fail-over 阈值的自然语言命中；2 自检失败。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

EXT = {
    ".md",
    ".tpl",
    ".sh",
    ".py",
    ".txt",
    ".yaml",
    ".yml",
    ".json",
    ".js",
    ".ts",
    ".css",
    ".toml",
    ".tex",
    ".html",
}
SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "_scratch",
    "output",
    "_archive",
}
# 以这些结尾的目录也不看：*.egg-info 是本地安装生成的元数据，已被 .gitignore 排除。
SKIP_DIR_SUFFIXES = (".egg-info",)
MIN_ID = 10  # 判为标识符所需的最少字母数
MAX_SOURCES = 200  # 每条共有串最多记多少个来源文件
CJK = re.compile(r"[㐀-䶿一-鿿]")
LATW = re.compile(r"[A-Za-z]+")
# 任何学术工具都会用的英文常用词，不算“别人的表达”
STOP = {
    "research",
    "workflow",
    "evidence",
    "findings",
    "hypothesis",
    "hypotheses",
    "markdown",
    "registry",
    "template",
    "templates",
    "argument",
    "fallback",
    "standard",
    "standards",
    "coverage",
    "complete",
    "completed",
    "statistic",
    "statistics",
    "citation",
    "citations",
    "comparison",
    "location",
    "preregistration",
    "conclusion",
    "artifacts",
    "experiment",
    "research-project",
    "paper-workflow",
    "research-workflow",
    "paper-evidence",
}
PUNCT = str.maketrans(
    {
        "，": ",",
        "。": ".",
        "；": ";",
        "：": ":",
        "（": "(",
        "）": ")",
        "！": "!",
        "？": "?",
        "「": '"',
        "」": '"',
        "『": '"',
        "』": '"',
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "—": "-",
        "–": "-",
        "…": ".",
        "、": ",",
        "《": "<",
        "》": ">",
        "·": "-",
        "　": "",
    }
)


def norm(t: str) -> str:
    return re.sub(r"[\s\x00]+", "", t.translate(PUNCT)).lower()


def norm_map(t: str) -> tuple[str, list[int]]:
    """归一化串 + 每个归一化字符在原文中的下标（用于回显原文）。结果与 norm(t) 一致。"""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(t):
        c = ch.translate(PUNCT)
        if not c or c.isspace() or c == "\x00":
            continue
        for x in c:
            out.append(x.lower())
            idx.append(i)
    return "".join(out), idx


def read(p: str) -> str:
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def list_files(root: str) -> list[str]:
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(
            d for d in dns if d not in SKIP_DIRS and not d.endswith(SKIP_DIR_SUFFIXES)
        )
        for fn in fns:
            if os.path.splitext(fn)[1].lower() in EXT:
                out.append(os.path.join(dp, fn))
    return sorted(out)


def extend(a: str, a0: int, b: str, b0: int) -> int:
    """a[a0:] 与 b[b0:] 的最长公共前缀长度。"""
    lim = min(len(a) - a0, len(b) - b0)
    if lim <= 0 or a[a0] != b[b0]:
        return 0
    n = 0
    step = 16
    while n + step <= lim and a[a0 + n : a0 + n + step] == b[b0 + n : b0 + n + step]:
        n += step
    while n < lim and a[a0 + n] == b[b0 + n]:
        n += 1
    return n


def locate(offsets: list[int], pos: int) -> tuple[int, int]:
    """语料位置 -> (文件序号, 该文件内偏移)。"""
    lo, hi = 0, len(offsets) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if offsets[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo, pos - offsets[lo]


def classify(text: str, min_han: int) -> tuple[str, object]:
    han = len(CJK.findall(text))
    if han >= min_han:
        return "NL", han
    words = [w.lower() for w in LATW.findall(text) if len(w) >= MIN_ID]
    words = [w for w in words if not any(w == s or w.startswith(s) for s in STOP)]
    return ("ID", words) if words else (None, None)


def add_source(
    sources: dict[int, list[tuple[int, int, int]]], u: int, o: int, a: int, b: int
) -> None:
    """登记一处出处: 上游文件 u 从 o-(a-start) 起，与本地 [a, b) 逐字相同。同一对齐位置只留最宽的一段。"""
    for o0, a0, b0 in sources.get(u, []):
        if o0 - a0 == o - a and a0 <= a and b <= b0:
            return
    sources.setdefault(u, []).append((o, a, b))


def merge(
    hits: list[tuple[int, int, int, int]], offsets: list[int]
) -> dict[int, list[dict]]:
    """把 (本地位置, 长度, 上游序号, 上游偏移) 归并成每个本地文件的共有串清单。"""
    by_file: dict[int, dict[tuple[int, int], dict[int, list[int]]]] = defaultdict(dict)
    for lpos, ln, u, upos in hits:
        f, start = locate(offsets, lpos)
        by_file[f].setdefault((start, ln), {}).setdefault(u, []).append(upos)
    kept: dict[int, list[dict]] = {}
    for f, runs in by_file.items():
        kept[f] = []
        for (start, ln), srcs in sorted(
            runs.items(), key=lambda kv: (kv[0][0], -kv[0][1])
        ):
            for r in kept[f]:
                if r["start"] <= start and start + ln <= r["start"] + r["len"]:
                    for u, offs in srcs.items():
                        for o in offs:
                            add_source(r["sources"], u, o, start, start + ln)
                    break
            else:
                r = {"start": start, "len": ln, "sources": {}}
                for u, offs in srcs.items():
                    for o in offs:
                        add_source(r["sources"], u, o, start, start + ln)
                kept[f].append(r)
    return kept


def main() -> None:
    ap = argparse.ArgumentParser(description="找出本仓库文本里与上游逐字相同的连续串")
    ap.add_argument(
        "--upstream", action="append", required=True, help="上游目录，可重复"
    )
    ap.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parent.parent),
        help="本仓库根目录（默认: tools/ 的上一级）",
    )
    ap.add_argument("--k", type=int, default=6, help="最短种子长度（默认 6）")
    ap.add_argument(
        "--min-len", type=int, default=6, help="只报告不短于这个长度的串（默认 6）"
    )
    ap.add_argument(
        "--min-han", type=int, default=3, help="判为自然语言所需的最少汉字数（默认 3）"
    )
    ap.add_argument(
        "--cap",
        type=int,
        default=200,
        help="同一种子在本地出现太多次时，均匀抽多少处延伸（默认 200）",
    )
    ap.add_argument(
        "--show-all",
        action="store_true",
        help="不过滤分类，列出全部共有串（上游很大时请配合 --min-len）",
    )
    ap.add_argument("--json", default="", help="把完整结果写到这个文件；默认只打印摘要")
    ap.add_argument(
        "--fail-over",
        type=int,
        default=0,
        help="出现长度超过这个值的自然语言命中时退出码 1（默认 0，不启用）",
    )
    args = ap.parse_args()
    k = args.k
    t0 = time.time()

    # 本地语料与索引。原文和下标映射一并留下: 回显只用这里读到的内容, 不再读第二遍
    names, norms, raws, amaps, parts, offsets = [], [], [], [], [], []
    pos = 0
    for p in list_files(args.repo):
        raw = read(p)
        key, amap = norm_map(raw)
        if not key:
            continue
        offsets.append(pos)
        parts.append(key)
        names.append(os.path.relpath(p, args.repo))
        norms.append(key)
        raws.append(raw)
        amaps.append(amap)
        pos += len(key) + 1
    corpus = "\x00".join(parts)
    idx: dict[str, list[int]] = defaultdict(list)
    for i in range(len(corpus) - k + 1):
        idx[corpus[i : i + k]].append(i)

    # 上游文件清单；标签取目录名，重名时加序号
    upfiles: list[tuple[str, str, str]] = []
    labels: dict[str, int] = {}
    for root in args.upstream:
        base = os.path.basename(os.path.abspath(root))
        n = labels.get(base, 0)
        labels[base] = n + 1
        label = base if n == 0 else f"{base}#{n}"
        for p in list_files(root):
            upfiles.append((label, root, os.path.relpath(p, root)))
    if not upfiles:
        print("ERROR: 上游目录下没有可读的文本文件", file=sys.stderr)
        raise SystemExit(2)

    # 逐个扫上游文件。上一个位置已经盖住的子串不再记；又短又没有汉字的串不可能是 NL 或 ID，也不记
    hits: list[tuple[int, int, int, int]] = []
    seen: set[bytes] = set()
    sampled: dict[str, list[int]] = {}
    for u, (label, root, rel) in enumerate(upfiles):
        b = norm(read(os.path.join(root, rel)))
        if not b:
            continue
        digest = hashlib.sha1(b.encode("utf-8")).digest()
        if digest in seen:
            continue
        seen.add(digest)
        hans = [m.start() for m in CJK.finditer(b)]
        prev: dict[int, int] = {}
        i, n = 0, len(b)
        while i + k <= n:
            posts = idx.get(b[i : i + k])
            cur: dict[int, int] = {}
            if posts:
                if len(posts) > args.cap:
                    gram = b[i : i + k]
                    if gram not in sampled:
                        step = len(posts) / args.cap
                        sampled[gram] = [posts[int(j * step)] for j in range(args.cap)]
                    posts = sampled[gram]
                for p0 in posts:
                    ln = k + extend(b, i + k, corpus, p0 + k)
                    if ln < args.min_len or prev.get(p0 - 1) == ln + 1:
                        continue
                    if (
                        not args.show_all
                        and ln < MIN_ID
                        and bisect_left(hans, i + ln) - bisect_left(hans, i)
                        < args.min_han
                    ):
                        continue
                    hits.append((p0, ln, u, i))
                    cur[p0] = ln
            prev = cur
            i += 1
    kept = merge(hits, offsets)

    upcache: dict[int, str] = {}

    def up_text(u: int) -> str:
        if u not in upcache:
            _, root, rel = upfiles[u]
            upcache[u] = norm(read(os.path.join(root, rel)))
        return upcache[u]

    # 自检对每条共有串都做: (1) 每条出处登记的本地子区间，必须逐字出现在它登记的上游文件里;
    #                        (2) 回显的原文归一化之后必须就是那条共有串
    # 表格语法、路径这类既不显示也不写文件 (--show-all 除外)
    report, bad, total = [], 0, 0
    for f in sorted(kept, key=lambda i: names[i]):
        runs = []
        for r in sorted(kept[f], key=lambda r: -r["len"]):
            text = norms[f][r["start"] : r["start"] + r["len"]]
            shown_text = raws[f][
                amaps[f][r["start"]] : amaps[f][r["start"] + r["len"] - 1] + 1
            ]
            total += 1
            if norm(shown_text) != text:
                bad += 1
                print(f"BAD 回显错位 {names[f]} {shown_text[:40]!r}", file=sys.stderr)
            sources = []
            for u, offs in sorted(r["sources"].items()):
                src = up_text(u)
                for o, a, bnd in offs:
                    total += 1
                    if src[o : o + bnd - a] != norms[f][a:bnd]:
                        bad += 1
                        print(
                            f"BAD {names[f]} {text[:40]!r} ← {upfiles[u][0]}/{upfiles[u][2]}",
                            file=sys.stderr,
                        )
                o, a, bnd = offs[0]
                sources.append(
                    {
                        "file": f"{upfiles[u][0]}/{upfiles[u][2]}",
                        "count": len(offs),
                        "ctx": src[max(0, o - 24) : o + bnd - a + 24],
                    }
                )
            kind, extra = classify(text, args.min_han)
            if kind is None and not args.show_all:
                continue
            sources.sort(key=lambda s: -s["count"])
            runs.append(
                {
                    "kind": kind or "??",
                    "len": r["len"],
                    "text": shown_text,
                    "extra": extra,
                    "sources": sources[:MAX_SOURCES],
                    "more_sources": max(0, len(sources) - MAX_SOURCES),
                }
            )
        if runs:
            report.append({"local": names[f], "chars": len(norms[f]), "runs": runs})

    for e in sorted(
        report, key=lambda e: -sum(r["len"] for r in e["runs"] if r["kind"] == "NL")
    ):
        nl = sum(r["len"] for r in e["runs"] if r["kind"] == "NL")
        print(
            f"\n### {e['local']}   自然语言 {nl}/{e['chars']}   标识符 {sum(r['kind'] == 'ID' for r in e['runs'])}"
        )
        for r in e["runs"]:
            t = r["text"].replace("\n", "⏎")
            print(f"  [{r['kind']} {r['len']}] {t[:100]}{'…' if len(t) > 100 else ''}")
            print(
                "                ← "
                + "；".join(f"{s['file']} ×{s['count']}" for s in r["sources"][:3])
            )
    print(
        f"\n上游 {len(args.upstream)} 个根 {len(seen)} 个文件（去重后）；本地 {len(names)} 个文件 {len(corpus)} 字符；"
        f"自检 {total} 条，不成立 {bad} 条；列出 {len(report)} 个文件；用时 {time.time() - t0:.0f}s"
    )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    if bad:
        raise SystemExit(2)
    if args.fail_over:
        over = sum(
            1
            for e in report
            for r in e["runs"]
            if r["kind"] == "NL" and r["len"] > args.fail_over
        )
        if over:
            print(
                f"FAIL: 有 {over} 条自然语言命中长于 {args.fail_over}", file=sys.stderr
            )
            raise SystemExit(1)


if __name__ == "__main__":
    main()
