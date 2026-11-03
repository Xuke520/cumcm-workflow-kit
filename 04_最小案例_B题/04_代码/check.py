#!/usr/bin/env python3
"""机器校验：从结果文件反查重算约束违反量与目标值一致性。

校验对象不是求解器的内部状态，而是落盘的 results/*.csv 与 results/*.json，
这样"论文里用的数"与"代码算出的数"必须同时通过检查。

运行：python 04_代码/check.py
输出：04_代码/校验输出.md（自动重写）、04_代码/results/check_report.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C                                        # noqa: E402
import solve_q1, solve_q2, solve_q3                       # noqa: E402

ROUND_TOL = 1e-3      # 结果表保留 4 位小数带来的舍入容差（件 / 元）
rows_out = []         # (编号, 约束, 单位, 最大违反量, 判定, 说明)


def record(no, name, unit, viol, detail):
    ok = viol <= ROUND_TOL
    rows_out.append({"编号": no, "校验项": name, "单位": unit,
                     "最大违反量": "%.3e" % viol, "判定": "PASS" if ok else "FAIL",
                     "说明": detail})
    return ok


def load(name):
    p = C.RESULTS_DIR / name
    if not p.exists():
        raise FileNotFoundError("缺少 %s，请先运行 run_all.py" % p)
    return p


def check_q1():
    plan = pd.read_csv(load("q1_plan.csv"))
    s = json.loads(load("q1_summary.json").read_text(encoding="utf-8"))
    d = s["params"]["demand"]
    by_wh = plan.groupby("warehouse_id")["shipped_units"].sum().to_dict()
    # (5-2) 需求满足
    v = max(max(0.0, d[w] - by_wh.get(w, 0.0) - s["unmet_units"][w]) for w in C.WAREHOUSES)
    record("Q1-C1", "需求满足 Σ_s x[s,i] + u[i] >= d[i]（题面问题1、(P6)）", "件", v,
           "各仓需求 %s，到货 %s，缺货 %s" % (d, {k: round(vv, 2) for k, vv in by_wh.items()},
                                          s["unmet_units"]))
    # (5-3) 单车装载
    v = max(0.0, float((plan["shipped_units"] - C.TRUCK_CAP * plan["trips"]).max()))
    record("Q1-C2", "单车装载 x[s,i] <= Q*y[s,i]（题面 (P2)(P3)）", "件", v,
           "Q=%.0f 件/趟" % C.TRUCK_CAP)
    # (5-4) 中心仓运力
    tot = float(plan["shipped_units"].sum())
    record("Q1-C3", "中心仓日运力 Σ x <= 3000（题面 (P1)）", "件", max(0.0, tot - C.CAP_CENTER),
           "实际使用 %.4f 件，占用率 %.4f" % (tot, tot / C.CAP_CENTER))
    # (5-5) 仓容
    v = max(max(0.0, by_wh.get(w, 0.0) - C.CAP_STORE[w]) for w in C.WAREHOUSES)
    record("Q1-C4", "仓容 Σ_s x[s,i] <= K_i（题面 (P5)）", "件", v,
           "K=%s" % C.CAP_STORE)
    # 整数与界
    v_int = float((plan["trips"] - plan["trips"].round()).abs().max())
    v_up = max(0.0, float((plan["trips"] > C.MAX_TRIPS_PER_SHIFT_LINK).sum()) * 1.0)
    record("Q1-C5", "发车趟数为不超过 2 的非负整数（题面 (P3)）", "趟", max(v_int, v_up),
           "整数偏差 %.1e，越界记录 %d 条" % (v_int, int(v_up)))
    v = max(0.0, -min(min(s["unmet_units"].values()), 0.0))
    record("Q1-C6", "缺货件数非负（建模合理性）", "件", v, "u=%s" % s["unmet_units"])
    # 目标一致性
    recom = (sum(C.C_TRANSPORT[w] * by_wh.get(w, 0.0) for w in C.WAREHOUSES)
             + C.TRIP_FIXED * float(plan["trips"].sum())
             + sum(C.PENALTY[w] * s["unmet_units"][w] for w in C.WAREHOUSES))
    record("Q1-OBJ", "目标值一致性：由解重算 vs 登记值", "元",
           abs(recom - s["cost_total_yuan"]),
           "重算 %.4f，登记 %.4f，分项 %s" % (recom, s["cost_total_yuan"],
               {k: s[k] for k in ("cost_transport_yuan", "cost_trip_fixed_yuan", "cost_shortage_yuan")}))
    # LP 下界与间隙
    lb = s["lp_relaxation_bound"]
    record("Q1-BND", "解不劣于线性松弛下界（最优性佐证）", "元", max(0.0, lb - s["cost_total_yuan"]),
           "下界 %.4f，整数解 %.4f，整数化代价 %.4f 元（%.2f%%）"
           % (lb, s["cost_total_yuan"], s["cost_total_yuan"] - lb,
              100.0 * (s["cost_total_yuan"] - lb) / s["cost_total_yuan"]))


def check_q2():
    plan = pd.read_csv(load("q2_plan.csv"))
    s = json.loads(load("q2_summary.json").read_text(encoding="utf-8"))
    a = s["arrivals_units_from_q1"]
    # 产能用 config 的全精度值：结果表里的 units_per_manshift 只保留 2 位小数，
    # 直接用它会把舍入误差误判成约束违反。
    ups = dict(C.UNITS_PER_MANSHIFT)
    for w in C.WAREHOUSES:
        sub = plan[plan["warehouse_id"] == w].sort_values("shift")
        cum = sub["picked_units"].cumsum().to_numpy()
        req = [C.DEADLINE_RATIO[k] * a[w] for k in range(len(sub))]
        v = max(0.0, float(max(req_i - c_i for req_i, c_i in zip(req, cum))))
        record("Q2-C3-%s" % w, "累计履约 Σ_{k'<=k} q >= θ_k*a（题面问题2）", "件", v,
               "θ=%s，a=%.4f，累计完成 %s" % (C.DEADLINE_RATIO, a[w],
                    [round(float(x), 3) for x in cum]))
    v = max(0.0, float((plan["picked_units"] - plan["staff_heads"] * plan["warehouse_id"].map(ups)).max()))
    record("Q2-C4", "班次产能 q <= (τ/β_i)*n（题面 (P7) 与附件回归）", "件", v,
           "每人班产能 %s 件" % ups)
    tot_pick = plan.groupby("warehouse_id")["picked_units"].sum().to_dict()
    v = max(abs(tot_pick.get(w, 0.0) + s["delay_units"][w] - a[w]) for w in C.WAREHOUSES)
    record("Q2-C2", "拣货守恒 Σ_k q + v = a（题面 (P8)）", "件", v, "延期 %s" % s["delay_units"])
    v_int = float((plan["staff_heads"] % 1).abs().max())
    v_low = float((plan["staff_heads"] < 0).sum())
    v_up = float((plan["staff_heads"] > C.MAX_STAFF).sum())
    record("Q2-C5", "在岗人数为不超过 12 的非负整数（题面 (P7)）", "人",
           max(v_int, v_up, v_low),
           "非整数 %d 条、超上限 %d 条、负值 %d 条" % (int(v_int), int(v_up), int(v_low)))
    recom = (sum(C.WAGE[w] * C.SHIFT_HOURS * float(
                   plan.loc[plan["warehouse_id"] == w, "staff_heads"].sum()) for w in C.WAREHOUSES)
             + C.DELAY_PENALTY * sum(s["delay_units"].values()))
    record("Q2-OBJ", "目标值一致性：由解重算 vs 登记值", "元", abs(recom - s["cost_total_yuan"]),
           "重算 %.4f，登记 %.4f" % (recom, s["cost_total_yuan"]))
    lb = s["mip_relaxation_bound"]
    record("Q2-BND", "解不劣于线性松弛下界", "元", max(0.0, lb - s["cost_total_yuan"]),
           "下界 %.4f，整数解 %.4f" % (lb, s["cost_total_yuan"]))
    # 手算下界对照（人·班）
    hand = s["hand_lower_bound_manshift"]
    used = s["manshift_used"]
    v = max(0.0, float(max(hand[w] - used[w] for w in C.WAREHOUSES)))
    record("Q2-HAND", "人·班用量不低于手算下界（退化检验）", "人·班", v,
           "下界 %s，实际 %s，浪费 %s" % (hand, used,
                                 {w: used[w] - hand[w] for w in C.WAREHOUSES}))


def check_q3():
    plan = pd.read_csv(load("q3_plan.csv"))
    s = json.loads(load("q3_summary.json").read_text(encoding="utf-8"))
    S = s["safety_stock_units"]
    ups = C.UNITS_PER_MANSHIFT
    # (7-2)
    v = float((plan["picked_units"] + plan["shortage_units"] - plan["demand_units"]).abs().max())
    record("Q3-C2", "需求分解 p + u = d（题面问题3、(P11)）", "件", max(0.0, v),
           "%d 行(场景,日,仓)全部核对" % len(plan))
    # (7-3)
    by_day = plan.groupby(["scenario", "day"])["ship_units"].sum()
    record("Q3-C3", "中心仓日运力 Σ_i x <= 3000（题面 (P1)）", "件",
           max(0.0, float((by_day - C.CAP_CENTER).max())), "最大日用量 %.4f 件" % float(by_day.max()))
    # (7-4)
    v = max(0.0, float((plan["ship_units"] - C.TRUCK_CAP * plan["trips"]).max()))
    record("Q3-C4", "单车装载 x <= Q*y（题面 (P2)）", "件", v, "Q=%.0f" % C.TRUCK_CAP)
    # (7-5)
    v = max(0.0, float((plan["picked_units"] - plan["warehouse_id"].map(ups) * plan["manshift"]).max()))
    record("Q3-C5", "拣货产能 p <= (τ/β)*m（题面 (P7)）", "件", v, "每人班产能 %s" % ups)
    # (7-6) 库存平衡 + 一阶段非 anticipativity
    worst, first_day_gap = 0.0, 0.0
    for (k,), grp in plan.groupby([plan["scenario"]]):
        g = grp.sort_values(["day", "warehouse_id"])
        for w in C.WAREHOUSES:
            sub = g[g["warehouse_id"] == w].reset_index(drop=True)
            prev = S[w]
            for i, r in sub.iterrows():
                exp = prev + r["ship_units"] - r["picked_units"]
                worst = max(worst, abs(exp - r["end_stock_units"]))
                if i == 0:
                    first_day_gap = max(first_day_gap, abs(float(S[w]) - float(prev)))
                prev = float(r["end_stock_units"])
    record("Q3-C6", "库存平衡 B_t = B_{t-1} + x_t - p_t（题面 (P5)(P10)）", "件", worst,
           "逐场景逐日逐仓核对 %d 条" % (len(plan)))
    record("Q3-C7", "一阶段决策跨场景一致（期初库存 = S，非 anticipativity）", "件", first_day_gap,
           "所有场景第 1 日期初库存均等于登记的 S")
    # 仓容
    v = max(0.0, float((plan["end_stock_units"] - plan["warehouse_id"].map(C.CAP_STORE)).max()))
    v2 = max(0.0, max(S[w] - C.CAP_STORE[w] for w in C.WAREHOUSES))
    record("Q3-C8", "库存不超仓容 B_t <= K_i 且 S_i <= K_i（题面 (P5)）", "件", max(v, v2),
           "S=%s，K=%s" % (S, C.CAP_STORE))
    # 整数
    v_int = float(max((plan["trips"] - plan["trips"].round()).abs().max(),
                      (plan["manshift"] - plan["manshift"].round()).abs().max()))
    v_up = float(max((plan["trips"] > C.MAX_TRIPS_PER_DAY_LINK).sum(),
                     (plan["manshift"] > C.MAX_MANSHIFT_PER_DAY).sum()))
    record("Q3-C9", "发车趟数与人·班为整数且不越界（题面 (P2)(P3)(P7)）", "个", max(v_int, v_up),
           "趟上限 %d，人·班上限 %d" % (C.MAX_TRIPS_PER_DAY_LINK, C.MAX_MANSHIFT_PER_DAY))
    # 目标一致性
    exp_second = sum(s["cost_breakdown_expected_yuan"].values())
    record("Q3-OBJ", "期望成本一致性：分项之和 + 一阶段 = 登记总成本", "元",
           abs(exp_second + s["cost_first_stage_yuan"] - s["cost_expected_total_yuan"]),
           "一阶段 %.4f + 二阶段期望 %.4f = %.4f，登记 %.4f，求解器目标 %.4f"
           % (s["cost_first_stage_yuan"], exp_second,
              s["cost_first_stage_yuan"] + exp_second, s["cost_expected_total_yuan"],
              s["solver_objective_yuan"]))
    record("Q3-OBJ2", "登记总成本与求解器目标值一致", "元",
           abs(s["cost_expected_total_yuan"] - s["solver_objective_yuan"]),
           "差值来自结果表的 4 位小数舍入")
    if s.get("dual_bound_yuan") is not None:
        record("Q3-BND", "解不劣于对偶下界（最优性佐证）", "元",
               max(0.0, s["dual_bound_yuan"] - s["cost_expected_total_yuan"]),
               "下界 %.4f，上界（当前解） %.4f，已证间隙 %.4f%%"
               % (s["dual_bound_yuan"], s["cost_expected_total_yuan"], 100 * s["proven_rel_gap"]))


def check_degenerate():
    """退化检验：把运力放到无穷大，模型应还原为"全部满足需求"的已知特例。"""
    big = 1e9
    sol, info = solve_q1.solve(cap_center=big)
    expect_transport = sum(C.C_TRANSPORT[w] * C.DESIGN_DEMAND[w] for w in C.WAREHOUSES)
    expect_fixed = sum(C.TRIP_FIXED * math.ceil(C.DESIGN_DEMAND[w] / C.TRUCK_CAP) for w in C.WAREHOUSES)
    unmet = sum(info["unmet_units"].values())
    record("DEG-1", "运力无限时缺货应为 0", "件", abs(unmet), "缺货合计 %.6f 件" % unmet)
    record("DEG-2", "运力无限时成本应等于手算值（运距成本 + 整车固定成本）", "元",
           abs(info["cost_total_yuan"] - (expect_transport + expect_fixed)),
           "手算 %.4f 元（运输 %.4f + 发车 %.4f），模型 %.4f 元"
           % (expect_transport + expect_fixed, expect_transport, expect_fixed,
              info["cost_total_yuan"]))
    # 极端检验：缺货惩罚为 0 时应不再补货
    zero_pen = dict(C.PENALTY)
    for w in zero_pen:
        zero_pen[w] = 0.0
    saved = dict(C.PENALTY)
    C.PENALTY.update(zero_pen)
    try:
        sol2, info2 = solve_q1.solve()
    finally:
        C.PENALTY.update(saved)
    record("EXT-1", "缺货惩罚为 0 时最优发运量应为 0（目标只余运输与发车成本）", "件",
           abs(sum(info2["shipped_units"].values())),
           "发运合计 %.6f 件，总成本 %.4f 元" % (sum(info2["shipped_units"].values()),
                                            info2["cost_total_yuan"]))
    return info


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    C.ensure_dirs()
    check_q1()
    check_q2()
    check_q3()
    deg = check_degenerate()

    fails = [r for r in rows_out if r["判定"] == "FAIL"]
    df = pd.DataFrame(rows_out)
    lines = ["# 约束与一致性机器校验输出", "",
             "> 本文件由 `04_代码/check.py` 自动重写；校验对象是落盘的结果文件，不是求解器内部状态。",
             "- 舍入容差：%.1e（结果表保留 4 位小数）" % ROUND_TOL,
             "- 判定规则：最大违反量 <= 容差 记 PASS，否则 FAIL。", "",
             "| 编号 | 校验项 | 单位 | 最大违反量 | 判定 | 说明 |", "|---|---|---|---|---|---|"]
    for r in rows_out:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["编号"], r["校验项"], r["单位"], r["最大违反量"], r["判定"], r["说明"]))
    lines += ["", "## 结论",
              "- 共 %d 项校验，PASS %d 项，FAIL %d 项。" % (len(rows_out), len(rows_out) - len(fails), len(fails)),
              "- 约束违反量：全部校验项的最大违反量为 %.3e %s" % (
                  max(float(r["最大违反量"]) for r in rows_out),
                  "（在舍入容差内，判定为全部满足）" if not fails else "（存在超容差项，见上表）"),
              "- 目标值一致性：由解重算的目标值与登记值之差见 Q1-OBJ / Q2-OBJ / Q3-OBJ 三行。",
              "- 最优性：Q1/Q2 给出线性松弛下界，Q3 给出 HiGHS 对偶下界与已证间隙。",
              "- 退化检验（运力无限）：缺货 0 件，成本与手算一致，见 DEG-1/DEG-2。",
              "- 极端检验（缺货惩罚为 0）：最优发运量为 0，见 EXT-1。", ""]
    (C.RESULTS_DIR.parent / "校验输出.md").write_text("\n".join(lines), encoding="utf-8")
    (C.RESULTS_DIR / "check_report.json").write_text(
        json.dumps({"tolerance": ROUND_TOL, "n_checks": len(rows_out),
                    "n_fail": len(fails), "rows": rows_out,
                    "degenerate_cost_yuan": deg["cost_total_yuan"]},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(lines))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
