#!/usr/bin/env python3
"""poppler 工具定位：优先能正确抽取中文的版本。

Windows 上 PATH 里可能先命中 Git 自带的 xpdf 4.00，它对 XeLaTeX 生成的 CJK PDF
抽不出中文，会让"首页是否为摘要页""是否有目录"这类检查误判。本模块按
TeX 发行版目录 → 版本较新的 poppler → PATH 的顺序挑选可用工具。
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

_CANDIDATES: dict = {}


def _version(exe: str) -> tuple:
    try:
        out = subprocess.run([exe, "-v"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stderr or ""
    except (FileNotFoundError, OSError):
        return (0,)
    m = re.search(r"version\s+(\d+)\.?(\d+)?", out)
    return tuple(int(x or 0) for x in m.groups()) if m else (0,)


def _from_tex_root(name: str) -> str | None:
    for tex in ("xelatex", "pdflatex", "latexmk"):
        p = shutil.which(tex)
        if not p:
            continue
        cand = Path(p).parent / (name + (".exe" if Path(p).suffix.lower() == ".exe" else ""))
        if cand.exists():
            return str(cand)
    return None


def tool(name: str) -> str | None:
    """返回可用的 poppler 工具路径，找不到返回 None。"""
    if name in _CANDIDATES:
        return _CANDIDATES[name]
    pool = []
    tex = _from_tex_root(name)
    if tex:
        pool.append(tex)
    which = shutil.which(name)
    if which:
        pool.append(which)
    best, best_ver = None, (0,)
    for cand in pool:
        ver = _version(cand)
        if "pdftotext" in name and ver < (20,):
            continue
        if ver >= best_ver:
            best, best_ver = cand, ver
    _CANDIDATES[name] = best
    return best


def pdf_text(pdf: Path, first: int | None = None, last: int | None = None) -> str:
    exe = tool("pdftotext")
    if not exe:
        return ""
    cmd = [exe]
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    cmd += [str(pdf), "-"]
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout or ""
    except (FileNotFoundError, OSError):
        return ""


def pdf_info(pdf: Path) -> str:
    exe = tool("pdfinfo")
    if not exe:
        return ""
    try:
        return subprocess.run([exe, str(pdf)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout or ""
    except (FileNotFoundError, OSError):
        return ""


def pdf_info_pages(pdf: Path, count: int) -> str:
    exe = tool("pdfinfo")
    if not exe or not count:
        return ""
    try:
        return subprocess.run([exe, "-l", str(count), str(pdf)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout or ""
    except (FileNotFoundError, OSError):
        return ""


def cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fa5]", text))
