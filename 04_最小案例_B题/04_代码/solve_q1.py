#!/usr/bin/env python3
"""问题 1：单日调运方案（混合整数线性规划）。

决策：各班次发往各前置仓的件数 x[s,i] 与发车趟数 y[s,i]（整数），各仓缺货件数 u[i]。
目标：运输变动成本 + 发车固定成本 + 缺货损失 最小。
约束逐条对应建模报告式 (5-1)-(5-5)，题面依据见 03_建模/建模报告.md 的约束-题面对照表。

运行：python 04_代码/solve_q1.py
输出：04_代码/results/q1_plan.csv, q1_summary.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C                                        # noqa: E402
from common.milp import Model, z                          # noqa: E402


def build(cap_center: float, demand: dict, trip_cap: float = None,
          max_trips: int = C.MAX_TRIPS_PER_SHIFT_LINK):
    """按建模报告 (5-1)-(5-5) 组装模型；参数可覆盖，用于灵敏度与退化检验。"""
    tc = C.TRUCK_CAP if trip_cap is None else trip_cap
    m = Model()
    for s in C.SHIFTS:
        for w in C.WAREHOUSES:
            # 同一"班次-仓"组合最多 max_trips 趟，故发运量上界是 max_trips*Q，不是 Q；
            # 真正的耦合由约束 (5-3) x <= Q*y 给出。（此上界曾误写为 Q，由 03_建模/最小算例.md 手算发现）
            m.var("x_%d_%s" % (s, w), 0.0, max_trips * tc, cost=C.C_TRANSPORT[w])
            m.var("y_%d_%s" % (s, w), 0.0, max_trips, integer=True, cost=C.TRIP_FIXED)
    for w in C.WAREHOUSES:
        m.var("u_%s" % w, 0.0, demand[w], cost=C.PENALTY[w])

    # (5-2) 需求侧：Σ_s x[s,i] + u[i] >= d[i]      —— 题面问题 1 + (P6)
    for w in C.WAREHOUSES:
        coeffs = dict([("x_%d_%s" % (s, w), 1.0) for s in C.SHIFTS] + [("u_%s" % w, 1.0)])
        m.con(coeffs, lo=demand[w], hi=float("inf"), label="需求满足(5-2)")
    # (5-3) 车辆装载：x[s,i] <= Q * y[s,i]         —— 题面 (P2)(P3)
    for s in C.SHIFTS:
        for w in C.WAREHOUSES:
            m.con({"x_%d_%s" % (s, w): 1.0, "y_%d_%s" % (s, w): -tc}, -float("inf"), 0.0,
                  label="单车装载上限(5-3)")
    # (5-4) 中心仓日运力：Σ_{s,i} x[s,i] <= C      —— 题面 (P1)
    m.con({"x_%d_%s" % (s, w): 1.0 for s in C.SHIFTS for w in C.WAREHOUSES},
          -float("inf"), cap_center, label="中心仓运力(5-4)")
    # (5-5) 仓容：Σ_s x[s,i] <= K_i                —— 题面 (P5)
    for w in C.WAREHOUSES:
        m.con({"x_%d_%s" % (s, w): 1.0 for s in C.SHIFTS}, -float("inf"), C.CAP_STORE[w],
              label="仓容上限(5-5)")
    return m


def decompose(sol, demand: dict, cap_center: float) -> dict:
    """从解重算目标值的分项，供 check.py 与论文表格使用。"""
    transport = sum(C.C_TRANSPORT[w] * sol.value("x_%d_%s" % (s, w))
                    for s in C.SHIFTS for w in C.WAREHOUSES)
    fixed = sum(C.TRIP_FIXED * sol.value("y_%d_%s" % (s, w))
                for s in C.SHIFTS for w in C.WAREHOUSES)
    penalty = sum(C.PENALTY[w] * sol.value("u_%s" % w) for w in C.WAREHOUSES)
    shipped = {w: sum(sol.value("x_%d_%s" % (s, w)) for s in C.SHIFTS) for w in C.WAREHOUSES}
    unmet = {w: sol.value("u_%s" % w) for w in C.WAREHOUSES}
    return {
        "cost_transport_yuan": z(transport, 4),
        "cost_trip_fixed_yuan": z(fixed, 4),
        "cost_shortage_yuan": z(penalty, 4),
        "cost_total_yuan": z(transport + fixed + penalty, 4),
        "shipped_units": {w: z(shipped[w], 4) for w in C.WAREHOUSES},
        "unmet_units": {w: z(unmet[w], 4) for w in C.WAREHOUSES},
        "trips": {w: int(round(sum(sol.value("y_%d_%s" % (s, w)) for s in C.SHIFTS)))
                  for w in C.WAREHOUSES},
        "trips_total": int(round(sum(sol.value("y_%d_%s" % (s, w))
                                    for s in C.SHIFTS for w in C.WAREHOUSES))),
        "capacity_used_units": z(sum(shipped.values()), 4),
        "capacity_used_share": round(sum(shipped.values()) / cap_center, 5),
        "shortage_share": round(sum(unmet.values()) / sum(demand.values()), 5),
    }


def solve(cap_center: float = None, demand: dict = None, max_trips: int = None):
    cap = C.CAP_CENTER if cap_center is None else cap_center
    d = dict(C.DESIGN_DEMAND) if demand is None else dict(demand)
    mt = C.MAX_TRIPS_PER_SHIFT_LINK if max_trips is None else max_trips
    sol = build(cap, d, max_trips=mt).solve()
    lp = build(cap, d, max_trips=mt).solve(relaxed=True)
    info = decompose(sol, d, cap)
    info.update({
        "lp_relaxation_bound": z(lp.obj, 4),
        "mip_gap_vs_lp_bound": (round((sol.obj - lp.obj) / abs(sol.obj), 6)
                                if abs(sol.obj) > 1e-9 else None),
        "problem_size": sol.report_size(),
        "lp_size": lp.report_size(),
        "params": {"cap_center": cap, "demand": d, "max_trips_per_shift_link": mt,
                   "truck_cap": C.TRUCK_CAP, "trip_fixed": C.TRIP_FIXED},
    })
    return sol, info


def to_frame(sol) -> pd.DataFrame:
    rows = []
    for s in C.SHIFTS:
        for w in C.WAREHOUSES:
            x = sol.value("x_%d_%s" % (s, w))
            y = int(round(sol.value("y_%d_%s" % (s, w))))
            rows.append({"shift": s, "warehouse_id": w, "shipped_units": z(x, 4),
                         "trips": y, "load_factor": round(x / (C.TRUCK_CAP * y), 4) if y else 0.0})
    return pd.DataFrame(rows)


def run(seed: int = C.SEED, out_dir: Path = None) -> dict:
    out_dir = C.RESULTS_DIR if out_dir is None else out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    sol, info = solve()
    to_frame(sol).to_csv(out_dir / "q1_plan.csv", index=False, encoding="utf-8")
    info["seed_note"] = "问题 1 为确定性 MILP，不依赖随机数；seed 仅用于登记一致性。"
    info["seed"] = seed
    (out_dir / "q1_summary.json").write_text(json.dumps(info, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    print("问题1 求解完成：总成本 %.2f 元 | 发车 %d 趟 | 缺货 %.1f 件 | %s"
          % (info["cost_total_yuan"], info["trips_total"],
             sum(info["unmet_units"].values()), info["problem_size"]))
    return info


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    C.ensure_dirs()
    run()
