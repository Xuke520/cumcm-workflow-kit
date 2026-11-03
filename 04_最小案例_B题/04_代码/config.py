#!/usr/bin/env python3
"""集中管理路径、随机种子与题给/派生参数。

所有求解脚本只从本模块取数；本模块再把口径交给 `02_数据/派生/derived_params.json`，
使"数据口径"成为单一来源（见 02_数据/数据口径表.md）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]                 # 项目目录 04_最小案例_B题
CODE_DIR = Path(__file__).resolve().parent


def _pick(candidates):
    """在完整项目目录与支撑材料包目录两种布局下都能找到路径。"""
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


DATA_DIR = ROOT / "02_数据"
DERIVED_DIR = _pick([ROOT / "02_数据" / "派生", ROOT / "data"])
RESULTS_DIR = _pick([CODE_DIR / "results", ROOT / "results"])
PARAMS_FILE = DERIVED_DIR / "derived_params.json"
PANEL_FILE = DERIVED_DIR / "clean_daily.csv"
FIG_DIR = ROOT / "05_图表"

SEED = 20260901            # 全流程主种子（场景抽样、基准随机方案）
SEED_LIST = [20260901, 20260902, 20260903, 20260904, 20260905]   # 重复试验用
N_SCENARIOS = 12           # 问题 3 的场景数（SAA），灵敏度里扫描 6/12/20/30
HORIZON_DAYS = 7           # 规划期：5 个工作日 + 2 个周末日（题面问题 3）
TOL = 1e-6                 # 约束与目标一致性判定容差（件 / 元）

# ---- 求解预算：8 秒与 40 秒预算的目标值相差 0.003%（见 04_代码/灵敏度.md）----
MIP_GAP_TOL = 1e-3         # 请求 HiGHS 的相对间隙
Q3_TIME_LIMIT = 8.0        # 问题 3 两阶段 MILP 的时间预算（秒）
Q3_SWEEP_TIME_LIMIT = 6.0  # 灵敏度扫描中每个点的时间预算（秒）

WAREHOUSES: List[str] = ["W1", "W2", "W3"]
SHIFTS: List[int] = [1, 2, 3]


def _load_params() -> dict:
    if not PARAMS_FILE.exists():
        raise FileNotFoundError(
            "缺少 %s，请先运行 python 02_数据/clean.py" % PARAMS_FILE)
    return json.loads(PARAMS_FILE.read_text(encoding="utf-8"))


P = _load_params()

# ---- 题给参数（与题面 (P1)-(P11) 一一对应；数值也写进 02_数据/数据口径表.md）----
C_TRANSPORT: Dict[str, float] = P["transport_cost"]          # (P4) 元/件
PENALTY: Dict[str, float] = P["warehouse_penalty"]           # (P6) 元/件
WAGE: Dict[str, float] = P["wage_person_hour"]               # (P7) 元/人时
HOLDING: Dict[str, float] = P["holding_cost"]                # (P9) 元/件·日
CAP_STORE: Dict[str, float] = P["capacity_units"]            # (P5) 件
CAP_CENTER: float = P["daily_center_capacity_units"]         # (P1) 件/日
TRUCK_CAP: float = P["truck_capacity_units"]                 # (P2) 件/趟
TRIP_FIXED: float = P["trip_fixed_cost"]                     # (P2) 元/趟
DELAY_PENALTY: float = P["delay_penalty"]                    # (P8) 元/件
SHIFT_HOURS: float = P["shift_hours"]                        # 班次时长
DEADLINE_RATIO: List[float] = P["shift_deadline_ratio"]      # 问题 2 累计履约比例
MAX_STAFF: int = P["max_staff_per_shift"]                    # (P7) 人/班次
MAX_TRIPS_PER_SHIFT_LINK = 2                                 # (P3) 趟/(班次,仓)
MAX_TRIPS_PER_DAY_LINK = 3                                   # 由 (P1)+(P2) 推得：ceil(3000/1200)=3
MAX_MANSHIFT_PER_DAY = int(MAX_STAFF) * len(SHIFTS)          # 人·班/日 上限 = 12 x 3 = 36

# ---- 数据派生参数（来源：附件回归与分位数，见 清洗日志.md）----
BETA: Dict[str, float] = {w: P["regression"][w]["beta_person_hours_per_unit"] for w in WAREHOUSES}
ALPHA: Dict[str, float] = {w: P["regression"][w]["alpha_person_hours"] for w in WAREHOUSES}
UNITS_PER_MANSHIFT: Dict[str, float] = {w: SHIFT_HOURS / BETA[w] for w in WAREHOUSES}
DESIGN_DEMAND: Dict[str, float] = P["design_demand_p95"]

# ---- 问题 3 需求分布（留出期之前 30 个日期，按日期类型分组）----
DIST = {w: {"weekday": (P["dist_stats"][w]["recent_weekday"]["mean"],
                        P["dist_stats"][w]["recent_weekday"]["std"]),
            "holiday": (P["dist_stats"][w]["recent_holiday"]["mean"],
                        P["dist_stats"][w]["recent_holiday"]["std"])}
        for w in WAREHOUSES}
DIST_ALL = {w: {"weekday": (P["dist_stats"][w]["weekday_clean"]["mean"],
                            P["dist_stats"][w]["weekday_clean"]["std"]),
                "holiday": (P["dist_stats"][w]["holiday"]["mean"],
                            P["dist_stats"][w]["holiday"]["std"])}
            for w in WAREHOUSES}

HOLDOUT_DATES: List[str] = P["holdout_dates"]


def load_panel():
    import pandas as pd
    if not PANEL_FILE.exists():
        raise FileNotFoundError("缺少 %s，请先运行 python 02_数据/clean.py" % PANEL_FILE)
    return pd.read_csv(PANEL_FILE, dtype={"date": str, "warehouse_id": str})


def ensure_dirs() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def _selftest() -> None:
    """口径自检：参数缺失或量级不合理时立即报错，避免带病求解。"""
    problems = []
    for w in WAREHOUSES:
        if not (0.005 < BETA[w] < 0.2):
            problems.append("beta(%s)=%s 不在合理区间" % (w, BETA[w]))
        if not (0 < DESIGN_DEMAND[w] <= CAP_STORE[w] * 1.2):
            problems.append("设计需求(%s)=%s 与仓容不匹配" % (w, DESIGN_DEMAND[w]))
    if problems:
        raise ValueError("; ".join(problems))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _selftest()
    print("口径自检通过")
    print("设计日需求 (件):", DESIGN_DEMAND, "合计 %.1f" % sum(DESIGN_DEMAND.values()))
    print("中心仓日运力 (件):", CAP_CENTER)
    print("单位拣货工时 beta (人时/件):", {w: round(BETA[w], 6) for w in WAREHOUSES})
    print("每人班产能 (件):", {w: round(UNITS_PER_MANSHIFT[w], 2) for w in WAREHOUSES})
    print("场景分布 (均值, 标准差):", DIST)
