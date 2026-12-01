"""初始化科研项目：从 templates/research-project 复制项目骨架。

用法: python init_research.py --name "项目名" [--output-dir ./] [--question "..."]
已有文件不覆盖，可以重复运行。
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from _research_common import find_template_root, slugify

PLACEHOLDERS = {
    "QUESTION": "（待填：一句话，这个项目要回答什么问题）",
    "BASIS": "（待填：用什么观测、对照或指标判断假设成立）",
    "SCOPE": "（待填：先写一句总的原则，再逐条列进下表）",
    "DONE": "（待填：本项目自己的完成标准）",
}

EXTRA_DIRS = (
    "_scratch",
    "research",
    "papers",
    "registry",
    "log",
    "log/lessons",
    "survey",
    "standards",
    "materials",
    "scripts",
)


def render(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化科研项目")
    parser.add_argument("-n", "--name", required=True, help="项目名")
    parser.add_argument("-o", "--output-dir", default=".", help="输出目录")
    parser.add_argument("--question", default="", help="研究问题（一句）")
    parser.add_argument("--basis", default="", help="答案以什么为准（一句）")
    args = parser.parse_args()

    template = find_template_root()
    if template is None:
        print(
            "ERROR: 找不到研究项目模板 templates/research-project；"
            "全局安装时复制到 ~/.claude/templates/research-project"
        )
        raise SystemExit(1)

    output = Path(args.output_dir).resolve()
    if args.output_dir == ".":
        output = output / slugify(args.name)
    output.mkdir(parents=True, exist_ok=True)

    values = {
        "PROJECT": args.name,
        "DATE": date.today().isoformat(),
        **PLACEHOLDERS,
    }
    if args.question:
        values["QUESTION"] = args.question
    if args.basis:
        values["BASIS"] = args.basis

    created: list[str] = []
    skipped: list[str] = []
    for item in sorted(template.rglob("*")):
        rel = item.relative_to(template)
        dest = output / rel
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            continue
        if dest.exists():
            skipped.append(rel.as_posix())
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render(item.read_text(encoding="utf-8"), values), encoding="utf-8")
        created.append(rel.as_posix())

    for d in EXTRA_DIRS:
        (output / d).mkdir(parents=True, exist_ok=True)

    print(f"科研项目已创建: {output}")
    print(f"  新建 {len(created)} 个文件；跳过 {len(skipped)} 个已存在文件")
    print("下一步:")
    print("  1. 打开 brief.md，填研究问题、答案以什么为准、范围和完成标准")
    print('  2. /research-workflow hypo "你的第一条可证伪假设"')
    print("  3. /research-workflow check")


if __name__ == "__main__":
    main()
