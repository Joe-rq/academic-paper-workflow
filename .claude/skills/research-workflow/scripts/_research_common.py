"""research-workflow 共享工具：项目定位、编号、front matter、章节解析、哈希。"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

STATUSES = ("open", "testing", "supported", "refuted", "inconclusive", "parked")
STUDY_TYPES = ("experiment", "corpus", "fieldwork", "archive", "formal", "simulation")
STUDY_STATUSES = ("planned", "running", "completed", "abandoned")

TYPE_FIELDS = {
    "experiment": """- 代码版本（commit / tag）：
- 数据与权重来源、许可、manifest、sha256：
- 容器 / Python / CUDA / 框架版本：
- 随机种子：
- 运行命令：
- 算力与费用：""",
    "corpus": """- 语料来源与许可：
- 抽样与清洗规则：
- 标注方案、标注者、一致性（κ / α）：
- 版本与哈希：""",
    "fieldwork": """- 对象与招募方式：
- 伦理审批号：
- 访谈 / 观察提纲：
- 编码方案与饱和判据：
- 原始记录的存放位置与脱敏规则：""",
    "archive": """- 馆藏机构与档案号：
- 年代、版本、真伪鉴定：
- 摘录规则：
- 可复核路径（调档号 / URL / 缩微号）：""",
    "formal": """- 定义与公理：
- 证明脚本 / 检查器名称与版本：
- 机器验证结果：
- 反例搜索范围：""",
    "simulation": """- 模型与方程：
- 参数与取值范围：
- 随机种子：
- 收敛判据：
- 敏感性分析：""",
}

TYPE_REQUIRED = {
    "experiment": ("代码版本", "数据与权重来源", "运行命令"),
    "corpus": ("语料来源", "标注方案"),
    "fieldwork": ("伦理审批号", "访谈 / 观察提纲"),
    "archive": ("馆藏机构与档案号", "可复核路径"),
    "formal": ("定义与公理", "证明脚本"),
    "simulation": ("模型与方程", "随机种子"),
}

RECORD_SECTIONS = (
    "1. 问题与假设",
    "2. 设计与材料",
    "3. 程序与环境",
    "4. 分析计划",
    "5. 结果",
    "6. 结论",
    "7. 边界",
    "8. 偏离声明",
    "9. 产物与校验和",
    "10. 复现路径",
)

CARD_SECTIONS = ("假设", "对立解释", "判别预测", "判据（三档）", "边界")


def find_repo_root(start: Path | None = None) -> Path | None:
    """从脚本位置向上找仓库根（含 templates/research-project 与 .claude/skills）。"""
    here = (start or Path(__file__).resolve()).resolve()
    for parent in [here, *here.parents]:
        if (parent / "templates" / "research-project").is_dir() and (
            parent / ".claude" / "skills"
        ).is_dir():
            return parent
    return None


def find_project_root(start: Path | None = None) -> Path | None:
    """从当前目录向上找科研项目根（含 brief.md）。"""
    here = (start or Path.cwd()).resolve()
    for parent in [here, *here.parents]:
        if (parent / "brief.md").is_file():
            return parent
    return None


def find_template_root() -> Path | None:
    """定位 templates/research-project：仓库内、skill 目录、或 ~/.claude/templates。"""
    candidates = []
    repo = find_repo_root()
    if repo:
        candidates.append(repo / "templates" / "research-project")
    skill_dir = Path(__file__).resolve().parent.parent
    candidates.append(skill_dir / "templates" / "research-project")
    candidates.append(Path.home() / ".claude" / "templates" / "research-project")
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None


def safe_slug(slug: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", slug):
        raise ValueError("slug 只能是小写字母、数字与连字符，且以字母或数字开头")
    return slug


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text).strip("-").lower()
    return text[:64] or "unit"


def next_id(parent: Path, prefix: str) -> str:
    nums = []
    if parent.is_dir():
        for child in parent.iterdir():
            m = re.match(rf"^{re.escape(prefix)}(\d{{3}})-", child.name)
            if m:
                nums.append(int(m.group(1)))
    return f"{prefix}{max(nums, default=0) + 1:03d}"


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return {}, text
    data: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data, text[m.end() :]


def set_front_matter(text: str, key: str, value: str) -> str:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return f"---\n{key}: {value}\n---\n\n{text}"
    block = m.group(1)
    if re.search(rf"^{re.escape(key)}:", block, re.MULTILINE):
        block = re.sub(
            rf"^{re.escape(key)}:.*$", f"{key}: {value}", block, count=1, flags=re.MULTILINE
        )
    else:
        block = block + f"\n{key}: {value}"
    return text[: m.start()] + f"---\n{block}\n---\n" + text[m.end() :]


def strip_comments(content: str) -> str:
    return re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL).strip()


def get_section(text: str, heading: str, level: int = 2) -> str:
    marker = "#" * level
    pattern = re.compile(rf"^{marker}\s+{re.escape(heading)}\s*$", re.MULTILINE)
    m = pattern.search(text)
    if not m:
        return ""
    start = m.end()
    next_heading = re.compile(rf"^#{{1,{level}}}\s+", re.MULTILINE).search(text, start)
    end = next_heading.start() if next_heading else len(text)
    return text[start:end]


def check_criteria_table(section: str) -> list[str]:
    """检查三档判据表：支持 / 证伪 / 无法判定三行的条件列是否为空。"""
    problems: list[str] = []
    rows: dict[str, str] = {}
    for line in section.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        label = cells[0]
        if label in ("支持", "证伪", "无法判定"):
            rows[label] = cells[1]
    for label in ("支持", "证伪", "无法判定"):
        if label not in rows:
            problems.append(f"判据表缺「{label}」行")
        elif not rows[label]:
            problems.append(f"判据表「{label}」的条件为空")
    return problems


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def hypothesis_dir(root: Path, hid: str) -> Path | None:
    base = root / "research"
    if not base.is_dir():
        return None
    for child in sorted(base.iterdir()):
        if child.is_dir() and re.match(rf"^{re.escape(hid)}-", child.name):
            return child
    return None


def all_hypothesis_dirs(root: Path) -> list[Path]:
    base = root / "research"
    if not base.is_dir():
        return []
    return sorted(
        p for p in base.iterdir() if p.is_dir() and re.match(r"^h\d{3}-", p.name)
    )


def relpath(path: Path, base: Path) -> str:
    """跨同级目录也能算相对路径；返回 POSIX 风格，避免反斜杠进 JSON。"""
    return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()
