#!/usr/bin/env python3
"""打包国赛支撑材料，并生成包内 README 与交付登记。

国赛要求：支撑材料与论文分开提交，RAR 或 ZIP，不超过 20 MB；内含可运行源程序、
自主查阅的数据资料、较大篇幅中间结果；声明使用 AI 时还必须包含《AI工具使用详情.pdf》。

用法:
  python package_support.py --project <项目目录> [--out 09_交付/支撑材料.zip]
                            [--max-mb 20] [--paper 07_排版/论文.pdf]
"""

from __future__ import annotations

import argparse
import hashlib
import platform
import re
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_tools as pdftools

INCLUDE = [
    ("04_代码", "code", ("results",)),          # results 单独打包，避免在包内出现两份
    ("05_图表/scripts", "figures", ()),
    ("02_数据/派生", "data", ()),
    ("04_代码/results", "results", ()),
]
# 单文件映射：数据清洗脚本与原始附件必须随包提交，否则"一键复现"链条在第一步就断
FILES = [
    ("02_数据/clean.py", "code/clean.py"),
    ("02_数据/gen_attachment.py", "code/gen_attachment.py"),
    ("02_数据/原始/demand_daily.csv", "data/demand_daily.csv"),
]
SKIP_PARTS = {"__pycache__", ".git", ".idea", ".vscode", "outputs", "node_modules"}
SKIP_SUFFIX = {".pyc", ".log", ".tmp", ".lock"}


def run(cmd: list) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return p.stdout or ""
    except (FileNotFoundError, OSError):
        return ""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def describe(arc: str) -> str:
    """给包内文件一句用途说明，避免 README 出现空占位。"""
    top = arc.split("/", 1)[0]
    kind = {"code": "程序", "data": "数据", "results": "结果", "figures": "成图脚本"}.get(top)
    if kind:
        return f"{kind}：随项目原样打包"
    return "说明与声明文件"


def collect(project: Path) -> list:
    items = []
    seen = set()
    for src, dst, skip_top in INCLUDE:
        base = project / src
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if SKIP_PARTS & set(p.parts) or p.suffix in SKIP_SUFFIX:
                continue
            rel = p.relative_to(base)
            if skip_top and rel.parts and rel.parts[0] in skip_top:
                continue
            key = str(rel).lower()
            if key in seen:
                continue
            seen.add(key)
            items.append((p, f"{dst}/{rel}".replace("\\", "/")))
    for src, arc in FILES:
        f = project / src
        if f.exists() and arc not in {a for _, a in items}:
            items.append((f, arc))
    for extra in (("09_交付/AI工具使用详情.pdf", "AI工具使用详情.pdf"),
                  ("08_审计/AI工具使用详情.pdf", "AI工具使用详情.pdf"),
                  ("竞赛配置.md", "竞赛配置.md")):
        f = project / extra[0]
        if f.exists() and extra[1] not in {arc for _, arc in items}:
            items.append((f, extra[1]))
    return items


def paper_declares_ai(paper: Path) -> bool:
    if not paper or not paper.exists():
        return False
    txt = pdftools.pdf_text(paper)
    if pdftools.cjk_count(txt) < 40:
        return False
    return bool(re.search(r"使用了\s*AI\s*工具", txt.replace(" ", "")))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="打包国赛支撑材料")
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--max-mb", type=float, default=20.0)
    ap.add_argument("--paper", type=Path)
    args = ap.parse_args()

    project = args.project
    items = collect(project)
    if not items:
        print(f"FAIL 未找到可打包内容：{project}/04_代码 等目录为空")
        return 2

    out = args.out or (project / "09_交付" / "支撑材料.zip")
    out.parent.mkdir(parents=True, exist_ok=True)

    ai_names = {"AI工具使用详情.pdf"}
    has_ai = any(arc.endswith(tuple(ai_names)) for _, arc in items)
    paper = args.paper or (project / "07_排版" / "论文.pdf")
    declares = paper_declares_ai(paper)

    readme = ["# 支撑材料说明", "",
              f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
              "- 匿名声明：包内不含参赛者姓名、学校、学院、赛区与指导教师信息。", "",
              "## 运行环境", "",
              "```text",
              f"Python {platform.python_version()} on {platform.system()} {platform.architecture()[0]}",
              "依赖：见 code/requirements.lock.txt（按该文件安装后再运行）", "```", "",
              "## 运行入口", "",
              "```bash", "cd code", "pip install -r requirements.lock.txt", "python run_all.py", "```",
              "",
              "预期输出：`results/` 下的结果文件与论文中引用的数值一致；"
              "`data/` 为清洗脚本的派生输出，`figures/` 为成图脚本。", "",
              "## 文件清单", "", "| 包内路径 | 大小(KB) | 说明 |", "|---|---|---|"]

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path, arc in items:
            z.write(path, arc)
        for path, arc in items:
            readme.append(f"| `{arc}` | {path.stat().st_size/1024:.0f} | {describe(arc)} |")
        z.writestr("README.md", "\n".join(readme) + "\n")

    mb = out.stat().st_size / 1024 / 1024
    problems = []
    if mb > args.max_mb:
        problems.append(f"体积 {mb:.2f} MB 超过上限 {args.max_mb} MB：先压位图、删中间大文件，不要删论文用到的代码")
    if declares and not has_ai:
        problems.append("论文声明使用了 AI 工具，但包内没有《AI工具使用详情.pdf》")
    if has_ai and not declares:
        problems.append("包内有《AI工具使用详情.pdf》，但论文声明写的是未使用 AI 工具，两处需一致")

    reg = project / "09_交付" / "交付登记.md"
    stamp = f"| 支撑材料.zip | — | {mb:.2f} MB | `{sha256(out)}` | {datetime.now().strftime('%Y-%m-%d %H:%M')} | {len(items)+1} 个文件 |"
    if reg.exists():
        txt = reg.read_text(encoding="utf-8")
        reg.write_text(re.sub(r"^\| 支撑材料\.zip .*$", stamp, txt, flags=re.M) if "支撑材料.zip" in txt
                       else txt.rstrip() + "\n" + stamp + "\n", encoding="utf-8")

    print(f"OK 已打包 {out}（{mb:.2f} MB，{len(items)+1} 个文件）")
    for p in problems:
        print("FAIL", p)
    if not problems:
        print("PASS 体积与 AI 详情一致性检查通过")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
