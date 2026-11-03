#!/usr/bin/env python3
"""灵敏度、鲁棒性与基准对比实验。

四类实验（对应建模报告的检验方案）：
  A 参数灵敏度：关键参数 ±10% / ±20%，看结论是否翻转；
  B 结构鲁棒性：人·班是否整数化、需求分布窗口、求解时间预算、日级聚合 vs 班次级细化；
  C 随机性重复：5 个种子的期望成本与安全库存波动；
  D 基准对比：问题 1 最优方案 vs 按比例平均分运；问题 3 随机方案 vs 均值方案 vs 平均分运。

运行：python 04_代码/sensitivity.py
输出：04_代码/results/sensitivity_q1.csv, sensitivity_q3.csv, robustness.json,
      baseline_compare.json；并自动重写 04_代码/灵敏度.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C                                        # noqa: E402
import solve_q1, solve_q2, solve_q3                       # noqa: E402

SWEEP_TL = C.Q3_SWEEP_TIME_LIMIT


def q1_point(**kw):
    sol, info = solve_q1.solve(**kw)
    return info


def q1_tornado():
    rows = []
    base = q1_point()
    cases = [
        ("中心仓日运力 C（件/日）", "cap_center", [0.8, 0.9, 1.1, 1.2]),
        ("W2 单位运输成本（元/件）", None, None),
    ]
    # 运力扫描
    for f in (0.8, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2):
        info = q1_point(cap_center=C.CAP_CENTER * f)
        rows.append({"问题": "1", "参数": "中心仓日运力", "倍率": f,
                     "值_件": round(C.CAP_CENTER * f, 1),
                     "总成本_元": info["cost_total_yuan"],
                     "缺货合计_件": round(sum(info["unmet_units"].values()), 3),
                     "发车_趟": info["trips_total"],
                     "W1缺货_件": info["unmet_units"]["W1"],
                     "W2缺货_件": info["unmet_units"]["W2"],
                     "W3缺货_件": info["unmet_units"]["W3"]})
    # 单位运输成本与缺货惩罚：逐个 ±10/20%
    def variant(param: str, w: str, factor: float):
        saved = dict(getattr(C, param))
        getattr(C, param)[w] = saved[w] * factor
        try:
            return q1_point()
        finally:
            getattr(C, param).update(saved)

    for pname, label in [("C_TRANSPORT", "单位运输成本"), ("PENALTY", "缺货惩罚")]:
        for w in C.WAREHOUSES:
            for f in (0.8, 0.9, 1.1, 1.2):
                info = variant(pname, w, f)
                rows.append({"问题": "1", "参数": "%s(%s)" % (label, w), "倍率": f,
                             "值_件": round(getattr(C, pname)[w] * f, 4),
                             "总成本_元": info["cost_total_yuan"],
                             "缺货合计_件": round(sum(info["unmet_units"].values()), 3),
                             "发车_趟": info["trips_total"],
                             "W1缺货_件": info["unmet_units"]["W1"],
                             "W2缺货_件": info["unmet_units"]["W2"],
                             "W3缺货_件": info["unmet_units"]["W3"]})
    # 固定发车成本：检验"整车"是否会被拆散
    saved = C.TRIP_FIXED
    for f in (0.5, 2.0, 4.0):
        C.TRIP_FIXED = saved * f
        try:
            info = q1_point()
        finally:
            C.TRIP_FIXED = saved
        rows.append({"问题": "1", "参数": "单车固定成本", "倍率": f, "值_件": round(saved * f, 1),
                     "总成本_元": info["cost_total_yuan"],
                     "缺货合计_件": round(sum(info["unmet_units"].values()), 3),
                     "发车_趟": info["trips_total"],
                     "W1缺货_件": info["unmet_units"]["W1"],
                     "W2缺货_件": info["unmet_units"]["W2"],
                     "W3缺货_件": info["unmet_units"]["W3"]})
    df = pd.DataFrame(rows)
    df.to_csv(C.RESULTS_DIR / "sensitivity_q1.csv", index=False, encoding="utf-8")
    return df


def q3_point(seed=C.SEED, n_sc=None, dist=None, sigma=1.0, relax=False, tl=SWEEP_TL):
    sc = solve_q3.make_scenarios(n_sc or C.N_SCENARIOS, seed, dist=dist, sigma_scale=sigma)
    sol, info = solve_q3.solve(sc, relax_manshift=relax, time_limit=tl)
    return sol, sc, info


def q3_sweeps():
    rows = []
    base_sol, base_sc, base = q3_point()
    rows.append({"实验": "基准", "设定": "12场景/种子%d/近期窗口/人·班整数/8s" % C.SEED,
                 "期望总成本_元": base["cost_expected_total_yuan"],
                 "已证间隙": base["proven_rel_gap"],
                 "安全库存_W1": base["safety_stock_units"]["W1"],
                 "安全库存_W2": base["safety_stock_units"]["W2"],
                 "安全库存_W3": base["safety_stock_units"]["W3"]})
    # 场景数
    for n in (6, 12, 20, 30):
        _, _, info = q3_point(n_sc=n)
        rows.append({"实验": "场景数", "设定": "n_sc=%d" % n,
                     "期望总成本_元": info["cost_expected_total_yuan"],
                     "已证间隙": info["proven_rel_gap"],
                     "安全库存_W1": info["safety_stock_units"]["W1"],
                     "安全库存_W2": info["safety_stock_units"]["W2"],
                     "安全库存_W3": info["safety_stock_units"]["W3"]})
    # 需求波动幅度
    for s in (0.8, 1.2, 1.5):
        _, _, info = q3_point(sigma=s)
        rows.append({"实验": "需求标准差倍率", "设定": "sigma=%.1f" % s,
                     "期望总成本_元": info["cost_expected_total_yuan"],
                     "已证间隙": info["proven_rel_gap"],
                     "安全库存_W1": info["safety_stock_units"]["W1"],
                     "安全库存_W2": info["safety_stock_units"]["W2"],
                     "安全库存_W3": info["safety_stock_units"]["W3"]})
    # 参数：运力与惩罚
    def variant(param, key, factor):
        saved = getattr(C, param)[key]
        getattr(C, param)[key] = saved * factor
        try:
            return q3_point(tl=SWEEP_TL)[2]
        finally:
            getattr(C, param)[key] = saved

    saved_cap = C.CAP_CENTER
    for f in (0.9, 1.1):
        C.CAP_CENTER = saved_cap * f
        try:
            info = q3_point()[2]
        finally:
            C.CAP_CENTER = saved_cap
        rows.append({"实验": "中心仓日运力", "设定": "×%.1f（%.0f 件/日）" % (f, saved_cap * f),
                     "期望总成本_元": info["cost_expected_total_yuan"],
                     "已证间隙": info["proven_rel_gap"],
                     "安全库存_W1": info["safety_stock_units"]["W1"],
                     "安全库存_W2": info["safety_stock_units"]["W2"],
                     "安全库存_W3": info["safety_stock_units"]["W3"]})
    for key, f in [("W1", 1.2), ("W2", 0.8), ("W3", 1.2)]:
        info = variant("PENALTY", key, f)
        rows.append({"实验": "缺货惩罚", "设定": "%s ×%.1f" % (key, f),
                    "期望总成本_元": info["cost_expected_total_yuan"],
                    "已证间隙": info["proven_rel_gap"],
                    "安全库存_W1": info["safety_stock_units"]["W1"],
                    "安全库存_W2": info["safety_stock_units"]["W2"],
                    "安全库存_W3": info["safety_stock_units"]["W3"]})
    df = pd.DataFrame(rows)
    df.to_csv(C.RESULTS_DIR / "sensitivity_q3.csv", index=False, encoding="utf-8")
    return df, base


def robustness(panel):
    out = {}
    # (a) 人·班是否整数化
    _, _, i_int = q3_point()
    _, _, i_cont = q3_point(relax=True)
    out["manshift_integer_vs_continuous"] = {
        "integer_expected_cost_yuan": i_int["cost_expected_total_yuan"],
        "continuous_expected_cost_yuan": i_cont["cost_expected_total_yuan"],
        "difference_yuan": round(i_int["cost_expected_total_yuan"] - i_cont["cost_expected_total_yuan"], 3),
        "difference_share": round((i_int["cost_expected_total_yuan"] - i_cont["cost_expected_total_yuan"])
                                  / i_int["cost_expected_total_yuan"], 6),
        "note": "把日级人·班由整数改为连续，期望成本下降的幅度即整数化带来的额外成本上界。"}
    # (b) 需求分布窗口
    _, _, i_all = q3_point(dist=C.DIST_ALL)
    out["dist_window"] = {
        "recent30_yuan": i_int["cost_expected_total_yuan"],
        "all90_yuan": i_all["cost_expected_total_yuan"],
        "safety_stock_recent30": i_int["safety_stock_units"],
        "safety_stock_all90": i_all["safety_stock_units"],
        "note": "全窗口分布把 90 天前的较低需求水平计入，均值偏低，因此安全库存与期望成本随之变化。"}
    # (c) 求解时间预算
    budget = {}
    for tl in (3.0, 8.0, 30.0):
        _, _, info = q3_point(tl=tl)
        budget["%.0fs" % tl] = {"obj": info["cost_expected_total_yuan"],
                                "dual_bound": info["dual_bound_yuan"],
                                "gap": info["proven_rel_gap"]}
    spread = max(v["obj"] for v in budget.values()) - min(v["obj"] for v in budget.values())
    out["time_budget"] = {"runs": budget, "obj_spread_yuan": round(spread, 3),
                          "note": "三个时间预算下的上界解差异，用于说明 8 秒预算足够稳定。"}
    # (d) 日级聚合 vs 班次级细化：取基准解第 1 天各仓发运量，交给问题 2 的班次级模型重排
    sol, sc, info = q3_point()
    plan = pd.read_csv(C.RESULTS_DIR / "q3_plan.csv")
    d1 = plan[(plan["scenario"] == 1) & (plan["day"] == 1)]
    # 用"当日必须拣完的件数"作为问题 2 的工作量输入：日级聚合丢掉的正是日内时限结构
    arrivals = {w: float(d1.loc[d1["warehouse_id"] == w, "picked_units"].iloc[0]) for w in C.WAREHOUSES}
    sol_q2, info_q2 = solve_q2.solve(arrivals)
    q3_day1_labor = sum(C.WAGE[w] * C.SHIFT_HOURS * sol.value("m_0_0_%s" % w) for w in C.WAREHOUSES)
    out["daily_aggregation_check"] = {
        "day1_picked_units": {w: round(arrivals[w], 4) for w in C.WAREHOUSES},
        "q3_day1_labor_yuan": round(q3_day1_labor, 3),
        "q2_shift_level_labor_yuan": info_q2["cost_total_yuan"],
        "difference_yuan": round(info_q2["cost_total_yuan"] - q3_day1_labor, 3),
        "difference_share": round((info_q2["cost_total_yuan"] - q3_day1_labor) / max(q3_day1_labor, 1e-9), 5),
        "manshift_q2": info_q2["manshift_used"],
        "note": "把问题 3 的日级人力拆回问题 2 的班次级排班，人工成本的变化即日内时限约束的代价。"}
    # (e) 场景抽样重复（多种子）
    seeds = []
    for sd in C.SEED_LIST:
        _, _, info = q3_point(seed=sd)
        ev = solve_q3.evaluate_on_holdout(info["safety_stock_units"], panel)
        seeds.append({"seed": sd, "obj": info["cost_expected_total_yuan"],
                      "S_W1": info["safety_stock_units"]["W1"],
                      "S_W2": info["safety_stock_units"]["W2"],
                      "S_W3": info["safety_stock_units"]["W3"],
                      "holdout_unmet_share": ev["unmet_share"],
                      "holdout_cost": ev["total_cost_yuan"],
                      "gap": info["proven_rel_gap"]})
    objs = [x["obj"] for x in seeds]
    shares = [x["holdout_unmet_share"] for x in seeds]
    out["seed_repeats"] = {
        "runs": seeds, "n": len(seeds),
        "obj_mean": round(float(np.mean(objs)), 3), "obj_std": round(float(np.std(objs, ddof=1)), 3),
        "obj_range": [round(min(objs), 3), round(max(objs), 3)],
        "obj_cv": round(float(np.std(objs, ddof=1) / np.mean(objs)), 6),
        "holdout_unmet_share_mean": round(float(np.mean(shares)), 5),
        "holdout_unmet_share_std": round(float(np.std(shares, ddof=1)), 5),
        "note": "场景抽样是本模型唯一的随机来源；5 次重复给出期望成本与样本外缺货占比的波动。"}
    (C.RESULTS_DIR / "robustness.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def baselines(panel):
    out = {}
    # 问题 1：最优 vs 按比例平均分运（同一设计日需求）
    opt = q1_point()
    d = dict(C.DESIGN_DEMAND)
    tot_d = sum(d.values())
    ship = {w: min(d[w], C.CAP_CENTER * d[w] / tot_d) for w in C.WAREHOUSES}
    cost = 0.0
    for w in C.WAREHOUSES:
        import math as _m
        cost += C.C_TRANSPORT[w] * ship[w] + C.TRIP_FIXED * max(1, _m.ceil(ship[w] / C.TRUCK_CAP))
        cost += C.PENALTY[w] * (d[w] - ship[w])
    out["q1_optimal_vs_proportional"] = {
        "optimal_cost_yuan": opt["cost_total_yuan"],
        "proportional_cost_yuan": round(cost, 3),
        "saving_yuan": round(cost - opt["cost_total_yuan"], 3),
        "saving_share": round((cost - opt["cost_total_yuan"]) / cost, 5),
        "optimal_unmet_by_wh": opt["unmet_units"],
        "proportional_unmet_by_wh": {w: round(d[w] - ship[w], 3) for w in C.WAREHOUSES},
        "note": "平均分运不看缺货损失差异，把运力按需求比例摊开；差额即按损失定价分配运力的价值。"}
    # 问题 3：随机方案 / 均值方案 / 平均分运（同一留出期）
    info3 = json.loads((C.RESULTS_DIR / "q3_summary.json").read_text(encoding="utf-8"))
    out["q3_holdout"] = {
        "random_plan": info3["holdout_eval_random_plan"],
        "mean_plan": info3["holdout_eval_mean_plan"],
        "naive_split": info3["holdout_eval_naive_split"],
        "unmet_share_reduction_abs": round(
            info3["holdout_eval_mean_plan"]["unmet_share"]
            - info3["holdout_eval_random_plan"]["unmet_share"], 5),
        "unmet_share_reduction_rel": round(
            (info3["holdout_eval_mean_plan"]["unmet_share"]
             - info3["holdout_eval_random_plan"]["unmet_share"])
            / info3["holdout_eval_mean_plan"]["unmet_share"], 5),
        "cost_reduction_yuan": round(info3["holdout_eval_mean_plan"]["total_cost_yuan"]
                                     - info3["holdout_eval_random_plan"]["total_cost_yuan"], 3)}
    (C.RESULTS_DIR / "baseline_compare.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    C.ensure_dirs()
    panel = C.load_panel()
    print("A 参数灵敏度（问题 1）...")
    df1 = q1_tornado()
    print("   完成 %d 个点" % len(df1))
    print("A/B 参数灵敏度（问题 3）...")
    df3, base = q3_sweeps()
    print("   完成 %d 个点" % len(df3))
    print("B 结构鲁棒性 ...")
    rob = robustness(panel)
    print("   完成")
    print("D 基准对比 ...")
    bl = baselines(panel)
    print("   完成")

    lines = ["# 灵敏度、鲁棒性与基准对比", "",
             "> 本文件由 `04_代码/sensitivity.py` 自动重写，全部数字来自同一次真实运行。",
             "> 问题 3 的每个扫描点均在 %g 秒时间预算内求解，已证间隙逐点记录。" % SWEEP_TL, "",
             "## A 参数灵敏度（问题 1）", "",
             df1.to_markdown(index=False), "",
             "## A 参数灵敏度（问题 3）", "",
             df3.to_markdown(index=False), "",
             "## B 结构鲁棒性", ""]
    for k, v in rob.items():
        lines += ["### %s" % k, "```json", json.dumps(v, ensure_ascii=False, indent=2), "```", ""]
    lines += ["## D 基准对比", ""]
    for k, v in bl.items():
        lines += ["### %s" % k, "```json", json.dumps(v, ensure_ascii=False, indent=2), "```", ""]
    (C.CODE_DIR / "灵敏度.md").write_text("\n".join(lines), encoding="utf-8")
    print("OK 灵敏度完成 -> 04_代码/灵敏度.md")


if __name__ == "__main__":
    main()
