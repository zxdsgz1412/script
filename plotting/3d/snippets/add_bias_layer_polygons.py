#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 3D bias layer polygons

Snippet for adding colored bias polygons to a 3D Matplotlib axis.

Original txt: 画图/3d/新建 文本文档.txt
"""

# This file is a reusable snippet; it expects variables from the caller context.

for k in range(n_layers):
    z = k * dz
    arr = bias_layers[k]
    alpha_k = alpha_by_layer[k]

    for j in range(height):
        for i in range(width):

            # 0：没有组件，跳过
            if conf[j, i] == 0 or mask[j, i] == 0:
                continue

            # 计算这个方块中心坐标
            xc = (i - (width - 1) / 2.0) * pitch
            yc = ((height - 1) / 2.0 - j) * pitch

            verts = square_vertices(xc, yc, z, pitch)

            # --- 根据 mask 区分颜色 ---
            if mask[j, i] == 2:
                # 只要结构，不关心偏差的格子：浅灰色
                face = (0.93, 0.93, 0.93, alpha_k)
            else:
                # 正常组件：按偏差着色
                val = float(arr[j, i])
                cr, cg, cb, _ = cmap(norm(val))
                face = (cr, cg, cb, alpha_k)

            poly = Poly3DCollection(
                [verts],
                facecolors=[face],
                edgecolors=(0.8, 0.8, 0.8, 0.6),  # 细淡边框
                linewidths=0.12,
                alpha=alpha_k,
            )
            ax.add_collection3d(poly)