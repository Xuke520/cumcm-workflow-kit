#!/usr/bin/env python3
"""图：单位拣货工时估计的数据依据——需求件数与实际工时的散点及 OLS 拟合线。

数据来源：02_数据/派生/clean_daily.csv；回归系数取自 02_数据/派生/derived_params.json。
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

MARK = {"W1": "o", "W2": "s", "W3": "^"}
LS = {"W1": "-", "W2": "--", "W3": "-."}
COLORS = {"W1": "#2b6cb0", "W2": "#c05621", "W3": "#2f855a"}


def main() -> None:
    F.setup()
    df = pd.read_csv(F.data_dir() / "clean_daily.csv", dtype={"date": str})
    params = json.loads((F.data_dir() / "derived_params.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(F.WIDE_W, F.WIDE_H))
    for w in ["W1", "W2", "W3"]:
        sub = df[df["warehouse_id"] == w]
        reg = params["regression"][w]
        ax.scatter(sub["demand_units"], sub["labor_hours"], s=14, marker=MARK[w],
                   facecolor=COLORS[w], edgecolor="none", alpha=0.7,
                   label="%s：n=%d，$R^2$=%.3f" % (w, reg["n_obs"], reg["r2"]))
        xs = np.linspace(float(sub["demand_units"].min()), float(sub["demand_units"].max()), 50)
        ax.plot(xs, reg["alpha_person_hours"] + reg["beta_person_hours_per_unit"] * xs,
                color=COLORS[w], lw=1.5, ls=LS[w])
        ax.annotate("beta=%.4f" % reg["beta_person_hours_per_unit"],
                    xy=(float(sub["demand_units"].max()),
                        reg["alpha_person_hours"] + reg["beta_person_hours_per_unit"]
                        * float(sub["demand_units"].max())),
                    xytext=(-8, -14), textcoords="offset points", ha="right",
                    fontsize=8.5, color=COLORS[w],
                    bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.9))
    ax.set_xlabel("需求件数（件）")
    ax.set_ylabel("实际拣货工时（人时）")
    ax.legend(loc="upper left")
    fig.tight_layout()
    F.save(fig, "fig_q2_01")


if __name__ == "__main__":
    main()
