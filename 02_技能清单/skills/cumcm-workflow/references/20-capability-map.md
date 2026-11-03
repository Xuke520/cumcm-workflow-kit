# 技能映射与取舍

本包共 32 个技能目录：30 个由本科国赛通用能力保留，2 个为国赛专属新增。

## 一、按阶段取用

| 阶段 | 首选 | 备选 / 辅助 |
|---|---|---|
| G0 环境与赛前准备 | `env-doctor` | `cumcm-workflow`、`cumcm-problem-guide`（规则与时间轴） |
| G1 读题与选题 | `problem-translator` | `problem-restatement`、`problem-analysis-checker`、`cumcm-problem-guide` |
| G2 数据审计 | `analysis-modeling` | `shared-norms`、`coding-visualization` |
| G3 建模选型 | `cumcm-problem-guide`（模型适用条件速查） | `modeling-ideas`、`assumption-checker`、`modeling-workflow` |
| G4 编程求解 | `coding-visualization` | `solution-checker`、`scientific-figures` |
| G5 图表 | `figure-templates` | `diagram-drawio`、`scientific-figures` |
| G6 论文写作 | `paper-writing` | `academic-writing`、`abstract-checker`、`deai-humanizer`、`cite-assistant` |
| G7 排版 | `03_模板与工具/latex/` | `typst-guide`（Typst 备选）、`format-checker` |
| G8 审计 | `aigc-auditor`、`format-checker` | `citation-appendix-checker`、`symbol-checker`、`modeling-review`、`paper-reviewer` |
| G9 交付与提交 | `final-verifier` | `ai-usage-disclosure`、`modeling-review` |

## 二、新增的两个国赛专属技能

| 技能 | 内容 | 为什么必须有 |
|---|---|---|
| `cumcm-workflow` | G0–G9 门控工作流与阶段细则 | 研究生赛主控的页数、模板、提交物与 AI 规定都不同，不能复用 |
| `cumcm-problem-guide` | 2026 规则清单、题型内核、评阅要点、74 小时时间轴、模型适用条件速查 | 把"必须先确认规则"的部分集中管理，改动只需改这一处 |

## 三、跨技能引用已核对

- `modeling-workflow` 原来指向模型字典，现改为 `cumcm-problem-guide` 的模型适用条件速查；
- `problem-translator` 已去掉研究生赛专属的"降维理解层"，只保留 CUMCM 逐句翻译与 A–E 信号库，并显式声明遇到研究生赛题目时停止套用国赛假设；
- `paper-reviewer` 的研究生赛校准样本已移除，只保留 2022–2025 年 CUMCM 十四个题型的校准记录；
- `modeling-review` 保留研究生赛的**识别提示**（发现论文属于研赛时提醒口径不同），这是刻意保留的边界提醒，不是引用。

## 四、未收录项

见 `02_技能清单/未包含技能说明.md`：研究生赛主控与决策树、338 篇研究生赛论文索引、5713 条模型字典（8.6 MB）、图像生成技能（含 10.8 MB 二进制）、成图模板原始高分辨率预览。原因是赛事口径不同或体积过大，不影响本包流程完整跑通。

## 五、调用方式

- 支持技能机制的工具：把 `02_技能清单/skills/` 放进技能根目录，或直接读取对应 `SKILL.md`；
- 不支持时：每个技能就是一份 Markdown 手册，按章节执行；`scripts/`、`references/`、`assets/` 都是普通文件；
- **路径不要写死**：不同机器上技能根目录可能不同，以实际磁盘为准。
