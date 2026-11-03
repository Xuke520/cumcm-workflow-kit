#!/usr/bin/env python3
"""结构图：技术路线（题面 -> 数据 -> 三问模型 -> 校验 -> 结论）。

非数据图：内容取自 03_建模/建模报告.md 的逻辑链，用 matplotlib 自绘（环境无 drawio 命令行工具）。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402

ROW1, ROW2, ROW3, ROW5 = 0.82, 0.55, 0.28, 0.04
H1, H2, H3, H5 = 0.15, 0.20, 0.16, 0.13


def main() -> None:
    F.setup()
    fig, ax = F.canvas((F.WIDE_W, F.WIDE_H))
    F.draw_box(ax, 0.02, ROW1, 0.26, H1, "题面与附件\n参数 (P1)-(P11)\ndemand_daily.csv", fc="#e8eef7")
    F.draw_box(ax, 0.36, ROW1, 0.28, H1, "数据审计与清洗\n规则 R0-R6\n口径冻结", fc="#e8f5ee")
    F.draw_box(ax, 0.72, ROW1, 0.26, H1, "冻结参数\n设计日需求 P95\n单位工时 beta", fc="#fdf1e3")
    F.draw_arrow(ax, 0.29, ROW1 + H1 / 2, 0.36, ROW1 + H1 / 2)
    F.draw_arrow(ax, 0.65, ROW1 + H1 / 2, 0.72, ROW1 + H1 / 2)

    F.draw_box(ax, 0.02, ROW2, 0.30, H2, "问题 1 单日调运\nMILP：x, y, u\n式(5-1)-(5-5)\n输出各仓到货量")
    F.draw_box(ax, 0.35, ROW2, 0.30, H2, "问题 2 班次排班\nMILP：q, n, v\n式(6-1)-(6-4)\n输入 Q1 到货量")
    F.draw_box(ax, 0.68, ROW2, 0.30, H2, "问题 3 两阶段随机规划\nSAA：12 场景 x 7 天\n式(7-1)-(7-8)\n复用 Q1/Q2 结构")
    for xc in (0.17, 0.50, 0.83):
        F.draw_arrow(ax, xc, ROW1, xc, ROW2 + H2)
    F.draw_arrow(ax, 0.32, ROW2 + H2 / 2, 0.35, ROW2 + H2 / 2, "到货 a", fs=8.5)
    F.draw_arrow(ax, 0.65, ROW2 + H2 / 2, 0.68, ROW2 + H2 / 2, "人·班", fs=8.5)

    F.draw_box(ax, 0.02, ROW3, 0.46, H3, "机器校验 check.py\n逐约束违反量、目标重算\n退化与极端检验", fc="#f3e8f7")
    F.draw_box(ax, 0.52, ROW3, 0.46, H3, "灵敏度 sensitivity.py\n±10%/±20%、场景数、5 个种子\n分布窗口、整数化、时间预算", fc="#f3e8f7")
    F.draw_arrow(ax, 0.17, ROW2, 0.17, ROW3 + H3)
    F.draw_arrow(ax, 0.50, ROW2, 0.70, ROW3 + H3)
    F.draw_arrow(ax, 0.83, ROW2, 0.83, ROW3 + H3)

    F.draw_box(ax, 0.14, ROW5, 0.72, H5, "论文与交付：结果登记 -> 图表 -> 正文数值 -> 排版 ->\n格式与匿名审计 -> 提交物", fc="#e8f2fa")
    F.draw_arrow(ax, 0.25, ROW3, 0.36, ROW5 + H5)
    F.draw_arrow(ax, 0.75, ROW3, 0.64, ROW5 + H5)
    F.save(fig, "fig_roadmap_01")


if __name__ == "__main__":
    main()
