#!/usr/bin/env python3
"""图：问题 1 的单日调运结果——各仓到货/缺货构成与成本分项。

数据来源：04_代码/results/q1_summary.json、q1_plan.csv。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402

WH = ["W1", "W2", "W3"]


def main() -> None:
    F.setup()
    s = json.loads((F.results_dir() / "q1_summary.json").read_text(encoding="utf-8"))
    plan = pd.read_csv(F.results_dir() / "q1_plan.csv")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(F.WIDE_W, F.WIDE_H),
                                   gridspec_kw={"width_ratios": [1.15, 1.0]})
    ship = [s["shipped_units"][w] for w in WH]
    unmet = [s["unmet_units"][w] for w in WH]
    demand = [s["params"]["demand"][w] for w in WH]
    xs = np.arange(len(WH))
    ax1.bar(xs, ship, width=0.62, color="#2b6cb0", label="到货件数")
    ax1.bar(xs, unmet, width=0.62, bottom=ship, color="#c05621", alpha=0.85, label="缺货件数")
    for i, (a, b, d) in enumerate(zip(ship, unmet, demand)):
        ax1.text(i, a / 2.0, "%.0f" % a, ha="center", va="center", color="white", fontsize=8.5)
        if b > 1:
            ax1.text(i, a + b / 2.0, "%.0f" % b, ha="center", va="center", color="white", fontsize=8.5)
        ax1.text(i, a + b + 30, "需求 %.1f" % d, ha="center", va="bottom", fontsize=8.5,
                   color="#22303f", bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.9))
    ax1.set_xticks(xs)
    ax1.set_xticklabels(WH)
    ax1.set_ylabel("件数（件）")
    ax1.set_xlabel("前置仓")
    ax1.set_ylim(0, max(demand) * 1.30)
    ax1.legend(loc="upper right", framealpha=0.95)

    keys = ["cost_transport_yuan", "cost_trip_fixed_yuan", "cost_shortage_yuan"]
    labels = ["运输变动成本", "发车固定成本", "缺货损失"]
    vals = [s[k] for k in keys]
    ax2.barh(range(len(vals))[::-1], vals, color=["#2f855a", "#805ad5", "#c05621"], height=0.6)
    for i, v in zip(range(len(vals))[::-1], vals):
        ax2.text(v + 40, i, "%.1f 元（%.1f%%）" % (v, 100 * v / s["cost_total_yuan"]),
                 va="center", fontsize=8.5)
    ax2.set_yticks(range(len(vals))[::-1])
    ax2.set_yticklabels(labels)
    ax2.set_xlim(0, max(vals) * 1.42)
    ax2.set_xlabel("成本（元）")
    ax2.grid(axis="y", visible=False)
    fig.tight_layout()
    F.save(fig, "fig_q1_01")


if __name__ == "__main__":
    main()
