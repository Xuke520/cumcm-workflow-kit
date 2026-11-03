#!/usr/bin/env python3
"""图：问题 1 关键参数的龙卷风图（±20% 扰动引起总成本变化的幅度排序）。

数据来源：04_代码/results/sensitivity_q1.csv（基准值取 倍率=1.0 或运力 3000 的点）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402


def main() -> None:
    F.setup()
    df = pd.read_csv(F.results_dir() / "sensitivity_q1.csv")
    base = json.loads((F.results_dir() / "q1_summary.json").read_text(encoding="utf-8"))["cost_total_yuan"]
    rows = []
    for name, grp in df[df["倍率"] != 1.0].groupby("参数"):
        lo_g = grp[grp["倍率"] < 1.0]
        hi_g = grp[grp["倍率"] > 1.0]
        if len(lo_g) == 0 or len(hi_g) == 0:
            continue
        lo_row = lo_g.loc[lo_g["倍率"].idxmin()]
        hi_row = hi_g.loc[hi_g["倍率"].idxmax()]
        rows.append({"参数": name, "低值": float(lo_row["总成本_元"]),
                     "高值": float(hi_row["总成本_元"]),
                     "低端倍率": float(lo_row["倍率"]), "高端倍率": float(hi_row["倍率"])})
    t = pd.DataFrame(rows)
    t["幅度"] = (t["高值"] - t["低值"]).abs()
    t = t.sort_values("幅度", ascending=False)
    fig, ax = plt.subplots(figsize=(F.SMALL_W, F.SMALL_H * 1.2))
    ys = range(len(t))
    for y, r in zip(ys, t.itertuples()):
        ax.plot([r.低值 - base, r.高值 - base], [y, y], color="#22303f", lw=1.6)
        ax.plot([r.低值 - base, r.高值 - base], [y, y], "|", color="#c05621", ms=9, mew=1.6)
        ax.plot(base - base, y, "o", color="#2b6cb0", ms=4)
        ax.annotate("%+.0f / %+.0f" % (r.低值 - base, r.高值 - base),
                    xy=(max(r.低值 - base, r.高值 - base), y), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=8.5,
                    bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.9))
    ax.set_yticks(list(ys))
    ax.set_yticklabels(t["参数"])
    ax.axvline(0, color="#8895a7", lw=0.8, ls=":")
    ax.set_xlabel("相对基准总成本 %.2f 元的变化（元）" % base)
    dmin = float((t["低值"] - base).min())
    dmax = float((t["高值"] - base).max())
    allv = [float((t["低值"] - base).min()), float((t["低值"] - base).max()),
            float((t["高值"] - base).min()), float((t["高值"] - base).max())]
    ax.set_xlim(min(allv) - abs(min(allv)) * 0.20 - 260, max(allv) + abs(max(allv)) * 0.30 + 980)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    F.save(fig, "fig_sens_01")


if __name__ == "__main__":
    main()
