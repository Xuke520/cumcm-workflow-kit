#!/usr/bin/env python3
"""为 cumcm-workflow 创建国赛参赛项目骨架。

只创建缺失的目录与模板文件，已存在的内容一律保留、不覆盖。
可选 --template 指向本包的 03_模板与工具/latex，把排版模板复制进 07_排版。

用法:
  python init_project.py --project <项目目录> [--year 2026] [--problem B]
                         [--template ../../03_模板与工具/latex]
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

DIRS = [
    "阶段台账",
    "00_准备",
    "01_赛题/题目原文",
    "01_赛题/附件",
    "02_数据/原始",
    "02_数据/派生",
    "03_建模",
    "04_代码/common",
    "04_代码/results",
    "05_图表/scripts",
    "05_图表/pdf",
    "05_图表/核验",
    "06_论文",
    "07_排版/figures",
    "07_排版/sections",
    "08_审计",
    "09_交付",
]

FILES = {
    "竞赛配置.md": """# 竞赛配置

- 竞赛名称：全国大学生数学建模竞赛（高教社杯 CUMCM，本科）
- 年份：{YEAR}
- 题号：{PROBLEM}
- 排版引擎：LaTeX（xelatex）/ Typst 备选
- 电子版与纸质版：两者都要（电子版首页必须是摘要页，不含承诺书与编号页）
- 页数预算：正文 ≤ 30 页，附录不限
- 算力条件：<本地 CPU / 本地 GPU / 需远端>
- 备注：

## 不可变源材料

- `01_赛题/题目原文/`：题面原文，只读。
- `01_赛题/附件/`：附件原始数据，只读，清洗结果另存 `02_数据/派生/`。

## 规则口径

- 格式与提交要求见 `02_技能清单/skills/cumcm-problem-guide/references/rules-2026.md`。
- 本包只服务本科国赛；若题面属于华为杯等研究生赛，停止使用本流程。
""",
    "00_准备/环境自检.md": """# G0 环境自检

| 项目 | 命令 | 结果 | 结论 |
|---|---|---|---|
| Python | `python -V` | | |
| 关键包 | `pip list` | | |
| XeLaTeX | `xelatex --version` | | |
| 模板试编译 | `xelatex main.tex` ×2 | 页数 / 体积 | |
| 电子版开关 | `\\printcopyfalse` 后首页 | | |
""",
    "00_准备/提交须知.md": """# 提交须知（赛前确认一次）

- [ ] 本赛区是否要求纸质版，由谁打印装订
- [ ] 交卷平台/客户端、是否仅限 Windows、队长账号是否已激活
- [ ] 论文与支撑材料的命名规则（是否由系统自动命名）
- [ ] 截止时间与开放时段、是否需要校验码
- [ ] 体积上限复核：论文 ≤ 20 MB 未压缩；支撑材料 RAR/ZIP ≤ 20 MB

以上任一项无法确认时，标注"待确认"并在赛前向本校负责人核实，不要凭往年经验写死。
""",
    "00_准备/分工与时间轴.md": """# 分工与时间轴

| 角色 | 负责成员 | 主产出 | 轮休时段 |
|---|---|---|---|
| 建模 | | 建模报告、假设依据、约束对照 | |
| 编程 | | 可复现代码、结果表、灵敏度 | |
| 写作 | | 摘要与正文、图表编排、格式与匿名合规 | |

里程碑按 `cumcm-problem-guide/references/timeline-74h.md` 排定，最后 6 小时不开新模型。
""",
    "08_审计/AI使用记录.md": """# AI 工具使用记录（实时登记，不事后补写）

| 时间 | 工具与版本/型号 | 用途环节 | 提示方式 | 是否采纳 | 人工核验方式 | 对应论文位置 |
|---|---|---|---|---|---|---|
| | | | | | | |

## 结论

- 论文中 AI 工具使用声明（参考文献之前）：□ 未使用　□ 使用（用途：　　　）
- 支撑材料内是否已生成 `AI工具使用详情.pdf`：□ 是　□ 否（未使用则不需要）
- 三处一致性核对（本表 / 论文声明 / 详情 PDF）：□ 通过　□ 待改
""",
    "09_交付/交付登记.md": """# 交付登记

| 文件 | 页数 | 体积 | SHA-256 | 生成时间 | 备注 |
|---|---|---|---|---|---|
| 论文.pdf | | | | | 电子版，首页为摘要页 |
| 论文_纸质版.pdf | | | | | 含承诺书与编号页 |
| 支撑材料.zip | | | | | ≤ 20 MB |
""",
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="创建国赛参赛项目骨架")
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--year", default="待确认")
    ap.add_argument("--problem", default="待确认")
    ap.add_argument("--template", type=Path, help="把 LaTeX 模板复制进 07_排版")
    args = ap.parse_args()

    root = args.project
    root.mkdir(parents=True, exist_ok=True)
    made = 0
    for rel in DIRS:
        d = root / rel
        if not d.exists():
            d.mkdir(parents=True)
            made += 1

    for rel, body in FILES.items():
        f = root / rel
        if f.exists():
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body.replace("{YEAR}", str(args.year)).replace("{PROBLEM}", str(args.problem)),
                     encoding="utf-8")
        made += 1

    note = ""
    if args.template:
        src = args.template
        dst = root / "07_排版"
        if not (src / "main.tex").exists():
            print(f"错误：模板目录不完整，缺 main.tex：{src}")
            return 2
        for item in ("main.tex", "references.tex"):
            if not (dst / item).exists():
                shutil.copy2(src / item, dst / item)
                made += 1
        for sub in ("sections", "figures"):
            s = src / sub
            if s.exists():
                for f in sorted(s.glob("*.tex" if sub == "sections" else "*")):
                    t = dst / sub / f.name
                    if not t.exists():
                        t.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(f, t)
                        made += 1
        note = f"，模板来自 {src}"

    print(f"OK: 项目骨架已就绪 {root}（新建 {made} 项{note}）")
    print("下一步：python stage_gate.py init --project", root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
