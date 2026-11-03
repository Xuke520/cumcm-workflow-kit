#!/usr/bin/env python3
"""图：问题 3 的 7 天规划轨迹——各仓期望日发运量与期望期末库存。

数据来源：04_代码/results/q3_plan.csv（按场景取均值）、q3_summary.json。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402

WH = ["W1", "W2", "W3"]
COLORS = {"W1": "#2b6cb0", "W2": "#c05621", "W3": "#2f855a"}
LS = {"W1": "-", "W2": "--", "W3": "-."}


def main() -> None:
    F.setup()
    plan = pd.read_csv(F.results_dir() / "q3_plan.csv")
    s = json.loads((F.results_dir() / "q3_summary.json").read_text(encoding="utf-8"))
    g = plan.groupby("day")[["ship_units", "end_stock_units", "shortage_units",
                             "demand_units"]].mean()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(F.SMALL_W, F.SMALL_H * 1.28), sharex=True)
    for w in WH:
        sub = plan[plan["warehouse_id"] == w].groupby("day")[["ship_units", "demand_units"]].mean()
        ax1.plot(sub.index, sub["demand_units"], marker="o", ms=3.2, color=COLORS[w],
                 ls=":", lw=1.0, label="%s 期望需求" % w)
        ax1.plot(sub.index, sub["ship_units"], marker="s", ms=3.2, color=COLORS[w],
                 ls=LS[w], lw=1.4, label="%s 期望发运" % w)
    ax1.set_ylabel("件数（件/日）")
    ax1.set_ylim(0, float(plan["demand_units"].max()) * 1.45)
    ax1.legend(loc="upper left", ncol=3, fontsize=8.0, framealpha=0.95)
    for w in WH:
        sub = plan[plan["warehouse_id"] == w].groupby("day")["end_stock_units"].mean()
        ax2.plot(sub.index, sub.values, marker=MARKER[w] if w in MARKER else "o", ms=3.4,
                 color=COLORS[w], ls=LS[w], lw=1.4, label="%s 期望期末库存" % w)
        ax2.axhline(s["safety_stock_units"][w], color=COLORS[w], lw=0.7, alpha=0.4, ls=":")
    ax2.set_xlabel("规划期日序（第 6、7 日为周末）")
    ax2.set_ylabel("期末库存（件）")
    ax2.set_ylim(0, float(plan["end_stock_units"].max()) * 1.5)
    ax2.legend(loc="upper left", ncol=3, fontsize=8.0, framealpha=0.95)
    ax2.set_xticks(list(g.index))
    fig.tight_layout()
    F.save(fig, "fig_q3_01")


MARKER = {"W1": "o", "W2": "s", "W3": "^"}

if __name__ == "__main__":
    main()
