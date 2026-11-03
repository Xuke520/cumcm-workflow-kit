---
name: cumcm-problem-guide
description: 本科生全国大学生数学建模竞赛（高教社杯 CUMCM）的赛题与规则知识库。提供 2026 年论文格式规范与 AI 工具使用规定的硬规则清单、A/B/C/D/E 题型特征与套路、评阅要点与失分点、74 小时分工时间轴、常用模型适用条件速查。用于选题、读题、建模选型、写作前自查或排版交付前核对规则；不用于研究生赛（华为杯等），也不替代当年官方正式通知。
when_to_use: 用户询问国赛规则、页数/匿名/承诺书/AI 声明要求、题型判断、评阅打分点、赛中时间分配，或需要为某道国赛题选择模型并核对适用条件时。
---

# 国赛赛题与规则指南

## Overview

把国赛参赛过程中"必须先确认才能动手"的规则与经验集中成可检索的五份参考文件。所有条文的效力顺序是：**当年全国组委会正式通知 > 本赛区当年通知 > 本包参考文件**。任何与当年通知冲突之处，以通知为准并回改本文件。

## 使用方式

按当前任务只读需要的那一份：

| 现在要做的事 | 读哪份 |
|---|---|
| 核对格式红线、AI 声明与提交要求 | [references/rules-2026.md](references/rules-2026.md) |
| 判断题目属于哪类题型、该问什么 | [references/problem-types.md](references/problem-types.md) |
| 知道评阅老师看什么、哪里会掉分 | [references/review-criteria.md](references/review-criteria.md) |
| 安排 74 小时内的分工与里程碑 | [references/timeline-74h.md](references/timeline-74h.md) |
| 为候选模型核对假设、数据要求、检验与缺陷 | [references/model-fit-checklist.md](references/model-fit-checklist.md) |

## 三条判定纪律

1. **赛事判定优先于内容判定**：只有题面出现 `全国大学生数学建模竞赛`、`高教社杯`、`CUMCM` 或按《全国大学生数学建模竞赛论文格式规范》提交时才套用本文件。华为杯等研究生赛的页数、模板、提交口径与国赛不同，不得混用。
2. **规则以条文为准，不以经验为准**：页数上限、页码起点、承诺书与编号页是否进电子版、AI 声明位置这类问题必须回到 `rules-2026.md` 的条文回答，不要凭往年印象。
3. **不臆造当年细节**：提交客户端、命名规则、查重阈值、赛区附加要求等年度细节若本包未给出确定条文，标注"待确认"并提示查看当年通知，不编造。

## 与其他技能协作

- 读题逐句拆解 → `problem-translator`
- 生成全篇方案与候选模型对比 → `modeling-ideas`
- 赛题分析与建模报告 → `analysis-modeling`
- 各阶段门控交付与放行 → `cumcm-workflow`

## Resources

- `references/rules-2026.md`：2026 年修订稿硬规则（纸质版、电子版、支撑材料、匿名、参考文献、AI 规定、违规后果）
- `references/problem-types.md`：A/B/C/D/E 题型特征、常见数据形态、可迁移的建模骨架
- `references/review-criteria.md`：评阅要点、分项权重经验、十个高频失分点
- `references/timeline-74h.md`：三天分工、并行策略、必须留出的收尾时间块
- `references/model-fit-checklist.md`：30 类常用模型的适用条件、数据要求、检验方法与禁忌点
