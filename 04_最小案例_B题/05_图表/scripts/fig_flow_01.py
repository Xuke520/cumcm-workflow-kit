#!/usr/bin/env python3
"""结构图：三问之间的数据流与求解顺序（跨问联动的图形化核对）。

与 01_赛题/题意翻译表.md 的 Mermaid 联动图内容一致，此处用于论文正文。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402


def main() -> None:
    F.setup()
    fig, ax = F.canvas((F.SMALL_W, F.SMALL_H * 1.25))
    F.draw_box(ax, 0.04, 0.86, 0.42, 0.11, "附件 90 x 3 面板\n工作日(不含高温) P95\nbeta 回归", fc="#e8eef7")
    F.draw_box(ax, 0.54, 0.86, 0.42, 0.11, "问题 1  MILP\n运力 3000 件/日\n最小 运输+发车+缺货", fc="#dce6f2")
    F.draw_arrow(ax, 0.46, 0.915, 0.54, 0.915, "d_i", fs=8.5)

    F.draw_box(ax, 0.54, 0.66, 0.42, 0.11, "到货量 a_i\n= 各班次发运之和", fc="#fdf1e3")
    F.draw_arrow(ax, 0.75, 0.86, 0.75, 0.77)

    F.draw_box(ax, 0.04, 0.66, 0.42, 0.11, "问题 2  班次排班\n累计履约 0.30/0.65/1.0\n最小 人工+延期", fc="#dce6f2")
    F.draw_arrow(ax, 0.54, 0.715, 0.46, 0.715, "a_i", fs=8.5)
    F.draw_arrow(ax, 0.25, 0.86, 0.25, 0.77, "beta -> 产能", fs=8.5)

    F.draw_box(ax, 0.04, 0.44, 0.92, 0.12,
               "问题 3  两阶段随机规划：一阶段安全库存 S（跨场景共享）\n二阶段 每日 x / y / p / m / u / 库存平衡 B_t", fc="#dce6f2")
    F.draw_arrow(ax, 0.75, 0.66, 0.75, 0.56, "日级聚合的运力与发车结构", fs=8.5)
    F.draw_arrow(ax, 0.25, 0.66, 0.25, 0.56, "人·班产能口径", fs=8.5)

    F.draw_box(ax, 0.04, 0.24, 0.42, 0.12, "样本外评估\n留出 30 个日期\n滚动追随问题", fc="#e8f5ee")
    F.draw_box(ax, 0.54, 0.24, 0.42, 0.12, "基准对照\n均值方案 / 平均分运\n间隙与稳定性", fc="#e8f5ee")
    F.draw_arrow(ax, 0.30, 0.44, 0.25, 0.36)
    F.draw_arrow(ax, 0.70, 0.44, 0.75, 0.36)

    F.draw_box(ax, 0.18, 0.05, 0.64, 0.11, "结论：运力硬约束下的分配优先级与库存缓冲", fc="#e8f2fa")
    F.draw_arrow(ax, 0.25, 0.24, 0.36, 0.16)
    F.draw_arrow(ax, 0.75, 0.24, 0.64, 0.16)
    F.save(fig, "fig_flow_01")


if __name__ == "__main__":
    main()
