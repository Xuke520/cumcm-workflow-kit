#!/usr/bin/env python3
"""生成示例附件 demand_daily.csv（人工生成数据，非真实运营记录）。

本脚本存在的目的：让示范案例的"数据"本身也可复现。真实赛题的附件由组委会下发，
不存在这种生成脚本；因此本文件属于教学示例的一部分，不属于建模流程。

运行：
    python 02_数据/gen_attachment.py
输出：
    01_赛题/附件/demand_daily.csv        附件原件（生成后视为只读）
    02_数据/原始/demand_daily.csv        与附件逐字节相同的只读副本

数据生成规则（固定种子 20260901）：
    基准需求 base = (W1 950, W2 1300, W3 700) 件
    增长趋势 trend = 1 + 0.0015 * 日序号（90 天内约 +13.4%）
    日类型修正 = 1 + 0.15 * is_holiday + 0.06 * high_temp_flag
    需求 demand ~ Normal(基准*修正, 0.05 * 期望值)，取整并截断到 >= 50
    工时 labor = alpha_i + beta_i * demand + Normal(0, 0.04 * beta_i * demand)
    车次 trips = clip(round(demand / 1200 + 小噪声), 1, 4)

按国赛数据审计的常见情形，另行注入可规则的识别与修复的录入问题（见 inject_defects）。
"""
from __future__ import annotations

import csv
import hashlib
import shutil
from datetime import date, timedelta
from pathlib import Path

import numpy as np

SEED = 20260901
ROOT = Path(__file__).resolve().parents[1]
ATTACH = ROOT / "01_赛题" / "附件" / "demand_daily.csv"
RAW_COPY = ROOT / "02_数据" / "原始" / "demand_daily.csv"

START = date(2026, 6, 1)
N_DAYS = 90
WAREHOUSES = ("W1", "W2", "W3")
BASE = {"W1": 950.0, "W2": 1300.0, "W3": 700.0}
ALPHA = {"W1": 6.0, "W2": 7.0, "W3": 5.0}
BETA = {"W1": 0.030, "W2": 0.026, "W3": 0.034}

HEADER = ["date", "warehouse_id", "demand_units", "labor_hours",
          "truck_trips", "is_holiday", "high_temp_flag"]


def build_rows(rng):
    rows = []
    for k in range(N_DAYS):
        d = START + timedelta(days=k)
        hol = 1 if d.weekday() >= 5 else 0
        hot = 1 if rng.random() < 0.10 else 0
        trend = 1.0 + 0.0015 * k
        for w in WAREHOUSES:
            mu = BASE[w] * (1.0 + 0.15 * hol + 0.06 * hot) * trend
            dem = int(round(max(50.0, rng.normal(mu, 0.05 * mu))))
            lab = ALPHA[w] + BETA[w] * dem + rng.normal(0.0, 0.04 * BETA[w] * dem)
            trips = int(np.clip(round(dem / 1200.0 + rng.normal(0.0, 0.3)), 1, 4))
            rows.append([d.isoformat(), w, dem, round(float(lab), 2), trips, hol, hot])
    return rows


def inject_defects(rows, rng):
    """注入 6 类录入问题：缺失、负值、量级错误、越界、日期格式、完全重复行。"""
    n = len(rows)
    idx = rng.permutation(n)

    # 1) demand_units 缺失 6 处
    for j in idx[0:6]:
        rows[j][2] = ""
    # 2) labor_hours 缺失 3 处（避开 demand 已缺失的行，便于展示不同填补规则）
    picked = 0
    for j in idx[6:30]:
        if rows[j][3] != "" and rows[j][2] != "":
            rows[j][3] = ""
            picked += 1
        if picked == 3:
            break
    # 3) demand_units 负值 2 处
    neg_done = 0
    for j in idx[30:60]:
        if rows[j][2] != "":
            rows[j][2] = -120 if neg_done == 0 else -75
            neg_done += 1
        if neg_done == 2:
            break
    # 4) 量级录入错误 1 处（应为 1000 上下，录成 5 位数）
    for j in idx[60:90]:
        if rows[j][2] != "" and not isinstance(rows[j][2], str):
            rows[j][2] = 98765
            break
    # 5) truck_trips 越界 1 处（物理上限 4 趟）
    for j in idx[90:120]:
        if isinstance(rows[j][4], int) and rows[j][4] <= 4:
            rows[j][4] = 8
            break
    # 6) 日期格式不一致 1 处（斜杠分隔）
    for j in idx[120:150]:
        rows[j][0] = rows[j][0].replace("-", "/")
        break
    # 7) 完全重复行 2 条
    dup1 = list(rows[idx[150]])
    dup2 = list(rows[idx[151]])
    dup1[0] = rows[idx[150]][0]
    dup2[0] = rows[idx[151]][0]
    rows.append(dup1)
    rows.append(dup2)
    return rows


def main() -> None:
    rng = np.random.default_rng(SEED)
    rows = build_rows(rng)
    rows = inject_defects(rows, rng)

    ATTACH.parent.mkdir(parents=True, exist_ok=True)
    with ATTACH.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)

    RAW_COPY.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ATTACH, RAW_COPY)

    def sha(p: Path) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()

    print("附件已生成：", ATTACH.name, "行数 =", len(rows), "（含表头外数据行）")
    print("SHA-256 附件 :", sha(ATTACH))
    print("SHA-256 原始副本:", sha(RAW_COPY))
    print("两者一致 :", sha(ATTACH) == sha(RAW_COPY))


if __name__ == "__main__":
    main()
