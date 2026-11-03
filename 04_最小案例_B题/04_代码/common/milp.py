#!/usr/bin/env python3
"""线性/混合整数规划的最小构建器：把"按名字写约束"的模型翻译成 scipy.optimize.milp。

目的：让 solve_q*.py 里的模型写法贴近建模报告的数学式，
并保证变量名与约束标签可被 check.py 复核（变量名即结果表的列名）。
求解器：SciPy 内置 HiGHS（scipy.optimize.milp），无需外部商业求解器。
"""
from __future__ import annotations

import time
from typing import Dict, Optional

import numpy as np
import scipy.optimize as so
from scipy.sparse import coo_matrix

INF = float("inf")


def z(v, nd: int = 4) -> float:
    """规整求解器输出的极小值与负零，避免结果表出现 -0.0 之类的假数值。"""
    v = float(v)
    if abs(v) < 1e-9:
        v = 0.0
    return round(v, nd)


class Model:
    """最小化 sum(cost_j * var_j)，约束为 lo <= A x <= hi（区间任一端可为 ±inf）。"""

    def __init__(self, sense: str = "min"):
        if sense != "min":
            raise ValueError("本构建器只支持最小化目标；最大化请对目标取负。")
        self.names = []
        self.pos: Dict[str, int] = {}
        self.lb, self.ub, self.integ, self.cost = [], [], [], []
        self.rows = []            # (系数dict, lo, hi)
        self.row_labels = []

    # ---------- 变量 ----------
    def var(self, name: str, lb: float = 0.0, ub: float = INF,
            integer: bool = False, cost: float = 0.0) -> int:
        if name in self.pos:
            raise ValueError("变量名重复：%s" % name)
        self.pos[name] = len(self.names)
        self.names.append(name)
        self.lb.append(lb)
        self.ub.append(ub)
        self.integ.append(1 if integer else 0)
        self.cost.append(cost)
        return self.pos[name]

    def add_cost(self, name: str, coef: float) -> None:
        self.cost[self.pos[name]] += coef

    # ---------- 约束 ----------
    def con(self, coeffs: Dict[str, float], lo: float = -INF, hi: float = INF,
            label: str = "") -> None:
        for nm in coeffs:
            if nm not in self.pos:
                raise KeyError("约束引用了未定义变量：%s" % nm)
        self.rows.append((coeffs, lo, hi))
        self.row_labels.append(label)

    # ---------- 组装 ----------
    def _matrix(self):
        n, mm = len(self.names), len(self.rows)
        A = np.zeros((mm, n))
        bl = np.empty(mm)
        bu = np.empty(mm)
        for r, (coeffs, lo, hi) in enumerate(self.rows):
            for name, c in coeffs.items():
                A[r, self.pos[name]] = c
            bl[r], bu[r] = lo, hi
        return coo_matrix(A), bl, bu

    def n_vars(self) -> int:
        return len(self.names)

    def n_cons(self) -> int:
        return len(self.rows)

    # ---------- 求解 ----------
    def solve(self, relaxed: bool = False, time_limit: Optional[float] = None,
              gap: float = 1e-4, allow_time_limit: bool = False) -> "Solution":
        A, bl, bu = self._matrix()
        c = np.asarray(self.cost, dtype=float)
        integ = np.zeros(len(self.names)) if relaxed else np.asarray(self.integ)
        bounds = so.Bounds(np.asarray(self.lb, dtype=float), np.asarray(self.ub, dtype=float))
        opts = None
        if not relaxed:
            opts = {"mip_rel_gap": float(gap)}
            if time_limit is not None:
                opts["time_limit"] = float(time_limit)
        t0 = time.time()
        res = so.milp(c=c, constraints=so.LinearConstraint(A, bl, bu),
                      integrality=integ, bounds=bounds, options=opts)
        elapsed = time.time() - t0
        hit_limit = int(res.status) == 1
        if int(res.status) != 0 and not (hit_limit and allow_time_limit):
            raise RuntimeError("求解失败（status=%s）：%s" % (res.status, res.message))
        extra = {}
        for k in ("mip_gap", "mip_dual_bound", "mip_node_count"):
            try:
                if k in res and res[k] is not None:
                    extra[k] = float(res[k])
            except (TypeError, ValueError):
                pass
        x = dict(zip(self.names, np.asarray(res.x, dtype=float)))
        return Solution(model=self, x=x, obj=float(res.fun), relaxed=relaxed, elapsed=elapsed,
                        status=int(res.status), hit_time_limit=hit_limit, extra=extra,
                        n_int=0 if relaxed else int(np.sum(self.integ)))


class Solution:
    def __init__(self, model, x, obj, relaxed, elapsed, status, hit_time_limit, extra, n_int):
        self.model = model
        self.x = x
        self.obj = obj
        self.relaxed = relaxed
        self.elapsed = elapsed
        self.status = status
        self.hit_time_limit = hit_time_limit
        self.extra = extra
        self.n_int = n_int

    @property
    def abs_gap(self):
        v = self.extra.get("mip_gap")
        return None if v is None else float(v)

    @property
    def rel_gap(self):
        """相对最优性间隙：优先用对偶界现算（HiGHS 的 mip_gap 在本版本给出绝对间隙的替代值，不可靠）。"""
        if self.dual_bound is not None:
            denom = abs(self.obj) if abs(self.obj) > 1e-12 else 1.0
            return (self.obj - self.dual_bound) / denom
        v = self.extra.get("mip_gap")
        if v is None:
            return None
        denom = abs(self.obj) if abs(self.obj) > 1e-12 else 1.0
        return float(v) / denom

    @property
    def dual_bound(self):
        v = self.extra.get("mip_dual_bound")
        return None if v is None else float(v)

    def value(self, name: str) -> float:
        """取变量值；把求解器的极小残差与负零规整为 0，避免下游出现 -0.0。"""
        v = float(self.x[name])
        return 0.0 if abs(v) < 1e-9 else v

    def rounded(self, name: str, nd: int = 6) -> float:
        return round(self.value(name), nd)

    def report_size(self) -> str:
        return ("变量 %d（整数 %d）｜约束 %d｜耗时 %.2fs｜status=%d｜rel_gap=%s｜节点=%s" % (
            self.model.n_vars(), self.n_int, self.model.n_cons(), self.elapsed, self.status,
            "n/a" if self.rel_gap is None else "%.2e" % self.rel_gap,
            "n/a" if "mip_node_count" not in self.extra else int(self.extra["mip_node_count"])))
