#!/usr/bin/env python3
"""阶段门控台账：登记产物、计算指纹、控制放行。

cumcm-workflow 工作流要求每完成一个阶段就停下等用户审核。
本脚本维护 <项目>/阶段台账/gates.json，记录每个阶段的状态与产物指纹，
使"是否已放行"成为机器可查的事实，而不是依赖模型的记忆。

用法:
  python stage_gate.py init    --project <项目目录>
  python stage_gate.py close   --project <项目目录> --stage 3 --artifacts a.md,b.md --summary "..."
  python stage_gate.py approve --project <项目目录> --stage 3 --note "用户回复：通过"
  python stage_gate.py revise  --project <项目目录> --stage 3 --note "用户要求重算灵敏度"
  python stage_gate.py next    --project <项目目录>
  python stage_gate.py verify  --project <项目目录>
  python stage_gate.py status  --project <项目目录>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

STAGES = {
    0: "赛前准备与工具链自检",
    1: "赛题获取与选题决策、题面逐句拆解",
    2: "数据与附件审计、口径冻结",
    3: "建模方案与选型、假设与检验设计",
    4: "求解实现与结果验证",
    5: "图表与结构图",
    6: "论文写作（含摘要、参考文献、AI 声明）",
    7: "排版与格式合规（页数/页码/匿名/体积）",
    8: "审计（数值一致性、文献、AI 痕迹、格式）",
    9: "交付与提交（论文+支撑材料+AI 详情）",
}

PENDING, CLOSED, APPROVED, REVISING = "pending", "closed", "approved", "revising"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def ledger_path(project: Path) -> Path:
    return project / "阶段台账" / "gates.json"


def load(project: Path) -> dict:
    p = ledger_path(project)
    if not p.exists():
        raise SystemExit(f"台账不存在：{p}\n请先运行 init。")
    return json.loads(p.read_text(encoding="utf-8"))


def save(project: Path, data: dict) -> None:
    p = ledger_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def file_fingerprint(path: Path) -> str:
    """对单个文件或目录取内容指纹。目录按相对路径排序后逐个哈希。"""
    if not path.exists():
        return "MISSING"
    h = hashlib.sha256()
    if path.is_file():
        h.update(path.read_bytes())
        return h.hexdigest()[:16]
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        h.update(str(f.relative_to(path)).replace("\\", "/").encode("utf-8"))
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def resolve(project: Path, rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else (project / p)


def cmd_init(args) -> int:
    project = Path(args.project).resolve()
    project.mkdir(parents=True, exist_ok=True)
    p = ledger_path(project)
    if p.exists() and not args.force:
        print(f"台账已存在，未覆盖：{p}")
        return 0
    data = {
        "project": str(project),
        "created_at": now(),
        "current_stage": 0,
        "stages": {
            str(i): {
                "index": i,
                "name": name,
                "status": PENDING,
                "artifacts": [],
                "fingerprints": {},
                "summary": "",
                "closed_at": None,
                "approved_at": None,
                "note": "",
            }
            for i, name in STAGES.items()
        },
    }
    save(project, data)
    print(f"已初始化门控台账：{p}")
    print(f"共 {len(STAGES)} 个阶段，当前应从阶段 0 开始。")
    return 0


def cmd_close(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    key = str(args.stage)
    st = data["stages"][key]
    if st["status"] == APPROVED:
        print(f"警告：阶段 {args.stage} 已放行，现重新登记为待审核（视为返工）。")
    arts = [a.strip() for a in (args.artifacts or "").split(",") if a.strip()]
    if not arts:
        raise SystemExit("必须用 --artifacts 指定至少一个产物路径（逗号分隔）。")
    missing = []
    fps = {}
    for a in arts:
        fp = file_fingerprint(resolve(project, a))
        if fp == "MISSING":
            missing.append(a)
        fps[a] = fp
    # 产物缺失时不改动台账：登记一个不存在的产物会让门控形同虚设。
    if missing:
        print(f"阶段 {args.stage}（{st['name']}）登记失败，以下产物不存在：")
        for m in missing:
            print(f"  ! {m}")
        print("\n请先生成这些产物，再重新运行 close。台账未改动。")
        return 1

    st.update(
        status=CLOSED,
        artifacts=arts,
        fingerprints=fps,
        summary=args.summary or "",
        closed_at=now(),
        approved_at=None,
        note="",
    )
    data["current_stage"] = args.stage
    save(project, data)

    print(f"阶段 {args.stage}（{st['name']}）已登记为待审核。")
    for a in arts:
        print(f"  - {a}  [{fps[a]}]")
    print("\n下一步：向用户输出审核请求并停止执行，等用户放行后再运行 approve。")
    return 0


def cmd_approve(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    key = str(args.stage)
    st = data["stages"][key]
    if st["status"] == PENDING:
        raise SystemExit(f"阶段 {args.stage} 尚未 close，不能放行。")
    # 放行前检查产物是否被改动
    changed = [
        a
        for a, fp in st.get("fingerprints", {}).items()
        if file_fingerprint(resolve(project, a)) != fp
    ]
    if changed:
        print("检测到产物在登记后被改动，请先确认是否属于返工：")
        for c in changed:
            print(f"  ! {c}")
        return 2
    st.update(status=APPROVED, approved_at=now(), note=args.note or "")
    data["current_stage"] = args.stage
    save(project, data)
    nxt = args.stage + 1
    if nxt in STAGES:
        print(f"阶段 {args.stage}（{st['name']}）已放行。")
        print(f"可进入阶段 {nxt}：{STAGES[nxt]}")
    else:
        print(f"阶段 {args.stage} 已放行。全部阶段完成。")
    return 0


def cmd_revise(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    key = str(args.stage)
    st = data["stages"][key]
    st.update(status=REVISING, approved_at=None, note=args.note or "")
    data["current_stage"] = args.stage
    save(project, data)
    print(f"阶段 {args.stage}（{st['name']}）已标记为返工中。")
    print("修正后重新运行 close 登记产物，并再次向用户请求审核。")
    return 0


def cmd_next(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    for i in sorted(STAGES):
        st = data["stages"][str(i)]
        if st["status"] != APPROVED:
            print(f"下一个待处理阶段：{i} - {st['name']}（当前状态：{st['status']}）")
            if st["status"] == CLOSED:
                print("该阶段产物已登记但未放行，必须先取得用户审核确认。")
            elif st["status"] == REVISING:
                print("该阶段正在返工，修正后重新 close。")
            else:
                print("该阶段尚未开始。")
            return 0 if st["status"] != CLOSED else 3
    print("全部阶段已放行，项目可交付。")
    return 0


def cmd_verify(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    problems = []
    for i in sorted(STAGES):
        st = data["stages"][str(i)]
        for a, fp in st.get("fingerprints", {}).items():
            cur = file_fingerprint(resolve(project, a))
            if cur != fp:
                problems.append(
                    f"阶段 {i} 产物变动：{a}（登记 {fp} → 现在 {cur}）"
                )
    if problems:
        print("检测到以下产物与登记指纹不一致：")
        for p in problems:
            print(f"  ! {p}")
        print("\n请停下并向用户确认：按新产物继续，还是回退到该阶段重做。")
        return 2
    print("所有已登记产物指纹一致，未检测到漂移。")
    return 0


def cmd_status(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    print(f"项目：{data.get('project')}")
    print(f"{'阶段':<4}{'名称':<34}{'状态':<10}{'产物数':<7}放行时间")
    print("-" * 90)
    for i in sorted(STAGES):
        st = data["stages"][str(i)]
        print(
            f"{i:<6}{st['name']:<34}{st['status']:<10}"
            f"{len(st.get('artifacts', [])):<9}{st.get('approved_at') or '-'}"
        )
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="cumcm-workflow 阶段门控台账")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="初始化台账")
    p.add_argument("--project", required=True)
    p.add_argument("--force", action="store_true", help="覆盖已存在的台账")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("close", help="登记阶段产物，状态转为待审核")
    p.add_argument("--project", required=True)
    p.add_argument("--stage", type=int, required=True, choices=sorted(STAGES))
    p.add_argument("--artifacts", required=True, help="产物相对路径，逗号分隔")
    p.add_argument("--summary", default="")
    p.set_defaults(func=cmd_close)

    p = sub.add_parser("approve", help="用户放行后标记阶段通过")
    p.add_argument("--project", required=True)
    p.add_argument("--stage", type=int, required=True, choices=sorted(STAGES))
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("revise", help="标记阶段为返工中")
    p.add_argument("--project", required=True)
    p.add_argument("--stage", type=int, required=True, choices=sorted(STAGES))
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_revise)

    p = sub.add_parser("next", help="显示下一个未放行阶段")
    p.add_argument("--project", required=True)
    p.set_defaults(func=cmd_next)

    p = sub.add_parser("verify", help="检查已登记产物是否被改动")
    p.add_argument("--project", required=True)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("status", help="打印全部阶段状态")
    p.add_argument("--project", required=True)
    p.set_defaults(func=cmd_status)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())