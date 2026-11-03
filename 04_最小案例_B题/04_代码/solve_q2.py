#!/usr/bin/env python3
"""问题 2：拣货排班（混合整数线性规划），输入来自问题 1 的到货量。

决策：各班次在各仓完成的拣货件数 q[k,i] 与在岗人数 n[k,i]（整数），未拣完件数 v[i]。
目标：人工成本 + 延期出库惩罚 最小。
约束对应建模报告式 (6-1)-(6-4)。

运行：python 04_代码/solve_q2.py   （需先有 results/q1_summary.json）
输出：04_代码/results/q2_plan.csv, q2_summary.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C                                        # noqa: E402
from common.milp import Model, z                          # noqa: E402

Q1_FILE = C.RESULTS_DIR / "q1_summary.json"


def load_arrivals(path: Path = None) -> dict:
    path = Q1_FILE if path is None else path
    if not path.exists():
        raise FileNotFoundError("缺少问题 1 结果 %s，请先运行 python 04_代码/solve_q1.py" % path)
    s = json.loads(path.read_text(encoding="utf-8"))
    return {w: float(s["shipped_units"][w]) for w in C.WAREHOUSES}, s


def build(arrivals: dict, ratio=None, units_per_shift: dict = None):
    r = list(C.DEADLINE_RATIO) if ratio is None else list(ratio)
    ups = dict(C.UNITS_PER_MANSHIFT) if units_per_shift is None else dict(units_per_shift)
    m = Model()
    for k in C.SHIFTS:
        for w in C.WAREHOUSES:
            m.var("q_%d_%s" % (k, w), 0.0, arrivals[w],
                  cost=C.WAGE[w] * 0.0)          # 目标只对人时会计，q 的成本通过产能耦合
            m.var("n_%d_%s" % (k, w), 0.0, C.MAX_STAFF, integer=True,
                  cost=C.WAGE[w] * C.SHIFT_HOURS)
    for w in C.WAREHOUSES:
        m.var("v_%s" % w, 0.0, arrivals[w], cost=C.DELAY_PENALTY)

    for w in C.WAREHOUSES:
        # (6-2) 拣货守恒：Σ_k q[k,i] + v[i] = a[i]     —— 题面问题 2 + (P8)
        m.con(dict([("q_%d_%s" % (k, w), 1.0) for k in C.SHIFTS] + [("v_%s" % w, 1.0)]),
              arrivals[w], arrivals[w], label="拣货守恒(6-2)")
        # (6-3) 累计履约：Σ_{k'<=k} q[k',i] >= ratio_k * a[i]  —— 题面问题 2 的履约比例
        for k in C.SHIFTS:
            coeffs = dict([("q_%d_%s" % (kk, w), 1.0) for kk in C.SHIFTS[:k]])
            m.con(coeffs, lo=r[k - 1] * arrivals[w], hi=float("inf"),
                  label="累计履约(6-3)班次%d" % k)
        # (6-4) 班次产能：q[k,i] <= (τ/beta_i) * n[k,i]  —— 题面 (P7) + 附件回归
        for k in C.SHIFTS:
            m.con({"q_%d_%s" % (k, w): 1.0, "n_%d_%s" % (k, w): -ups[w]},
                  -float("inf"), 0.0, label="班次产能(6-4)")
    return m


def lower_bound_manshift(arrivals: dict, ratio, ups: dict) -> dict:
    """手算下界：各仓满足第 k 班次累计要求所需的最少人·班数（向上取整后取最大）。

    用于 check.py 的"与理论界对照"，是 MILP 解的下界，不是精确解。
    """
    out = {}
    for w in C.WAREHOUSES:
        need = max(math.ceil((ratio[k - 1] * arrivals[w]) / ups[w]) if arrivals[w] > 0 else 0
                   for k in C.SHIFTS)
        out[w] = int(need)
    return out


def solve(arrivals: dict, ratio=None, ups=None):
    r = list(C.DEADLINE_RATIO) if ratio is None else list(ratio)
    u = dict(C.UNITS_PER_MANSHIFT) if ups is None else dict(ups)
    sol = build(arrivals, r, u).solve()
    picked = {w: sum(sol.value("q_%d_%s" % (k, w)) for k in C.SHIFTS) for w in C.WAREHOUSES}
    staff = {w: sum(sol.value("n_%d_%s" % (k, w)) for k in C.SHIFTS) for w in C.WAREHOUSES}
    delay = {w: sol.value("v_%s" % w) for w in C.WAREHOUSES}
    labor = sum(C.WAGE[w] * C.SHIFT_HOURS * sol.value("n_%d_%s" % (k, w))
                for k in C.SHIFTS for w in C.WAREHOUSES)
    lp = build(arrivals, r, u).solve(relaxed=True)
    info = {
        "arrivals_units_from_q1": {w: z(arrivals[w], 4) for w in C.WAREHOUSES},
        "picked_units": {w: z(picked[w], 4) for w in C.WAREHOUSES},
        "delay_units": {w: z(delay[w], 4) for w in C.WAREHOUSES},
        "manshift_used": {w: int(round(staff[w])) for w in C.WAREHOUSES},
        "cost_labor_yuan": z(labor, 4),
        "cost_delay_yuan": z(sum(C.DELAY_PENALTY * delay[w] for w in C.WAREHOUSES), 4),
        "cost_total_yuan": z(labor + sum(C.DELAY_PENALTY * delay[w] for w in C.WAREHOUSES), 4),
        "mip_relaxation_bound": z(lp.obj, 4),
        "hand_lower_bound_manshift": lower_bound_manshift(arrivals, r, u),
        "deadline_ratio_used": r,
        "units_per_manshift": {w: round(u[w], 2) for w in C.WAREHOUSES},
        "problem_size": sol.report_size(),
    }
    return sol, info


def to_frame(sol, arrivals: dict) -> pd.DataFrame:
    rows = []
    for k in C.SHIFTS:
        for w in C.WAREHOUSES:
            q = sol.value("q_%d_%s" % (k, w))
            n = int(round(sol.value("n_%d_%s" % (k, w))))
            rows.append({"shift": k, "warehouse_id": w,
                         "picked_units": z(q, 4), "staff_heads": n,
                         "capacity_units": round(n * C.UNITS_PER_MANSHIFT[w], 2),
                         "load_factor": round(q / (n * C.UNITS_PER_MANSHIFT[w]), 4) if n else 0.0,
                         "cum_ratio_required": C.DEADLINE_RATIO[k - 1],
                         "arrival_units": z(arrivals[w], 4)})
    return pd.DataFrame(rows)


def run(seed: int = C.SEED, out_dir: Path = None) -> dict:
    out_dir = C.RESULTS_DIR if out_dir is None else out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    arrivals, q1 = load_arrivals()
    sol, info = solve(arrivals)
    to_frame(sol, arrivals).to_csv(out_dir / "q2_plan.csv", index=False, encoding="utf-8")
    info["link_to_q1"] = {"q1_total_cost_yuan": q1["cost_total_yuan"],
                          "q1_shortage_units": q1["unmet_units"]}
    info["seed"] = seed
    info["seed_note"] = "问题 2 为确定性 MILP，输入完全来自 q1_summary.json，不依赖随机数。"
    (out_dir / "q2_summary.json").write_text(json.dumps(info, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    print("问题2 求解完成：人工成本 %.2f 元 | 延期 %.1f 件 | 人·班合计 %d | %s"
          % (info["cost_labor_yuan"], sum(info["delay_units"].values()),
             sum(info["manshift_used"].values()), info["problem_size"]))
    return info


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    C.ensure_dirs()
    run()
