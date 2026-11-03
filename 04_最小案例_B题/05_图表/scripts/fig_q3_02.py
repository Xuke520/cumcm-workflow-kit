#!/usr/bin/env python3
"""图：问题 3 的场景成本分布与三种方案的样本外对比。

数据来源：04_代码/results/q3_plan.csv（逐场景成本）、q3_holdout_eval.json。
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


def main() -> None:
    F.setup()
    plan = pd.read_csv(F.results_dir() / "q3_plan.csv")
    ev = json.loads((F.results_dir() / "q3_holdout_eval.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(F.results_dir().parent))          # 复用 config 里的题给参数
    import config as C
    per_sc = plan.groupby("scenario")[["warehouse_id","ship_units","trips","shortage_units","end_stock_units","manshift"]].apply(
        lambda g: sum(C.C_TRANSPORT[r.warehouse_id] * r.ship_units
                      + C.TRIP_FIXED * r.trips + C.PENALTY[r.warehouse_id] * r.shortage_units
                      + C.HOLDING[r.warehouse_id] * r.end_stock_units
                      + C.WAGE[r.warehouse_id] * C.SHIFT_HOURS * r.manshift for r in g.itertuples()))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(F.WIDE_W, F.WIDE_H))
    names = ["随机规划方案", "均值确定性方案", "按比例平均分运"]
    shares = [ev["random_plan"]["unmet_share"], ev["mean_plan"]["unmet_share"],
              ev["naive_split"]["unmet_share"]]
    bars = ax2.bar([0, 1], shares[:2], width=0.55, color=["#2b6cb0", "#805ad5"])
    for i, v in enumerate(shares[:2]):
        ax2.text(i, v + 0.002, "%.4f（%.2f%%）" % (v, 100 * v), ha="center", fontsize=8.5)
    ax2.set_xticks([0, 1])
    ax2.set_xticklabels(names[:2])
    ax2.set_ylabel("样本外缺货件数占比")
    ax2.set_ylim(0, max(shares[:2]) * 1.25)
    ax2.annotate("平均分运基准缺货占比 %.4f（成本口径不同，仅列为参考线）" % shares[2],
                 xy=(0.02, 0.90), xycoords="axes fraction", fontsize=8.5)
    ax2.grid(axis="x", visible=False)

    ax1.boxplot([per_sc.values], widths=0.45, patch_artist=True,
                boxprops=dict(facecolor="#dce6f2"), medianprops=dict(color="#c05621", lw=1.4))
    ax1.scatter(np.random.RandomState(0).normal(1, 0.055, len(per_sc)), per_sc.values,
                s=16, color="#2b6cb0", alpha=0.8, zorder=3)
    ax1.set_xticks([1])
    ax1.set_xticklabels(["12 个需求场景"])
    ax1.set_ylabel("场景内 7 天二阶段成本（元）")
    ax1.set_title("")
    fig.tight_layout()
    F.save(fig, "fig_q3_02")


if __name__ == "__main__":
    main()
