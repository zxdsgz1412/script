#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" Excel clipboard heatmap

Create a clipped heatmap from an Excel matrix copied to the clipboard.

Original txt: 画图/mc.txt
"""

# excel_heatmap_clipboard_v3.py
# 用法：Excel 选中矩阵 -> Ctrl+C -> 运行本脚本
# 依赖：numpy, pandas, matplotlib

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ====== 可调参数 ======
cmap_name = "coolwarm"     # 颜色图
decimals = 3               # 小数位
cell_size_inch = 0.34      # 每格边长(英寸)
max_fig_inch = (16, 9)     # 最大图尺寸限制(宽,高)
annotate_pref = "auto"     # 'all' | 'edge' | 'none' | 'auto'
min_font_px = 7            # 小于该像素则不标注
dpi = 300

# ====== 1) 从剪贴板读取 Excel 选区 ======
try:
    df = pd.read_clipboard(sep="\t", header=None)
except Exception as e:
    raise SystemExit(f"读取剪贴板失败：{e}\n请先在 Excel 中复制一块区域再运行脚本。")

# 空白->NaN；无法转为数值的也变 NaN
df = df.replace(r"^\s*$", np.nan, regex=True)
df = df.replace(["NA", "NaN", "nan", "#N/A"], np.nan)
for c in df.columns:
    df[c] = pd.to_numeric(df[c], errors="coerce")

# ====== 2) 自动裁掉四周全空的留白（内部 NaN 保留） ======
def crop_outer_empty(a: np.ndarray) -> np.ndarray:
    mask = np.isfinite(a)
    if not mask.any():
        return a  # 全空，后面会报错
    rows_any = mask.any(axis=1)
    cols_any = mask.any(axis=0)
    r0, r1 = np.argmax(rows_any), len(rows_any) - np.argmax(rows_any[::-1])
    c0, c1 = np.argmax(cols_any), len(cols_any) - np.argmax(cols_any[::-1])
    return a[r0:r1, c0:c1]

data = df.to_numpy(dtype=float)
data = crop_outer_empty(data)
if not np.isfinite(data).any():
    raise SystemExit("选区内没有任何数值；请确认复制的是包含数字的区域。")

rows, cols = data.shape

# ====== 3) 图尺寸与字号自适应 ======
W = min(cols * cell_size_inch, max_fig_inch[0])
H = min(rows * cell_size_inch, max_fig_inch[1])
cell_px = (W / cols) * dpi
font_px = max(min_font_px, int(cell_px * 0.27))
font_pt = font_px * 72.0 / dpi

# 注释模式
if annotate_pref == "auto":
    annotate_mode = "edge" if cell_px < 45 else "all"
else:
    annotate_mode = annotate_pref

# ====== 4) 色标范围（分位抑制极端） ======
finite = data[np.isfinite(data)]
vmin = np.nanpercentile(finite, 5)
vmax = np.nanpercentile(finite, 95)
if not np.isfinite(vmin) or not np.isfinite(vmax) or vmin >= vmax:
    vmin, vmax = float(np.nanmin(finite)), float(np.nanmax(finite))

# ====== 5) 绘图 ======
fig, ax = plt.subplots(figsize=(W, H), dpi=dpi)
ax.set_facecolor("white")

ma = np.ma.masked_invalid(data)
im = ax.imshow(ma, cmap=plt.get_cmap(cmap_name), vmin=vmin, vmax=vmax, origin="upper")

# 白色网格 + 粗黑外框
for x in range(cols + 1):
    ax.axvline(x - 0.5, color="white", linewidth=1.0)
for y in range(rows + 1):
    ax.axhline(y - 0.5, color="white", linewidth=1.0)
ax.add_patch(plt.Rectangle((-0.5, -0.5), cols, rows, fill=False, edgecolor="black", linewidth=2.0))

ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect("equal")

# 只在“有效区域边缘”打印的判定
valid = np.isfinite(data)
def on_edge(i, j):
    up    = (i-1 < 0) or (not valid[i-1, j])
    down  = (i+1 >= rows) or (not valid[i+1, j])
    left  = (j-1 < 0) or (not valid[i, j-1])
    right = (j+1 >= cols) or (not valid[i, j+1])
    return up or down or left or right

# 数值标注
fmt = "{:." + str(decimals) + "f}"
do_annot = (annotate_mode != "none") and (cell_px >= min_font_px * 1.2)
if do_annot:
    for i in range(rows):
        for j in range(cols):
            if not valid[i, j]:
                continue
            if annotate_mode == "edge" and not on_edge(i, j):
                continue
            ax.text(j, i, fmt.format(data[i, j]),
                    ha="center", va="center", fontsize=font_pt, color="black")

# 颜色条
cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
cbar.set_label("Relative Power", rotation=90)

plt.tight_layout()
plt.savefig("excel_heatmap.png", bbox_inches="tight")
plt.show()
print(f"Saved: excel_heatmap.png | cropped shape = {rows}x{cols}, annotate = {annotate_mode}, font ≈ {font_pt:.1f} pt")