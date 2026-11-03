#!/usr/bin/env python3
"""图：问题 2 的班次排班结果——各班次完成件数、在岗人数与累计履约要求。

数据来源：04_代码/results/q2_plan.csv、q2_summary.json。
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
COLORS = {"W1": "#2b6cb0", "W2": "#c05621", "W3": "#2f855a"}
MARK = {"W1": "o", "W2": "s", "W3": "^"}


def main() -> None:
    F.setup()
    plan = pd.read_csv(F.results_dir() / "q2_plan.csv")
    s = json.loads((F.results_dir() / "q2_summary.json").read_text(encoding="utf-8"))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(F.WIDE_W, F.WIDE_H))
    xs = np.arange(len(WH))
    w = 0.26
    for i, k in enumerate([1, 2, 3]):
        vals = [float(plan[(plan["shift"] == k) & (plan["warehouse_id"] == x)]["picked_units"].iloc[0])
                for x in WH]
        ax1.bar(xs + (i - 1) * w, vals, width=w, color=[COLORS[x] for x in WH],
                alpha=[0.55, 0.78, 1.0][i], edgecolor="none",
                label="班次 %d（%s）" % (k, ["06:00-10:00", "10:00-14:00", "14:00-18:00"][k - 1]))
        for xx, v in zip(xs + (i - 1) * w, vals):
            ax1.text(xx, v + 8, "%d" % int(round(v)), ha="center", fontsize=8.5)
    ax1.set_xticks(xs)
    ax1.set_xticklabels(WH)
    ax1.set_xlabel("前置仓")
    ax1.set_ylabel("该班次拣货完成件数（件）")
    ax1.set_ylim(0, max(plan["picked_units"]) * 1.22)
    ax1.legend(loc="upper left")

    for x in WH:
        sub = plan[plan["warehouse_id"] == x].sort_values("shift")
        cum = sub["picked_units"].cumsum()
        ax2.plot(sub["shift"], cum.values, marker=MARK[x], color=COLORS[x], lw=1.5,
                 ms=4.5, label="%s 累计完成" % x)
        req = [r * s["arrivals_units_from_q1"][x] for r in s["deadline_ratio_used"]]
        ax2.plot(sub["shift"], req, ls="--", color=COLORS[x], alpha=0.55, lw=1.0, ms=4)
    ax2.set_xticks([1, 2, 3])
    ax2.set_xlabel("班次")
    ax2.set_ylabel("累计拣货件数（件）")
    ax2.annotate("虚线 = 累计履约要求", xy=(0.98, 0.03), xycoords="axes fraction", ha="right",
                 fontsize=8.5, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.9))
    ax2.legend(loc="upper left")
    fig.tight_layout()
    F.save(fig, "fig_q2_02")


if __name__ == "__main__":
    main()
