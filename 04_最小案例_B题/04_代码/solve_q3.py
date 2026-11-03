#!/usr/bin/env python3
"""问题 3：多周期、需求不确定下的联合决策（两阶段随机规划 + 场景法 SAA）。

一阶段（看到需求之前）：各前置仓期初安全库存 S[i]（件），7 天共享。
二阶段（需求场景实现后）：每日各仓发运件数 x、发车趟数 y（整数）、拣货完成件数 p、
                        拣货投入人·班 m（整数）、缺货件数 u、日终库存 B。
目标：一阶段一次性调运成本 + 期望二阶段成本（运输 + 固定发车 + 持有 + 缺货 + 人工）最小。

同时给出两个基准：
    基准 A「确定性均值规划」：用同一天类型分布的均值作为唯一场景，只解一阶段 S；
    基准 B「平均分运」：不做优化，按需求比例把当日运力分完（检验模型带来的差别）。
两者都用同一留出期（附件最后 30 个日期）做样本外滚动评估。

运行：python 04_代码/solve_q3.py   （需先有 02_数据/派生/derived_params.json）
输出：04_代码/results/q3_scenarios.csv, q3_plan.csv, q3_summary.json, q3_holdout_eval.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C                                        # noqa: E402
from common.milp import Model, z                          # noqa: E402

HORIZON_TYPES = ["weekday"] * 5 + ["holiday"] * 2      # 题面：未来 7 天，含 2 个周末日


def make_scenarios(n_sc: int, seed: int, dist: dict = None, sigma_scale: float = 1.0) -> np.ndarray:
    """按 (场景, 天, 仓) 生成需求场景数组，形状 (n_sc, T, 3)。"""
    d = C.DIST if dist is None else dist
    rng = np.random.default_rng(seed)
    out = np.zeros((n_sc, len(HORIZON_TYPES), len(C.WAREHOUSES)))
    for a, dtype in enumerate(HORIZON_TYPES):
        for b, w in enumerate(C.WAREHOUSES):
            mu, sd = d[w][dtype]
            for k in range(n_sc):
                v = rng.normal(mu, max(sd * sigma_scale, 1e-6))
                out[k, a, b] = float(max(0.0, round(v)))
    return out


def mean_demand(dist: dict = None) -> np.ndarray:
    """确定性基准的场景：每个仓按日类型取均值，形状 (1, T, 3)。"""
    d = C.DIST if dist is None else dist
    out = np.zeros((1, len(HORIZON_TYPES), len(C.WAREHOUSES)))
    for a, dtype in enumerate(HORIZON_TYPES):
        for b, w in enumerate(C.WAREHOUSES):
            out[0, a, b] = round(d[w][dtype][0])
    return out


def build_two_stage(sc: np.ndarray, relax_manshift: bool = False,
                    with_first_stage: bool = True):
    """按建模报告式 (7-1)-(7-8) 组装两阶段模型。sc 形状 (n_sc, T, 3)。"""
    n_sc, T, _ = sc.shape
    prob = 1.0 / n_sc
    m = Model()
    for w in C.WAREHOUSES:
        m.var("S_%s" % w, 0.0, C.CAP_STORE[w], cost=C.C_TRANSPORT[w] if with_first_stage else 0.0)

    for k in range(n_sc):
        for t in range(T):
            for b, w in enumerate(C.WAREHOUSES):
                m.var("x_%d_%d_%s" % (k, t, w), 0.0, C.TRUCK_CAP * C.MAX_TRIPS_PER_DAY_LINK,
                      cost=prob * C.C_TRANSPORT[w])
                m.var("y_%d_%d_%s" % (k, t, w), 0.0, C.MAX_TRIPS_PER_DAY_LINK, integer=True,
                      cost=prob * C.TRIP_FIXED)
                m.var("p_%d_%d_%s" % (k, t, w), 0.0, sc[k, t, b], cost=0.0)
                if relax_manshift:
                    m.var("m_%d_%d_%s" % (k, t, w), 0.0, C.MAX_MANSHIFT_PER_DAY,
                          cost=prob * C.WAGE[w] * C.SHIFT_HOURS)
                else:
                    m.var("m_%d_%d_%s" % (k, t, w), 0.0, C.MAX_MANSHIFT_PER_DAY, integer=True,
                          cost=prob * C.WAGE[w] * C.SHIFT_HOURS)
                m.var("u_%d_%d_%s" % (k, t, w), 0.0, sc[k, t, b], cost=prob * C.PENALTY[w])
                m.var("B_%d_%d_%s" % (k, t, w), 0.0, C.CAP_STORE[w], cost=prob * C.HOLDING[w])

            # (7-3) 中心仓日运力  —— 题面 (P1)
            m.con({"x_%d_%d_%s" % (k, t, w): 1.0 for w in C.WAREHOUSES},
                  -float("inf"), C.CAP_CENTER, label="运力(7-3)")
            for w in C.WAREHOUSES:
                # (7-2) 需求分解：p + u = d(ω,t,i)  —— 题面问题 3 + (P11)
                m.con({"p_%d_%d_%s" % (k, t, w): 1.0, "u_%d_%d_%s" % (k, t, w): 1.0},
                      sc[k, t, C.WAREHOUSES.index(w)], sc[k, t, C.WAREHOUSES.index(w)],
                      label="需求分解(7-2)")
                # (7-4) 车辆装载：x <= Q*y  —— 题面 (P2)
                m.con({"x_%d_%d_%s" % (k, t, w): 1.0, "y_%d_%d_%s" % (k, t, w): -C.TRUCK_CAP},
                      -float("inf"), 0.0, label="装载(7-4)")
                # (7-5) 拣货产能：p <= (τ/beta_i)*m  —— 题面 (P7) + 附件回归
                m.con({"p_%d_%d_%s" % (k, t, w): 1.0,
                       "m_%d_%d_%s" % (k, t, w): -C.UNITS_PER_MANSHIFT[w]},
                      -float("inf"), 0.0, label="产能(7-5)")

    # (7-6) 库存平衡：B_t = B_{t-1} + x_t - p_t，且 B_0 = S_i  —— 题面 (P5)(P10)
    for k in range(n_sc):
        for t in range(T):
            for w in C.WAREHOUSES:
                coeffs = {"B_%d_%d_%s" % (k, t, w): 1.0,
                          "x_%d_%d_%s" % (k, t, w): -1.0,
                          "p_%d_%d_%s" % (k, t, w): 1.0}
                if t == 0:
                    if with_first_stage:
                        coeffs["S_%s" % w] = -1.0
                    m.con(coeffs, 0.0, 0.0, label="库存平衡(7-6)首日")
                else:
                    coeffs["B_%d_%d_%s" % (k, t - 1, w)] = -1.0
                    m.con(coeffs, 0.0, 0.0, label="库存平衡(7-6)")
    return m


def summarize(sol, sc: np.ndarray, first_cost: float = None) -> dict:
    n_sc, T, _ = sc.shape
    S = {w: z(sol.value("S_%s" % w), 4) for w in C.WAREHOUSES}
    if first_cost is None:
        first_cost = sum(C.C_TRANSPORT[w] * sol.value("S_%s" % w) for w in C.WAREHOUSES)
    parts = {"transport": 0.0, "trip_fixed": 0.0, "holding": 0.0, "shortage": 0.0, "labor": 0.0}
    for k in range(n_sc):
        for t in range(T):
            for w in C.WAREHOUSES:
                prob = 1.0 / n_sc
                parts["transport"] += prob * C.C_TRANSPORT[w] * sol.value("x_%d_%d_%s" % (k, t, w))
                parts["trip_fixed"] += prob * C.TRIP_FIXED * sol.value("y_%d_%d_%s" % (k, t, w))
                parts["holding"] += prob * C.HOLDING[w] * sol.value("B_%d_%d_%s" % (k, t, w))
                parts["shortage"] += prob * C.PENALTY[w] * sol.value("u_%d_%d_%s" % (k, t, w))
                parts["labor"] += prob * C.WAGE[w] * C.SHIFT_HOURS * sol.value("m_%d_%d_%s" % (k, t, w))
    exp_second = sum(parts.values())
    return {
        "safety_stock_units": S,
        "cost_first_stage_yuan": z(first_cost, 4),
        "cost_second_stage_expected_yuan": z(exp_second, 4),
        "cost_expected_total_yuan": z(first_cost + exp_second, 4),
        "solver_objective_yuan": z(sol.obj, 4),
        "cost_breakdown_expected_yuan": {k: z(v, 4) for k, v in parts.items()},
        "expected_shortage_units_by_wh": {
            w: z(sum((1.0 / n_sc) * sol.value("u_%d_%d_%s" % (k, t, w))
                     for k in range(n_sc) for t in range(T)), 4) for w in C.WAREHOUSES},
        "expected_ship_units_by_wh": {
            w: z(sum((1.0 / n_sc) * sol.value("x_%d_%d_%s" % (k, t, w))
                     for k in range(n_sc) for t in range(T)), 4) for w in C.WAREHOUSES},
        "expected_manshift_by_wh": {
            w: z(sum((1.0 / n_sc) * sol.value("m_%d_%d_%s" % (k, t, w))
                     for k in range(n_sc) for t in range(T)), 2) for w in C.WAREHOUSES},
    }


def plan_frame(sol, sc: np.ndarray) -> pd.DataFrame:
    rows = []
    n_sc, T, _ = sc.shape
    for k in range(n_sc):
        for t in range(T):
            for b, w in enumerate(C.WAREHOUSES):
                rows.append({
                    "scenario": k + 1, "day": t + 1, "day_type": HORIZON_TYPES[t],
                    "warehouse_id": w,
                    "demand_units": int(sc[k, t, b]),
                    "ship_units": z(sol.value("x_%d_%d_%s" % (k, t, w))),
                    "trips": int(round(sol.value("y_%d_%d_%s" % (k, t, w)))),
                    "picked_units": z(sol.value("p_%d_%d_%s" % (k, t, w))),
                    "manshift": z(sol.value("m_%d_%d_%s" % (k, t, w)), 3),
                    "shortage_units": z(sol.value("u_%d_%d_%s" % (k, t, w))),
                    "end_stock_units": z(sol.value("B_%d_%d_%s" % (k, t, w))),
                })
    return pd.DataFrame(rows)


def day_recourse(b_prev: dict, demand: dict, relax_manshift: bool = False):
    """单日追随问题：给定期初库存与实现需求，求当日最优调运/拣货；用于留出期滚动评估。"""
    m = Model()
    for w in C.WAREHOUSES:
        m.var("x_%s" % w, 0.0, C.TRUCK_CAP * C.MAX_TRIPS_PER_DAY_LINK, cost=C.C_TRANSPORT[w])
        m.var("y_%s" % w, 0.0, C.MAX_TRIPS_PER_DAY_LINK, integer=True, cost=C.TRIP_FIXED)
        m.var("p_%s" % w, 0.0, demand[w], cost=0.0)
        if relax_manshift:
            m.var("m_%s" % w, 0.0, C.MAX_MANSHIFT_PER_DAY, cost=C.WAGE[w] * C.SHIFT_HOURS)
        else:
            m.var("m_%s" % w, 0.0, C.MAX_MANSHIFT_PER_DAY, integer=True, cost=C.WAGE[w] * C.SHIFT_HOURS)
        m.var("u_%s" % w, 0.0, demand[w], cost=C.PENALTY[w])
        m.var("B_%s" % w, 0.0, C.CAP_STORE[w], cost=C.HOLDING[w])
    m.con({"x_%s" % w: 1.0 for w in C.WAREHOUSES}, -float("inf"), C.CAP_CENTER, label="运力(7-3)")
    for w in C.WAREHOUSES:
        m.con({"p_%s" % w: 1.0, "u_%s" % w: 1.0}, demand[w], demand[w], label="需求分解(7-2)")
        m.con({"x_%s" % w: 1.0, "y_%s" % w: -C.TRUCK_CAP}, -float("inf"), 0.0, label="装载(7-4)")
        m.con({"p_%s" % w: 1.0, "m_%s" % w: -C.UNITS_PER_MANSHIFT[w]}, -float("inf"), 0.0,
              label="产能(7-5)")
    # 库存平衡（B_t = b_prev + x - p），用等式右端表示
    for w in C.WAREHOUSES:
        m.con({"B_%s" % w: 1.0, "x_%s" % w: -1.0, "p_%s" % w: 1.0},
              b_prev[w], b_prev[w], label="库存平衡(7-6)")
    return m.solve()


def evaluate_on_holdout(safety_stock: dict, panel: pd.DataFrame, relax_manshift: bool = False) -> dict:
    hold = panel[panel["split"] == "holdout"].copy()
    dates = sorted(hold["date"].unique())
    b = {w: float(safety_stock[w]) for w in C.WAREHOUSES}
    tot_cost, tot_unmet, tot_demand = 0.0, {w: 0.0 for w in C.WAREHOUSES}, 0.0
    days_with_unmet = 0
    ship_total = {w: 0.0 for w in C.WAREHOUSES}
    labor_total = 0.0
    for d in dates:
        sub = hold[hold["date"] == d]
        demand = {w: float(sub.loc[sub["warehouse_id"] == w, "demand_units"].iloc[0])
                  for w in C.WAREHOUSES}
        sol = day_recourse(b, demand, relax_manshift)
        tot_cost += sol.obj
        tot_demand += sum(demand.values())
        for w in C.WAREHOUSES:
            tot_unmet[w] += sol.value("u_%s" % w)
            ship_total[w] += sol.value("x_%s" % w)
            b[w] = sol.value("B_%s" % w)
        labor_total += sum(C.WAGE[w] * C.SHIFT_HOURS * sol.value("m_%s" % w) for w in C.WAREHOUSES)
        if any(sol.value("u_%s" % w) > 1e-6 for w in C.WAREHOUSES):
            days_with_unmet += 1
    return {
        "n_holdout_days": len(dates),
        "holdout_range": [dates[0], dates[-1]],
        "total_cost_yuan": z(tot_cost, 2),
        "mean_daily_cost_yuan": z(tot_cost / len(dates), 2),
        "demand_units": z(tot_demand, 1),
        "unmet_units_total": z(sum(tot_unmet.values()), 2),
        "unmet_units_by_wh": {w: z(tot_unmet[w], 2) for w in C.WAREHOUSES},
        "unmet_share": z(sum(tot_unmet.values()) / tot_demand, 5),
        "days_with_unmet": days_with_unmet,
        "ship_units_by_wh": {w: z(ship_total[w], 1) for w in C.WAREHOUSES},
        "labor_cost_yuan": z(labor_total, 2),
    }


def naive_average_split(panel: pd.DataFrame) -> dict:
    """基准 B：不做优化，每日把 3000 件运力按需求比例分给三仓，其余记为缺货；拣货视为全部完成。"""
    hold = panel[panel["split"] == "holdout"]
    dates = sorted(hold["date"].unique())
    tot_unmet, tot_demand, tot_cost = 0.0, 0.0, 0.0
    for d in dates:
        sub = hold[hold["date"] == d]
        dem = {w: float(sub.loc[sub["warehouse_id"] == w, "demand_units"].iloc[0]) for w in C.WAREHOUSES}
        s = sum(dem.values())
        tot_demand += s
        for w in C.WAREHOUSES:
            ship = min(dem[w], C.CAP_CENTER * dem[w] / s)
            tot_unmet += max(dem[w] - ship, 0.0)
            tot_cost += C.C_TRANSPORT[w] * ship + C.TRIP_FIXED * int(np.ceil(ship / C.TRUCK_CAP))
            tot_cost += C.PENALTY[w] * max(dem[w] - ship, 0.0)
    return {"policy": "按需求比例平均分运（不优化发车与仓容）",
            "n_holdout_days": len(dates), "demand_units": z(tot_demand, 1),
            "unmet_units_total": z(tot_unmet, 2), "unmet_share": z(tot_unmet / tot_demand, 5),
            "approx_cost_yuan": z(tot_cost, 2),
            "note": "该基准忽略仓容与拣货产能约束，仅用于显示优化空间，不作为方案。"}


def solve(sc: np.ndarray, relax_manshift: bool = False, time_limit: float = None):
    t0 = time.time()
    tl = C.Q3_TIME_LIMIT if time_limit is None else time_limit
    m = build_two_stage(sc, relax_manshift=relax_manshift)
    sol = m.solve(time_limit=tl, gap=C.MIP_GAP_TOL, allow_time_limit=True)
    info = summarize(sol, sc)
    info["n_scenarios"] = int(sc.shape[0])
    info["horizon_days"] = int(sc.shape[1])
    info["relax_manshift"] = bool(relax_manshift)
    info["time_limit_seconds"] = float(tl)
    info["hit_time_limit"] = bool(sol.hit_time_limit)
    info["dual_bound_yuan"] = z(sol.dual_bound, 4) if sol.dual_bound is not None else None
    info["proven_rel_gap"] = (None if sol.rel_gap is None else round(float(sol.rel_gap), 6))
    info["problem_size"] = sol.report_size()
    info["build_plus_solve_seconds"] = round(time.time() - t0, 2)
    return sol, info


def run(seed: int = C.SEED, out_dir: Path = None, n_sc: int = None,
        save: bool = True, dist: dict = None, sigma_scale: float = 1.0,
        relax_manshift: bool = False, time_limit: float = None) -> dict:
    out_dir = C.RESULTS_DIR if out_dir is None else out_dir
    n_sc = C.N_SCENARIOS if n_sc is None else n_sc
    sc = make_scenarios(n_sc, seed, dist=dist, sigma_scale=sigma_scale)
    sol, info = solve(sc, relax_manshift=relax_manshift, time_limit=time_limit)
    panel = C.load_panel()

    # 基准 A：确定性均值规划（同结构，单场景，需求取均值）
    det = mean_demand(dist=dist)
    sol_det, info_det = solve(det, relax_manshift=relax_manshift, time_limit=time_limit)

    eval_rand = evaluate_on_holdout(info["safety_stock_units"], panel, relax_manshift)
    eval_det = evaluate_on_holdout(info_det["safety_stock_units"], panel, relax_manshift)
    eval_naive = naive_average_split(panel)

    info["benchmark_deterministic_mean"] = {
        "safety_stock_units": info_det["safety_stock_units"],
        "cost_expected_total_yuan": info_det["cost_expected_total_yuan"],
        "problem_size": info_det["problem_size"]}
    info["holdout_eval_random_plan"] = eval_rand
    info["holdout_eval_mean_plan"] = eval_det
    info["holdout_eval_naive_split"] = eval_naive
    info["scenario_seed"] = seed
    info["sigma_scale"] = sigma_scale
    info["dist_window"] = "recent30" if dist is None else "other"
    info["horizon_day_types"] = HORIZON_TYPES
    info["out_of_sample_improvement_unmet_share"] = round(
        eval_det["unmet_share"] - eval_rand["unmet_share"], 5)

    if save:
        out_dir.mkdir(parents=True, exist_ok=True)
        scen = pd.DataFrame([
            {"scenario": k + 1, "day": t + 1, "day_type": HORIZON_TYPES[t],
             **{w: int(sc[k, t, b]) for b, w in enumerate(C.WAREHOUSES)}}
            for k in range(sc.shape[0]) for t in range(sc.shape[1])])
        scen.to_csv(out_dir / "q3_scenarios.csv", index=False, encoding="utf-8")
        plan_frame(sol, sc).to_csv(out_dir / "q3_plan.csv", index=False, encoding="utf-8")
        (out_dir / "q3_summary.json").write_text(json.dumps(info, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
        (out_dir / "q3_holdout_eval.json").write_text(
            json.dumps({"random_plan": eval_rand, "mean_plan": eval_det,
                        "naive_split": eval_naive, "scenario_seed": seed,
                        "n_scenarios": n_sc}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("问题3 求解完成：期望总成本 %.2f 元 | 安全库存 %s | 样本外缺货占比 %.4f（均值基准 %.4f）| %s"
          % (info["cost_expected_total_yuan"], info["safety_stock_units"],
             eval_rand["unmet_share"], eval_det["unmet_share"], info["problem_size"]))
    return info


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    C.ensure_dirs()
    run()
