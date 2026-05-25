#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" High-resolution 3D layout

Snippet for dense 3D figure layout and colorbar placement.

Original txt: 画图/3d/新建 文本文档 (5).txt
"""

# This file is a reusable snippet; it expects variables from the caller context.

# ===== 创建画布和 3D 坐标轴（主体尽量占满） =====
fig = plt.figure(figsize=(6, 8), dpi=300)

# [left, bottom, width, height]，都是 0~1 的相对坐标
ax = fig.add_axes(
    [0.05, 0.05, 0.70, 0.90],    # 主体：左 5%，宽 70%，高 90%
    projection='3d',
    proj_type='ortho'
)

# ===== 这里是你原来的画桶 + 画切片代码 =====
# add_outer_shell(...)
# for k in range(n_layers):
#     ...
#     ax.add_collection3d(poly)
# =========================================

# 盒子比例和视角（按你现在的来，只是示意）
ax.set_box_aspect([1.0, 1.0, 2.5])   # z 轴略拉高一点
ax.set_axis_off()
ax.view_init(elev=20, azim=15)
ax.dist = 6                          # 拉近一点“镜头”，主体会更大一些

# ===== 单独开一个轴专门放 colorbar =====
from matplotlib.cm import ScalarMappable
sm = ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])

# 色条的轴：紧贴右侧，细长一点
cax = fig.add_axes([0.80, 0.18, 0.03, 0.64])  # 左 80%，宽 3%，高 64%
cbar = fig.colorbar(sm, cax=cax)
cbar.set_label('Relative bias / %', rotation=270, labelpad=15)

# ===== 保存高分辨率 PNG =====
fig.savefig('png/bias_3d.png', dpi=600, bbox_inches='tight')
plt.close(fig)