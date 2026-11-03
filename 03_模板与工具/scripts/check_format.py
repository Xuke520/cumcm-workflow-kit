#!/usr/bin/env python3
"""国赛论文 PDF 的格式合规自检。

检查项来自《全国大学生数学建模竞赛论文格式规范（2026 年修订稿）》：
首页构成、是否含目录、正文页数上限、页码起点、页面尺寸、文件体积、AI 声明是否存在、PDF 元数据。

用法:
  python check_format.py <论文.pdf> [--mode electronic|print] [--max-body 30]
                         [--max-mb 20] [--out 格式检查.md]

依赖 poppler 的 pdfinfo 与 pdftotext（不在 PATH 时相应检查会记为 SKIP，不影响其余项）。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_tools as pdftools

A4_W, A4_H = 595.28, 841.89
TOL = 2.0


def page_texts(path: Path, n: int) -> list:
    return [pdftools.pdf_text(path, i, i) for i in range(1, n + 1)]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="国赛论文格式自检")
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--mode", choices=["electronic", "print"], default="electronic")
    ap.add_argument("--max-body", type=int, default=30)
    ap.add_argument("--max-mb", type=float, default=20.0)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    pdf = args.pdf
    if not pdf.exists():
        print(f"FAIL 文件不存在：{pdf}")
        return 2

    info = pdftools.pdf_info(pdf)
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    pages = int(m.group(1)) if m else 0
    size_mb = pdf.stat().st_size / 1024 / 1024

    lines, fails = [], 0

    def check(ok_level: str, name: str, detail: str) -> None:
        nonlocal fails
        lines.append(f"| {name} | {ok_level} | {detail} |")
        if ok_level == "FAIL":
            fails += 1

    if pages == 0:
        check("SKIP", "总页数", "pdfinfo 不可用")
    else:
        check("PASS", "总页数", f"{pages} 页")

    check("PASS" if size_mb <= args.max_mb else "FAIL", "文件体积",
          f"{size_mb:.2f} MB（上限 {args.max_mb} MB，且不得再压缩打包）")

    texts = page_texts(pdf, pages) if pages else []
    cjk = pdftools.cjk_count(chr(10).join(texts))
    text_ok = cjk >= 40
    head = texts[0].replace(" ", "") if texts else ""
    if not text_ok:
        print("WARN PDF 文本层抽出的中文过少（poppler 版本过旧或字体缺 ToUnicode），"
              "首页/目录/正文页数/AI 声明需目视核验。")

    if args.mode == "electronic":
        ok = ("摘要" in head) and ("承诺书" not in head) and ("编号专用页" not in head)
        check(("PASS" if ok else "FAIL") if text_ok else "SKIP", "电子版首页", "首页应为摘要专用页，且不含承诺书/编号专用页")
        offset = 1
    else:
        ok = texts and "承诺书" in texts[0].replace(" ", "")
        ok2 = len(texts) > 1 and "编号" in texts[1].replace(" ", "")
        check(("PASS" if (ok and ok2) else "FAIL") if text_ok else "SKIP", "纸质版前两页",
              f"第1页承诺书={'有' if ok else '无'}，第2页编号专用页={'有' if ok2 else '无'}")
        offset = 3

    toc = [i + 1 for i, t in enumerate(texts)
           if any(re.fullmatch(r"(目\s*录|目录|Contents|Table of Contents)", ln.strip())
                  for ln in t.splitlines() if ln.strip())]
    check(("PASS" if not toc else "FAIL") if text_ok else "SKIP", "目录",
          "未出现目录页" if not toc else f"第 {toc} 页疑似目录，规范要求不要目录")

    appx = [i + 1 for i, t in enumerate(texts)
            if any(re.match(r"^附\s*录\s*[A-Z0-9]?\s*\S*", ln.strip())
                   for ln in t.splitlines()[:4] if ln.strip())]
    if appx and pages:
        body_pages = appx[0] - offset
        check("PASS" if body_pages <= args.max_body else "FAIL", "正文页数",
              f"正文约 {body_pages} 页（上限 {args.max_body}，附录不计入）")
    else:
        check("WARN" if text_ok else "SKIP", "正文页数", "未定位到附录起始页，请人工确认正文是否超限")

    sizes = pdftools.pdf_info_pages(pdf, pages)
    odd = re.findall(r"Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+)", sizes)
    bad = [p for p, w, h in odd if abs(float(w) - A4_W) > TOL or abs(float(h) - A4_H) > TOL]
    check("PASS" if not bad else "FAIL", "页面尺寸",
          "全部 A4 竖向" if not bad else f"第 {bad} 页尺寸异常（横向或改过页面大小）")

    joined = "\n".join(texts)
    has_ai = bool(re.search(r"AI\s*工具使用声明", joined))
    check(("PASS" if has_ai else "FAIL") if text_ok else "SKIP", "AI 工具使用声明",
          "已找到声明标题" if has_ai else "缺声明（规定：无论是否使用 AI 都要在参考文献之前声明）")
    if has_ai:
        used = bool(re.search(r"使用了AI工具|使用了\s*AI\s*工具", joined))
        none_used = bool(re.search(r"未使用任何AI工具|未使用任何\s*AI\s*工具", joined))
        detail = f"声明措辞：使用了AI={used}，未使用={none_used}"
        check("PASS" if (used ^ none_used) else "WARN", "声明二选一",
              detail + ("；声明使用 AI 时支撑材料必须含《AI工具使用详情.pdf》" if used else ""))

    meta = {k: v.strip() for k, v in re.findall(r"^(Author|Title|Subject|Keywords|Creator|Producer):\s*(.*)$", info, re.M)}
    leak = {k: v for k, v in meta.items() if k in ("Author", "Title", "Subject", "Keywords") and v}
    check("PASS" if not leak else "FAIL", "PDF 元数据",
          "无作者/标题等身份信息" if not leak else f"元数据含身份信息：{leak}（需用 pdfwrite 或脚本清空后重编译）")

    body = ["# 国赛论文格式自检", "", f"- 文件：`{pdf}`", f"- 模式：{args.mode}", "",
            "| 检查项 | 结论 | 说明 |", "|---|---|---|", *lines, "",
            f"**结论：{'全部通过' if fails == 0 else str(fails) + ' 项未通过'}**", ""]
    report = "\n".join(body)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
    print(report)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
