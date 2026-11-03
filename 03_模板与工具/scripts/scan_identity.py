#!/usr/bin/env python3
"""匿名与身份泄漏扫描（国赛要求：摘要页、正文、附录、支撑材料均不得出现身份信息）。

扫描范围包括：文件正文、文件名与目录名、PDF 文本与元数据。

用法:
  python scan_identity.py <目录或文件...> [--terms terms.txt] [--out 匿名扫描.md]

--terms 文件一行一个禁止出现的字符串（队内姓名、学校、学院、赛区、指导教师、队伍编号等），
以 # 开头的行忽略。不传 --terms 时只做通用格式扫描（邮箱、手机号、身份证号、个人路径）。
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_tools as pdftools

TEXT_EXT = {".tex", ".md", ".py", ".m", ".R", ".r", ".txt", ".csv", ".json", ".yaml", ".yml",
            ".typ", ".bib", ".cls", ".sty", ".ipynb", ".sh", ".bat", ".ps1", ".ini", ".cfg"}

GENERIC = [
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("身份证号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("个人路径", re.compile(r"([A-Za-z]:\\\\Users\\\\|/home/|C:\\Users\\)(?!\$|<)[\w.\u4e00-\u9fa5-]+")),
    ("学号样式", re.compile(r"(?<!\d)\d{10,12}(?!\d)")),
]

WEAK = [
    ("学校字样", re.compile(r"(大学|学院|职业技术|校区)")),
    ("赛区字样", re.compile(r"(赛区|省赛区)")),
    ("指导字样", re.compile(r"(指导教师|指导老师)")),
]





def scan_text(path: Path, terms: list, hits: list) -> None:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return
    for i, line in enumerate(text.splitlines(), 1):
        for name, pat in GENERIC:
            if pat.search(line):
                hits.append(("FAIL", name, f"{path}:{i}", line.strip()[:120]))
        for t in terms:
            if t.lower() in line.lower():
                hits.append(("FAIL", "自定义身份词", f"{path}:{i}", line.strip()[:120]))
        if path.suffix == ".tex" and re.search(r"\\author|\\school|\\universit", line):
            hits.append(("WARN", "作者宏", f"{path}:{i}", line.strip()[:120]))


def scan_names(root: Path, terms: list, hits: list) -> None:
    for p in [root] + list(root.rglob("*")):
        parts = list(p.relative_to(root).parts) if p != root else [p.name]
        for part in parts:
            for t in terms:
                if t.lower() in part.lower():
                    hits.append(("FAIL", "文件/目录名", str(p), part))
                    break


def scan_pdf(pdf_path: Path, terms: list, hits: list) -> None:
    info = pdftools.pdf_info(pdf_path)
    for k, v in re.findall(r"^(Author|Title|Subject|Keywords|Creator|Producer):\s*(.*)$", info, re.M):
        if k in ("Author", "Title", "Subject", "Keywords") and v.strip():
            hits.append(("FAIL", "PDF 元数据", str(pdf_path), f"{k} = {v.strip()}"))
    txt = pdftools.pdf_text(pdf_path)
    for i, line in enumerate(txt.splitlines(), 1):
        for name, pat in GENERIC:
            if name != "学号样式" and pat.search(line):
                hits.append(("FAIL", name + "(PDF)", f"{pdf_path}:{i}", line.strip()[:120]))
        for t in terms:
            if t.lower() in line.lower():
                hits.append(("FAIL", "自定义身份词(PDF)", f"{pdf_path}:{i}", line.strip()[:120]))


def scan_zip(z: Path, terms: list, hits: list) -> None:
    try:
        names = zipfile.ZipFile(z).namelist()
    except zipfile.BadZipFile:
        return
    for n in names:
        for t in terms:
            if t.lower() in n.lower():
                hits.append(("FAIL", "压缩包内路径", str(z), n))
                break


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="匿名与身份泄漏扫描")
    ap.add_argument("targets", nargs="+", type=Path)
    ap.add_argument("--terms", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    terms = []
    if args.terms and args.terms.exists():
        terms = [l.strip() for l in args.terms.read_text(encoding="utf-8").splitlines()
                 if l.strip() and not l.startswith("#")]
    if not terms:
        print("提示：未提供 --terms，只扫描通用格式（邮箱/手机号/身份证号/个人路径/长数字）。"
              "正式提交前请把姓名、学校、学院、赛区、队伍编号写进 terms 文件再扫一遍。")

    hits: list = []
    for tgt in args.targets:
        if tgt.is_file():
            if tgt.suffix == ".pdf":
                scan_pdf(tgt, terms, hits)
            elif tgt.suffix == ".zip":
                scan_zip(tgt, terms, hits)
            elif tgt.suffix in TEXT_EXT:
                scan_text(tgt, terms, hits)
            for t in terms:
                if t.lower() in tgt.name.lower():
                    hits.append(("FAIL", "文件名", str(tgt), tgt.name))
            continue
        for p in sorted(tgt.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix in TEXT_EXT:
                scan_text(p, terms, hits)
            elif p.suffix == ".pdf":
                scan_pdf(p, terms, hits)
            elif p.suffix == ".zip":
                scan_zip(p, terms, hits)
        scan_names(tgt, terms, hits)

    # 长数字在数据文件里是正常的，降级为提示
    norm = []
    for level, kind, loc, snippet in hits:
        if kind == "学号样式":
            level = "WARN"
        norm.append((level, kind, loc, snippet))
    fails = [h for h in norm if h[0] == "FAIL"]

    lines = ["# 匿名扫描报告", "", f"- 目标：{', '.join(str(t) for t in args.targets)}",
             f"- 自定义身份词条数：{len(terms)}", ""]
    if norm:
        lines += ["| 级别 | 类型 | 位置 | 片段 |", "|---|---|---|---|"]
        lines += [f"| {lv} | {k} | `{loc}` | {s} |" for lv, k, loc, s in norm[:200]]
        if len(norm) > 200:
            lines.append(f"| … | | | 其余 {len(norm) - 200} 条省略 |")
    else:
        lines.append("无命中。")
    lines += ["", f"**结论：{'未发现身份信息泄漏' if not fails else str(len(fails)) + ' 条必须处理'}**", ""]
    report = "\n".join(lines)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
    print(report)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
