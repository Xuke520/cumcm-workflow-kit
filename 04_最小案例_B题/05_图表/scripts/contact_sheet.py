#!/usr/bin/env python3
"""核验用：把 05_图表/pdf 下所有图的 PNG 预览拼成一页 contact sheet。

输出 05_图表/核验/contact_sheet.pdf 与同名 PNG，供逐张目视核验（重叠、越界、字号、图例）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figcommon as F                                        # noqa: E402


def main() -> None:
    F.setup()
    base = F.here().parent if (F.here().parent / "png_preview").exists() else F.here()
    pngs = sorted((base / "png_preview").glob("fig_*.png"))
    if not pngs:
        raise SystemExit("png_preview 下没有图片，请先运行各 fig_*.py")
    n = len(pngs)
    ncols = 3
    nrows = (n + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(11.0, 3.4 * nrows))
    axes = list(np.ravel([axes]))
    for ax, p in zip(axes, pngs):
        ax.imshow(mpimg.imread(p))
        ax.set_title(p.stem, fontsize=9)
        ax.axis("off")
    for ax in axes[n:]:
        ax.axis("off")
    fig.tight_layout()
    out_dir = F.here().parent / "核验" if (F.here().parent.name == "05_图表") else F.here() / "核验"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "contact_sheet.pdf", format="pdf")
    fig.savefig(out_dir / "contact_sheet.png", dpi=190)
    plt.close(fig)
    print("contact sheet 输出：%s（%d 张图）" % (out_dir / "contact_sheet.pdf", n))


if __name__ == "__main__":
    main()
