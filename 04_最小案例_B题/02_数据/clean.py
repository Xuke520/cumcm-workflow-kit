#!/usr/bin/env python3
"""示例 B 题的数据审计与清洗：原始附件 -> 派生数据集 + 冻结参数字典。

输入（只读，不修改）：
    02_数据/原始/demand_daily.csv
输出：
    02_数据/派生/clean_daily.csv      清洗后的日度面板（90 天 x 3 仓）
    02_数据/派生/derived_params.json  冻结参数（后续所有代码只从这里取数）
    02_数据/清洗日志.md               本次运行的规则化清洗记录（每次运行自动重写）

运行：
    python 02_数据/clean.py
依赖：numpy, scipy, pandas（版本见 04_代码/requirements.lock.txt）；全流程无随机数，结果确定。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "02_数据" / "原始" / "demand_daily.csv"
DERIVED = ROOT / "02_数据" / "派生"
OUT_PANEL = DERIVED / "clean_daily.csv"
OUT_PARAMS = DERIVED / "derived_params.json"
OUT_LOG = ROOT / "02_数据" / "清洗日志.md"

# 题面 (P5)：在库容量上限，同时构成"单仓单日需求"的物理上界
CAPACITY = {"W1": 1500.0, "W2": 1800.0, "W3": 1200.0}
TRUCK_TRIPS_RANGE = (1, 4)   # 附件观测到的合理区间（车次列不进入优化模型，仅作审计）
HOLDOUT_DATES = 30           # 留出期长度（按日期整段划入）
FIT_WINDOW_DATES = 30        # 场景分布拟合窗口：留出期之前的 30 个日期
PERCENTILE_METHOD = "numpy.percentile(linear)"
WAREHOUSES = ["W1", "W2", "W3"]


def md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |",
             "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in r.tolist()) + " |")
    return "\n".join(lines)


def ols(y: np.ndarray, x: np.ndarray):
    """简单 OLS：y = a + b x，返回 (a, b, r2, b 的 95% 置信区间, n)。"""
    n = len(x)
    xm, ym = float(x.mean()), float(y.mean())
    sxx = float(((x - xm) ** 2).sum())
    sxy = float(((x - xm) * (y - ym)).sum())
    b = sxy / sxx
    a = ym - b * xm
    resid = y - (a + b * x)
    ss_res = float((resid ** 2).sum())
    ss_tot = float(((y - ym) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    se_b = float(np.sqrt(ss_res / (n - 2) / sxx))
    tcrit = float(stats.t.ppf(0.975, n - 2))
    return a, b, r2, (b - tcrit * se_b, b + tcrit * se_b), n


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    DERIVED.mkdir(parents=True, exist_ok=True)

    steps = []      # 每步前后规模
    actions = []    # 规则化动作清单
    raw_sha = hashlib.sha256(RAW.read_bytes()).hexdigest()

    df = pd.read_csv(RAW, dtype={"date": str, "warehouse_id": str})
    n0 = len(df)
    steps.append({"步骤": "读入附件", "规则": "无", "影响行数": 0,
                  "处理后规模": "%d 行 x %d 列" % (n0, df.shape[1])})

    # ---- R0 日期格式统一 ----
    slash = df["date"].str.contains("/", regex=False)
    df.loc[slash, "date"] = df.loc[slash, "date"].str.replace("/", "-", regex=False)
    parsed = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    assert parsed.isna().sum() == 0, "存在无法解析的日期"
    df["date"] = parsed.dt.strftime("%Y-%m-%d")
    actions.append({"规则": "R0", "处理说明": "日期分隔符由 / 统一为 -（其余已符合 ISO）",
                    "影响行数": int(slash.sum())})
    steps.append({"步骤": "R0 日期格式", "规则": "非 ISO 分隔符归一",
                  "影响行数": int(slash.sum()), "处理后规模": "%d 行" % len(df)})

    # ---- R1 完全重复行去重 ----
    dup_all = df[df.duplicated(keep=False)].sort_values(["date", "warehouse_id"])
    dup_mask = df.duplicated(keep="first")
    df = df.loc[~dup_mask].reset_index(drop=True)
    actions.append({"规则": "R1",
                    "处理说明": "整行完全重复者保留第一条（依据：同一 date+warehouse 只应有一条日度记录）",
                    "影响行数": int(dup_mask.sum())})
    steps.append({"步骤": "R1 去重", "规则": "drop_duplicates(keep=first)",
                  "影响行数": int(dup_mask.sum()), "处理后规模": "%d 行" % len(df)})
    key_dup = int(df.duplicated(subset=["date", "warehouse_id"]).sum())
    per_date = df.groupby("date")["warehouse_id"].size()
    panel_complete = bool((per_date == 3).all())

    # ---- R2 数值强制转换 ----
    for c in ["demand_units", "labor_hours", "truck_trips", "is_holiday", "high_temp_flag"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    miss_demand0 = int(df["demand_units"].isna().sum())
    miss_labor0 = int(df["labor_hours"].isna().sum())
    actions.append({"规则": "R2", "处理说明": "文本转数值，无法解析者记为缺失（留待 R5/R6 按规则填补）",
                    "影响行数": miss_demand0 + miss_labor0})

    # ---- R3 物理范围判定：demand_units 必须落在 [0, K_i]（依据题面 P5）----
    cap = df["warehouse_id"].map(CAPACITY)
    neg_mask = df["demand_units"].notna() & (df["demand_units"] < 0)
    high_mask = df["demand_units"].notna() & (df["demand_units"] > cap)
    out_of_range = neg_mask | high_mask
    oor_detail = df.loc[out_of_range, ["date", "warehouse_id", "demand_units"]].copy()
    n_neg = int(neg_mask.sum())
    n_high = int(high_mask.sum())
    df.loc[out_of_range, "demand_units"] = np.nan
    actions.append({"规则": "R3",
                    "处理说明": "demand_units 越界：负值 %d 处（符号录入错误）、超过仓容上限 %d 处（量级错误），"
                               "置为缺失后按 R5 填补" % (n_neg, n_high),
                    "影响行数": int(out_of_range.sum())})
    steps.append({"步骤": "R3 范围校验", "规则": "0 <= demand_units <= K_i（题面 P5）",
                  "影响行数": int(out_of_range.sum()), "处理后规模": "%d 行" % len(df)})

    # ---- R4 车次越界 ----
    trips_bad = df["truck_trips"].notna() & (
        (df["truck_trips"] < TRUCK_TRIPS_RANGE[0]) | (df["truck_trips"] > TRUCK_TRIPS_RANGE[1]))
    trips_fix = df.loc[trips_bad, ["date", "warehouse_id", "truck_trips"]].copy()
    trips_median = df.loc[~trips_bad].groupby("warehouse_id")["truck_trips"].median()
    df.loc[trips_bad, "truck_trips"] = df.loc[trips_bad, "warehouse_id"].map(trips_median)
    actions.append({"规则": "R4",
                    "处理说明": "truck_trips 超出附件合理区间 [1,4]，以同仓中位数替代（该列不进入模型，仅审计留痕）",
                    "影响行数": int(trips_bad.sum())})

    # ---- 派生列 ----
    df["day_type"] = np.where(df["is_holiday"] == 1, "holiday", "weekday")

    # ---- R5 demand_units 缺失填补：同仓 x 同日期类型的干净均值 ----
    need_demand = df["demand_units"].isna()
    group_mean = df.loc[~need_demand].groupby(["warehouse_id", "day_type"])["demand_units"].mean()
    keys = list(zip(df.loc[need_demand, "warehouse_id"], df.loc[need_demand, "day_type"]))
    df.loc[need_demand, "demand_units"] = [int(round(float(group_mean[k]))) for k in keys]
    actions.append({"规则": "R5",
                    "处理说明": "demand_units 缺失以同仓同日期类型（weekday/holiday）的均值取整填补",
                    "影响行数": int(need_demand.sum())})
    steps.append({"步骤": "R5 需求缺失填补", "规则": "同仓 x 同日期类型均值",
                  "影响行数": int(need_demand.sum()), "处理后规模": "%d 行" % len(df)})

    # ---- R6 单位工时回归 + labor_hours 缺失填补（回归预测）----
    fit_rows = df[df["demand_units"].notna() & df["labor_hours"].notna()]
    reg = {}
    for w in WAREHOUSES:
        sub = fit_rows[fit_rows["warehouse_id"] == w]
        a, b, r2, ci, n = ols(sub["labor_hours"].to_numpy(float), sub["demand_units"].to_numpy(float))
        reg[w] = {"alpha_person_hours": round(a, 4), "beta_person_hours_per_unit": round(b, 6),
                  "r2": round(r2, 5), "beta_ci95": [round(ci[0], 6), round(ci[1], 6)], "n_obs": n}
    need_labor = df["labor_hours"].isna()
    alpha_map = {w: reg[w]["alpha_person_hours"] for w in WAREHOUSES}
    beta_map = {w: reg[w]["beta_person_hours_per_unit"] for w in WAREHOUSES}
    pred = df.loc[need_labor, "warehouse_id"].map(alpha_map) + \
        df.loc[need_labor, "demand_units"] * df.loc[need_labor, "warehouse_id"].map(beta_map)
    assert pred.notna().all(), "labor_hours 填补出现缺失，回归模型不可用"
    df.loc[need_labor, "labor_hours"] = pred.round(2)
    actions.append({"规则": "R6",
                    "处理说明": "labor_hours 缺失以同仓回归 alpha+beta*demand 预测值填补",
                    "影响行数": int(need_labor.sum())})

    # ---- 终检 ----
    assert df["demand_units"].notna().all() and df["labor_hours"].notna().all()
    assert df["demand_units"].between(0, 2000).all(), "清洗后仍有越界需求"
    df = df.sort_values(["date", "warehouse_id"]).reset_index(drop=True)
    df["demand_units"] = df["demand_units"].astype(int)
    df["truck_trips"] = df["truck_trips"].astype(int)

    # ---- 划分与统计量 ----
    uniq_dates = sorted(df["date"].unique())
    holdout_dates = uniq_dates[-HOLDOUT_DATES:]
    fit_dates = uniq_dates[-HOLDOUT_DATES - FIT_WINDOW_DATES:-HOLDOUT_DATES]
    df["split"] = np.where(df["date"].isin(holdout_dates), "holdout", "model")

    def block(sub: pd.DataFrame) -> dict:
        return {"n_rows": int(len(sub)),
                "mean": round(float(sub["demand_units"].mean()), 2),
                "std": round(float(sub["demand_units"].std(ddof=1)), 2),
                "min": int(sub["demand_units"].min()), "max": int(sub["demand_units"].max())}

    dist_stats = {}
    for w in WAREHOUSES:
        sub = df[df["warehouse_id"] == w]
        design_pool = sub[(sub["is_holiday"] == 0) & (sub["high_temp_flag"] == 0)]
        recent = sub[sub["date"].isin(fit_dates)]
        recent_wk = recent[recent["is_holiday"] == 0]
        recent_hol = recent[recent["is_holiday"] == 1]
        dist_stats[w] = {
            "all": block(sub),
            "weekday_clean": block(design_pool),
            "holiday": block(sub[sub["is_holiday"] == 1]),
            "design_demand_p95": round(float(np.percentile(design_pool["demand_units"], 95)), 1),
            "recent": block(recent),
            "recent_weekday": block(recent_wk),
            "recent_holiday": block(recent_hol),
        }

    params = {
        "generated_from": "02_数据/clean.py",
        "raw_sha256": raw_sha,
        "raw_rows": n0,
        "clean_rows": int(len(df)),
        "date_range": [uniq_dates[0], uniq_dates[-1]],
        "n_dates": len(uniq_dates),
        "percentile_method": PERCENTILE_METHOD,
        "capacity_units": CAPACITY,
        "warehouse_penalty": {"W1": 4.5, "W2": 7.5, "W3": 6.0},
        "transport_cost": {"W1": 1.20, "W2": 0.95, "W3": 1.55},
        "wage_person_hour": {"W1": 28.0, "W2": 26.0, "W3": 30.0},
        "holding_cost": {"W1": 0.35, "W2": 0.30, "W3": 0.40},
        "daily_center_capacity_units": 3000.0,
        "truck_capacity_units": 1200.0,
        "trip_fixed_cost": 180.0,
        "delay_penalty": 8.0,
        "shift_hours": 4.0,
        "shift_deadline_ratio": [0.30, 0.65, 1.00],
        "max_staff_per_shift": 12,
        "max_shifts_per_day": 3,
        "regression": reg,
        "design_demand_p95": {w: dist_stats[w]["design_demand_p95"] for w in WAREHOUSES},
        "dist_stats": dist_stats,
        "holdout_first": holdout_dates[0],
        "holdout_last": holdout_dates[-1],
        "holdout_dates": holdout_dates,
        "fit_window_first": fit_dates[0],
        "fit_window_last": fit_dates[-1],
    }

    df.to_csv(OUT_PANEL, index=False, encoding="utf-8")
    OUT_PARAMS.write_text(json.dumps(params, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# 数据清洗日志", "",
             "> 本文件由 `02_数据/clean.py` 每次运行自动重写，表中数字全部来自同一次真实运行。",
             "> 规则化清洗不做无依据的手工删除；每条规则都写明判定条件与依据来源。", "",
             "- 运行输入：`02_数据/原始/demand_daily.csv`（只读，SHA-256 = `%s`）" % raw_sha,
             "- 输入 %d 行 -> 输出 %d 行；键 `date + warehouse_id` 唯一：%s；每个日期覆盖 3 仓：%s"
             % (n0, len(df), key_dup == 0, panel_complete),
             "- 随机性：本脚本无随机数，重复运行结果逐字节一致。", "",
             "## 规则化动作清单", "",
             md_table(pd.DataFrame(actions)), "",
             "## 每步前后规模", "",
             md_table(pd.DataFrame(steps)), "",
             "## 被判定越界的 demand_units（R3）", "",
             md_table(oor_detail.assign(
                 判定规则=["demand_units < 0" if v < 0 else "demand_units > K_i"
                          for v in oor_detail["demand_units"]])), "",
             "## 车次越界（R4）", "",
             (md_table(trips_fix) if len(trips_fix) else "（无）"), "",
             "## 完全重复行（R1）", "",
             (md_table(dup_all) if len(dup_all) else "（无）"), "",
             "## 缺失填补（R5 / R6）", "",
             "- 原始缺失：demand_units %d 处，labor_hours %d 处。" % (miss_demand0, miss_labor0),
             "- R3 置缺后再填补：demand_units 共填补 %d 处，labor_hours 共填补 %d 处。"
             % (int(need_demand.sum()), int(need_labor.sum())),
             "- 填补口径与依据见上表；填补值均落在同组统计范围内，未使用外部数据。", "",
             "## 单位拣货工时回归（labor_hours = alpha + beta * demand_units）", "",
             md_table(pd.DataFrame(
                 [{"仓": w, "alpha(人时)": reg[w]["alpha_person_hours"],
                   "beta(人时/件)": reg[w]["beta_person_hours_per_unit"],
                   "beta 95% 置信区间": "[{0}, {1}]".format(*reg[w]["beta_ci95"]),
                   "R2": reg[w]["r2"], "样本数": reg[w]["n_obs"]} for w in WAREHOUSES])), "",
             "## 清洗后统计量（按仓）", "",
             md_table(pd.DataFrame(
                 [{"仓": w,
                   "全部 n": dist_stats[w]["all"]["n_rows"],
                   "全部均值": dist_stats[w]["all"]["mean"],
                   "工作日(不含高温) n": dist_stats[w]["weekday_clean"]["n_rows"],
                   "工作日(不含高温)均值": dist_stats[w]["weekday_clean"]["mean"],
                   "标准差": dist_stats[w]["weekday_clean"]["std"],
                   "节假日均值": dist_stats[w]["holiday"]["mean"],
                   "设计日需求 P95": dist_stats[w]["design_demand_p95"]} for w in WAREHOUSES])), "",
             "## 划分方式（保持面板结构）", "",
             "- 面板结构：每个日期含 3 个仓的观测，同一仓的观测构成时间序列，因此**按日期整段划分**，"
             "不做行级随机划分，以免同时间段的记录同时进入拟合与留出集合（避免信息泄漏）。",
             "- 场景分布拟合窗口：%s 至 %s（%d 个日期，紧邻留出期之前）"
             % (fit_dates[0], fit_dates[-1], len(fit_dates)),
             "- 留出期：%s 至 %s（%d 个日期），仅用于问题 3 的样本外评估"
             % (holdout_dates[0], holdout_dates[-1], len(holdout_dates)),
             "- 趋势提示：附件需求含缓慢上升趋势，用全部 90 天拟合分布会低估后期水平，"
             "- 趋势提示：附件需求含缓慢上升趋势，用全部 90 天拟合分布会低估后期水平，"
             "故分布取留出期之前的 30 天，并把『改用全窗口分布』列为灵敏度对照。", ""]
    OUT_LOG.write_text("\n".join(lines), encoding="utf-8")

    print("OK 清洗完成 -> %s, %s, %s" % (OUT_PANEL.name, OUT_PARAMS.name, OUT_LOG.name))
    print("输入 %d 行 -> 输出 %d 行；规则动作 %d 条" % (n0, len(df), len(actions)))
    print("设计日需求 P95 =", params["design_demand_p95"])
    print("beta(人时/件) =", {w: reg[w]["beta_person_hours_per_unit"] for w in WAREHOUSES})


if __name__ == "__main__":
    main()
