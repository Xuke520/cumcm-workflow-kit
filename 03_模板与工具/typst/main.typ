// 全国大学生数学建模竞赛（CUMCM）论文模板 · Typst 备选
// 对齐《论文格式规范（2026 年修订稿）》：承诺书页 + 编号专用页 + 摘要页起页码 +
// 正文无目录且不超过 30 页 + 参考文献之前放 AI 工具使用声明 + 附录页数不限。
//
// 验证状态：本包在制作机上未安装 typst，此模板未做本机编译验证。
// 使用前先跑一次：typst compile main.typ main.pdf  并按 03_模板与工具/模板说明.md 的清单目视核验。

#let is-print = true          // 交电子版时改成 false：承诺书与编号页不输出，首页变摘要页

#set text(font: ("SimSun", "Noto Serif CJK SC"), size: 12pt, lang: "zh", region: "cn")
#set par(justify: true, first-line-indent: (amount: 2em, all: true), leading: 0.85em)
#set page(paper: "a4", margin: (x: 2.5cm, y: 2.5cm))
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => {{
  set text(font: "SimHei", size: 14pt, weight: "bold")
  v(1em)
  it
}}
#show heading.where(level: 2): it => {{
  set text(font: "SimHei", size: 12pt, weight: "bold")
  v(0.8em)
  it
}}
#show figure.caption: set text(size: 10.5pt, font: "SimSun")
#set figure(placement: auto)

// ---------- 纸质版前两页：不参与页码 ----------
#set page(numbering: none)

#align(center)[#text(font: "SimHei", size: 16pt)[承 诺 书]]
#v(1em)
本人作为参赛队成员，郑重承诺：

#enumerate([
  遵守竞赛规则与章程，独立完成后参赛作品的建模、求解与写作;,
  论文中使用的他人成果、数据与资料均已按规定标注来源;,
  如实说明人工智能工具的使用情况，未隐瞒、未作虚假声明;,
  提交内容不含参赛者身份、所在学校与赛区信息（承诺书与编号专用页除外）;,
  违反上述承诺时，接受组委会按规则处理;,
])

#v(2em)
队员签名：#h(3em) line(length: 3.5em) #h(1em) line(length: 3.5em) #h(1em) line(length: 3.5em)

#v(1em)
指导教师签名：#h(2em) line(length: 5em) #h(3em) 日期：#h(1em) line(length: 3em)

#pagebreak()

#align(center)[#text(font: "SimHei", size: 16pt)[编号专用页]]
#v(1.5em)
#table(
  columns: (8em, 10em),
  stroke: 0.5pt + black,
  [赛题号], [＃＃＃＃＃],
  [队伍编号], [＃＃＃＃＃],
  [参赛单位（由赛区填写）], [＃＃＃＃＃],
)
#v(1em)
#text(size: 10.5pt)[本页仅用于赛区登记与论文编号，不参与页码编号，不出现在提交的电子版论文中。]

// ---------- 摘要专用页：页码从这里 = 1 ----------
#set page(numbering: "1")
#counter(page).update(1)

#align(center)[#text(font: "SimHei", size: 15pt)[请填写论文题目]]
#v(0.8em)
#align(center)[#text(font: "SimHei", size: 13pt)[摘\ 要]]
#v(0.4em)

此处为摘要正文占位。摘要按连续段落写四件事：研究对象与核心问题；每个小问用了什么模型、
怎么求解、关键结果的数值与单位；检验与灵敏度得到的主要结论；模型的优点与适用性。
摘要原则上不超过一页，不含图表与文献标注。

#v(0.6em)
#text(font: "SimHei")[关键词：]关键词一；关键词二；关键词三

#pagebreak()

// ---------- 正文（规范明确要求不要目录） ----------
= 问题重述
== 问题背景
用 3–6 句写出题目给定的现实背景与约束条件。

== 需要解决的问题
逐条列出各小问要交付的结果。

= 问题分析
说明每问的数学实质与小问之间的依赖关系，并给出技术路线图。

#figure(
  image("figures/roadmap.png", width: 90%),
  caption: [技术路线与求解流程（占位）],
) <fig-roadmap>

= 模型假设与符号说明
= 数据与预处理
= 问题一的模型建立与求解
= 问题二的模型建立与求解
= 问题三的模型建立与求解
= 灵敏度分析与模型检验
= 模型评价与推广

// ---------- AI 工具使用声明：位置固定在参考文献之前 ----------
#set heading(numbering: none)
#heading[AI 工具使用声明]

未使用 AI 工具时保留下一行；使用则改用第二行并填写真实用途。

本参赛队在竞赛过程中未使用任何AI工具。
// 本参赛队在竞赛过程中使用了AI工具，主要用于【简要用途，如语言润色、代码调试等】，详细使用情况见支撑材料。

#heading[参考文献]
#text(size: 10.5pt)[
1. 作者. 书名[M]. 版本. 出版地: 出版者, 出版年: 起止页码. \
2. 作者. 题名[J]. 刊名, 年, 卷(期): 起止页码. \
3. 作者. 题名[D]. 保存地点: 保存单位, 年份. \
4. 作者. 题名[EB/OL]. (更新日期)[引用日期]. 可用地址.
]

// ---------- 附录 ----------
#pagebreak()
#heading[附录 A\quad 支撑材料文件清单]

支撑材料单独打包（RAR/ZIP，不超过 20 MB），含可运行源程序、自查数据、中间结果与
《AI工具使用详情.pdf》（声明使用 AI 时必交）。包内文件同样受匿名约束。

#heading[附录 B\quad 源程序]

```python
from pathlib import Path
import solve_q1, solve_q2, solve_q3

SEED = 20260901
OUT = Path("results"); OUT.mkdir(exist_ok=True)

def main() -> None:
    for mod in (solve_q1, solve_q2, solve_q3):
        mod.run(seed=SEED, out_dir=OUT)

if __name__ == "__main__":
    main()
```
