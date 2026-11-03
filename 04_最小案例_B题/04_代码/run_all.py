#!/usr/bin/env python3
"""一键复现入口：清洗 -> 问题 1 -> 问题 2 -> 问题 3 -> 机器校验 -> 灵敏度 -> （可选）成图。

在完整项目目录里运行会做全部步骤；在支撑材料包（code/ 与 data/ 同级）里运行时，
清洗脚本不在包内，会自动跳过并复用 data/ 中已冻结的派生结果。

运行：
    python run_all.py                # 全流程（含灵敏度，约数分钟）
    python run_all.py --fast         # 跳过灵敏度，只出三问结果与校验
    python run_all.py --skip-figures --fast
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import config as C                                        # noqa: E402


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def find_clean():
    for cand in (C.DATA_DIR / "clean.py", C.ROOT / "02_数据" / "clean.py", C.CODE_DIR / "clean.py"):
        if cand.exists():
            return cand
    return None


def figure_scripts():
    """在项目布局与支撑材料包布局下寻找成图脚本目录。"""
    for cand in (C.ROOT / "05_图表" / "scripts", HERE.parent / "figures", C.FIG_DIR / "scripts"):
        if cand.exists() and any(cand.glob("fig_*.py")):
            return sorted(cand.glob("fig_*.py"))
    return []


def money(value: float) -> str:
    """四舍五入到两位；6207.025 的二进制表示会让 %.2f 显示成 6207.02。"""
    return str(Decimal(repr(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="示例 B 题全流程复现")
    ap.add_argument("--fast", action="store_true", help="跳过灵敏度实验")
    ap.add_argument("--skip-figures", action="store_true", help="跳过成图脚本")
    args = ap.parse_args(argv)

    t_all = time.time()
    C.ensure_dirs()
    print("=" * 72)
    print("步骤 0/5  环境：Python %s，numpy/scipy/pandas/matplotlib 见 requirements.lock.txt"
          % sys.version.split()[0])

    clean_path = find_clean()
    if clean_path is not None:
        print("步骤 1/5  数据清洗（%s）" % clean_path.name)
        t0 = time.time()
        _load_module(clean_path, "clean_mod").main()
        print("   耗时 %.1fs" % (time.time() - t0))
    else:
        print("步骤 1/5  数据清洗：包内未附 clean.py，复用 data/ 中已冻结的派生结果")
        if not C.PARAMS_FILE.exists():
            print("   FAIL 找不到派生参数文件 %s" % C.PARAMS_FILE)
            return 2

    print("步骤 2/5  问题 1（单日调运 MILP）")
    import solve_q1
    q1 = solve_q1.run(seed=C.SEED)

    print("步骤 3/5  问题 2（班次排班 MILP，输入取自问题 1）")
    import solve_q2
    q2 = solve_q2.run(seed=C.SEED)

    print("步骤 4/5  问题 3（两阶段随机规划 SAA，%d 场景 x %d 天）"
          % (C.N_SCENARIOS, C.HORIZON_DAYS))
    import solve_q3
    q3 = solve_q3.run(seed=C.SEED)

    print("步骤 5/5  机器校验（约束违反量与目标一致性）")
    import check
    rc = check.main()

    if not args.fast:
        print("步骤 +    灵敏度 / 鲁棒性 / 基准对比（多点重复求解，耗时较长）")
        import sensitivity
        sensitivity.main()

    if not args.skip_figures:
        scripts = figure_scripts()
        if scripts:
            print("步骤 +    成图脚本 %d 个" % len(scripts))
            for s in scripts:
                try:
                    _load_module(s, "fig_" + s.stem).main()
                except Exception as exc:                      # 成图失败不应毁掉整条复现链
                    print("   WARN 成图失败 %s：%s" % (s.name, exc))
        else:
            print("步骤 +    成图：未找到 05_图表/scripts（支撑材料包布局），跳过")

    print("=" * 72)
    print("摘要：问题1 总成本 %s 元（缺货 %.1f 件，发车 %d 趟）"
          % (money(q1["cost_total_yuan"]), sum(q1["unmet_units"].values()), q1["trips_total"]))
    print("      问题2 人工成本 %s 元（人·班 %d，延期 %.1f 件）"
          % (money(q2["cost_total_yuan"]), sum(q2["manshift_used"].values()), sum(q2["delay_units"].values())))
    print("      问题3 期望总成本 %s 元（安全库存 %s；样本外缺货占比 %.4f）"
          % (money(q3["cost_expected_total_yuan"]), q3["safety_stock_units"],
             q3["holdout_eval_random_plan"]["unmet_share"]))
    print("      机器校验返回码 %d（0=全部 PASS）；总耗时 %.1fs" % (rc, time.time() - t_all))
    print("      结果文件：%s" % ", ".join(sorted(p.name for p in C.RESULTS_DIR.glob("*"))))
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
