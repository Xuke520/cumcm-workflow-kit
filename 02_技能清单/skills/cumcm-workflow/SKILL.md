---
name: cumcm-workflow
description: 本科生全国大学生数学建模竞赛（高教社杯 CUMCM）端到端参赛工作流，十阶段门控（G0–G9）：赛前环境自检、赛题获取与选题、数据与附件审计、建模选型、编程求解、图表、论文写作、排版与格式合规、查重与 AIGC 痕迹审计、支撑材料与提交。每完成一阶段必须停下输出审核请求，等用户明确放行才进入下一阶段。用于按 2026 年论文格式规范与 AI 工具使用规定交付一份可提交的国赛论文；不用于华为杯等研究生数学建模竞赛（那类赛事用对应研究生赛技能包），也不用于零散数学题或单点问答。
when_to_use: 用户要求做国赛/CUMCM/高教社杯的完整论文流程、拿到国赛题面与附件要开工、或要按门控阶段推进建模到提交的全过程。
argument-hint: <赛题文件或题目编号，如 2026 B 题>
---

# 国赛十阶段门控工作流

## Overview

把一次国赛参赛拆成十个有明确交付物的阶段，每个阶段做完**必须停下**等用户审核放行，放行状态由脚本台账记录，不依赖模型记忆。规则口径全部对齐本科国赛（CUMCM），与研究生赛（华为杯等）在页数、模板、提交物与 AI 规定上不同，禁止混用。

## 三条铁律

1. **完成即停**：一阶段的交付物落盘后，立即输出审核请求并停止，不得自行进入下一阶段。
2. **未放行不动**：只有用户明确回复放行（如"通过""继续"）才推进；提出修改意见则回到该阶段返工并重新登记。
3. **产物可核查**：每阶段的每个数字、每张图、每段结论都必须能追溯到台账里的产物文件，未验证的信息标注"待确认"，不编造。

## 阶段表

| 阶段 | 目标 | 交付物 | 必读参考 | 主要技能 |
|---|---|---|---|---|
| G0 | 环境自检与项目初始化 | 工具链自检记录、项目目录、模板试编译 PDF | `references/10-stage-00-prep.md` | `env-doctor`、`cumcm-problem-guide` |
| G1 | 赛题获取与选题决策 | 三题对比结论、题面逐句翻译表、跨问联动图 | `references/11-stage-01-intake.md` | `problem-translator`、`problem-restatement` |
| G2 | 数据与附件审计 | 附件清单、字段口径表、清洗脚本与结果 | `references/12-stage-02-data.md` | `analysis-modeling`、`coding-visualization` |
| G3 | 建模方案与选型 | 建模报告（假设依据、目标、约束、求解与检验方案） | `references/13-stage-03-model.md` | `cumcm-problem-guide`、`modeling-ideas`、`assumption-checker` |
| G4 | 求解实现与结果验证 | 可运行代码、结果表、灵敏度与鲁棒性数据 | `references/14-stage-04-solve.md` | `coding-visualization`、`solution-checker` |
| G5 | 图表与结构图 | 数据图 PDF、技术路线与流程图 PDF、图录 | `references/15-stage-05-figure.md` | `figure-templates`、`scientific-figures`、`diagram-drawio` |
| G6 | 论文写作 | 大纲、正文分章、摘要、参考文献、AI 声明 | `references/16-stage-06-writing.md` | `paper-writing`、`academic-writing`、`abstract-checker` |
| G7 | 排版与格式合规 | 论文 PDF（页数/页码/匿名合规）、编译报告 | `references/17-stage-07-typeset.md` | `format-checker`、`typst-guide` |
| G8 | 审计与修订 | 审计报告（数值一致性、文献真实性、AI 痕迹、格式） | `references/18-stage-08-audit.md` | `aigc-auditor`、`deai-humanizer`、`citation-appendix-checker` |
| G9 | 交付与提交 | 论文 PDF、支撑材料包、`AI工具使用详情.pdf`、哈希登记、提交检查 | `references/19-stage-09-submit.md` | `final-verifier`、`ai-usage-disclosure` |

技能映射与取舍见 `references/20-capability-map.md`。

## 门控操作

台账脚本随本包提供（`03_模板与工具/scripts/stage_gate.py`）：

```bash
python stage_gate.py init    --project <项目目录>
python stage_gate.py close   --project <项目目录> --stage 3 --artifacts 03_建模/建模报告.md --summary "..."
python stage_gate.py approve --project <项目目录> --stage 3 --note "用户回复：通过"
python stage_gate.py revise  --project <项目目录> --stage 3 --note "用户要求补灵敏度"
python stage_gate.py next    --project <项目目录>
python stage_gate.py verify  --project <项目目录>
python stage_gate.py status  --project <项目目录>
```

审核请求的固定格式、合并与跳过规则、产物漂移处理见 `references/01-gate-protocol.md`。

## 项目目录

```text
<题目目录>/
├── 阶段台账/gates.json
├── 01_赛题/      题面原文、附件、选题对比
├── 02_数据/      清洗与派生数据、口径表
├── 03_建模/      建模报告与方案对比
├── 04_代码/      求解与成图代码、结果
├── 05_图表/      数据图与结构图 PDF
├── 06_论文/      大纲、分章草稿、摘要
├── 07_排版/      LaTeX 或 Typst 工程与 PDF
├── 08_审计/      审计报告与修订记录
└── 09_交付/      提交物、支撑材料包、登记与检查表
```

## 硬规则速查

条文以本包 `cumcm-problem-guide/references/rules-2026.md` 为准，其中最容易被忽略的六条：

1. 正文**不要目录**，且正文不超过 **30 页**；附录页数不限，但必须打印装订。
2. 页码从**摘要专用页**开始为 1，页脚中部；第 1 页承诺书、第 2 页编号专用页只存在于纸质版。
3. **电子版第一页必须是摘要页**：承诺书与编号页不得进电子版；论文是单个未压缩文件，PDF 或 Word，**≤ 20 MB**。
4. 支撑材料单独打包（RAR/ZIP，**≤ 20 MB**），含可运行代码、自查数据与中间结果。
5. 参考文献之前必须有 **AI 工具使用声明**，未使用也要声明；声明使用则支撑材料内必须有 `AI工具使用详情.pdf`。
6. 匿名范围覆盖摘要页、正文、附录与支撑材料：身份、学校、赛区信息不得出现在文字、图片、代码注释、文件名或文档属性中。

## 与研究生赛的边界

识别到 `中国研究生数学建模竞赛`、`全国研究生数学建模竞赛`、`华为杯` 或报名号封面、AI 工具使用详情单独提交的研赛要求时：**停止套用本工作流**，改用研究生赛技能包。两类赛事的模板、页数上限、提交文件构成与 AI 规定都不同，混用会直接造成格式违规。完整对照见 `01_全流程/国赛与华为杯差异.md`。

## Resources

- `references/01-gate-protocol.md`：门控协议与审核请求模板
- `references/10-…-19-….md`：G0–G9 各阶段的操作细则
- `references/20-capability-map.md`：本包技能映射与取舍
- 规则库：`../cumcm-problem-guide/references/rules-2026.md`
