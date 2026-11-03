#!/usr/bin/env python3
"""成图共用设置：中文字体、最小字号、版心宽度对齐、输出目录解析。

约定（见 05_图表/图录.md）：
  * 字体 SimHei，正文字号 9 pt，最小文字 8.5 pt；
  * 图的天然宽度按 LaTeX 插入宽度设定（0.72*16 cm = 4.54 in，0.95*16 cm = 5.98 in），
    缩放因子为 1.0，因此图内字号即标注字号，不会出现缩到版心后小于 8 pt 的情况；
  * 图内不放论文大标题（题注由 LaTeX 生成）；
  * 输出矢量 PDF（pdf.fonttype=42，文字可检索），另存 PNG 预览用于目视核验。
"""
from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                # noqa: E402

SMALL_W, SMALL_H = 4.54, 3.30      # 对应 \\paperfig{0.72}
WIDE_W, WIDE_H = 5.98, 3.60        # 对应 \\paperfig{0.95}


def setup() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["SimHei", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "font.size": 9.0,
        "axes.titlesize": 9.5,
        "axes.labelsize": 9.0,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.5,
        "figure.titlesize": 9.5,
        "lines.linewidth": 1.2,
        "axes.linewidth": 0.8,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "grid.linestyle": "--",
    })


def _pick(cands):
    for c in cands:
        if c.exists():
            return c
    return None


def here() -> Path:
    return Path(__file__).resolve().parent


def results_dir() -> Path:
    root = here().parents[1]
    d = _pick([root / "04_代码" / "results", here().parent / "results", root / "results"])
    if d is None:
        raise FileNotFoundError("找不到 results/ 目录，请先运行 run_all.py")
    return d


def data_dir() -> Path:
    root = here().parents[1]
    d = _pick([root / "02_数据" / "派生", root / "data", here().parent / "data"])
    if d is None:
        raise FileNotFoundError("找不到派生数据目录")
    return d


def out_dirs():
    """返回 (pdf 目录, png 预览目录, LaTeX 图片目录)；不存在则创建。"""
    root = here().parents[1]
    if here().parent.name == "05_图表":          # 完整项目布局：05_图表/scripts -> 05_图表
        base = here().parent
    else:                                        # 支撑材料包布局：figures/ 目录自身
        base = here()
    pdf_dir = base / "pdf"
    png_dir = base / "png_preview"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = None
    for cand in (root / "07_排版" / "figures", here().parent / "figures"):
        if cand.exists():
            tex_dir = cand
            break
    return pdf_dir, png_dir, tex_dir


def save(fig, name: str) -> None:
    pdf_dir, png_dir, tex_dir = out_dirs()
    fig.savefig(pdf_dir / ("%s.pdf" % name), format="pdf")
    fig.savefig(png_dir / ("%s.png" % name), dpi=300)
    if tex_dir is not None:
        shutil.copy2(pdf_dir / ("%s.pdf" % name), tex_dir / ("%s.pdf" % name))
    print("已输出 %s.pdf -> %s%s" % (name, pdf_dir,
                                     "（并复制到 %s）" % tex_dir if tex_dir else ""))
    plt.close(fig)


def draw_box(ax, x, y, w, h, text, fc="#eef3fa", ec="#34558b", fs=8.5, lw=0.8):
    """在轴坐标(0-1)画一个文本框；用 text+bbox 实现，尺寸随文字自适应，不会压线。"""
    ax.text(x + w / 2.0, y + h / 2.0, text, ha="center", va="center", fontsize=fs,
            transform=ax.transAxes, zorder=3,
            bbox=dict(boxstyle="round,pad=0.42", fc=fc, ec=ec, lw=lw))


def draw_arrow(ax, x0, y0, x1, y1, text=None, fs=8.5, color="#34558b"):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), xycoords="axes fraction",
                textcoords="axes fraction", arrowprops=dict(arrowstyle="-|>", color=color,
                                                            lw=0.9, shrinkA=2, shrinkB=2), zorder=2)
    if text:
        ax.text((x0 + x1) / 2.0, (y0 + y1) / 2.0, text, ha="center", va="center",
                fontsize=fs, color="#22303f", transform=ax.transAxes, zorder=3,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.85))


def canvas(figsize):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.grid(False)
    return fig, ax
