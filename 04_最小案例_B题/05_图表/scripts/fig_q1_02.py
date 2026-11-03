#!/usr/bin/env python3
"""图：中心仓日运力对总成本与缺货量的影响（由 sensitivity_q1.csv 的运力扫描点绘制）。

数据来源：04_代码/results/sensitivity_q1.csv（参数=中心仓日运力）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402


def main() -> None:
    F.setup()
    df = pd.read_csv(F.results_dir() / "sensitivity_q1.csv")
    df = df[df["参数"] == "中心仓日运力"].sort_values("值_件")
    fig, ax1 = plt.subplots(figsize=(F.SMALL_W, F.SMALL_H))
    ax1.plot(df["值_件"], df["总成本_元"], "o-", color="#2b6cb0", lw=1.5, ms=4.5, label="总成本")
    ax1.set_xlabel("中心仓日运力（件/日）")
    ax1.set_ylabel("总成本（元）", color="#2b6cb0")
    ax1.tick_params(axis="y", labelcolor="#2b6cb0")
    ax1.set_ylim(float(df["总成本_元"].min()) * 0.94, float(df["总成本_元"].max()) * 1.12)
    ax2 = ax1.twinx()
    ax2.bar(df["值_件"], df["缺货合计_件"], width=60, color="#c05621", alpha=0.45, label="缺货合计")
    ax2.set_ylabel("缺货件数（件）", color="#c05621")
    ax2.tick_params(axis="y", labelcolor="#c05621")
    ax2.set_ylim(0, float(df["缺货合计_件"].max()) * 2.3)
    ax2.grid(False)
    for x, y in zip(df["值_件"], df["总成本_元"]):
        ax1.annotate("%.0f" % y, xy=(x, y), xytext=(0, 7), textcoords="offset points",
                     ha="center", fontsize=8.5, color="#2b6cb0",
                     bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.85))
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="lower left")
    fig.tight_layout()
    F.save(fig, "fig_q1_02")


if __name__ == "__main__":
    main()
