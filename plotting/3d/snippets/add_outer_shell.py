#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 3D outer shell

Function for drawing a translucent outer shell around a core mask.

Original txt: 画图/3d/新建 文本文档 (4).txt
"""

# This file is a reusable snippet; it expects variables from the caller context.

from mpl_toolkits.mplot3d.art3d import Poly3DCollection

def add_outer_shell(ax, mask, pitch, n_layers, dz_vis,
                    edge_color=(0.4, 0.4, 0.4, 0.9),
                    face_alpha=0.10):
    """
    根据 mask 的外缘，在 z ∈ [z_bottom, z_top] 范围内画一圈包壳墙。
    - mask == 0: 外部，不画
    - mask != 0: 有组件，参与外围判断
    """
    height, width = mask.shape

    # 包壳沿 z 方向的范围：略高/略低于最上/最下层，看起来更像一个桶
    z_bottom = -0.5 * dz_vis
    z_top = (n_layers - 1 + 0.5) * dz_vis

    # 预先算好每个组件中心的四个平面顶点（只要 xy）
    corners_xy = {}
    for j in range(height):
        for i in range(width):
            if mask[j, i] == 0:
                continue
            xc = (i - (width - 1) / 2.0) * pitch
            yc = ((height - 1) / 2.0 - j) * pitch
            verts = square_vertices(xc, yc, 0.0, pitch)  # z=0，只用 xy
            corners_xy[(j, i)] = verts

    def has_fuel(jj, ii):
        """判断邻居是不是在芯区内（mask!=0）"""
        return (0 <= jj < height) and (0 <= ii < width) and (mask[jj, ii] != 0)

    shell_quads = []

    for j in range(height):
        for i in range(width):
            if mask[j, i] == 0:
                continue

            verts = corners_xy[(j, i)]

            # 注意 square_vertices 顺序：0:SW, 1:SE, 2:NE, 3:NW

            # 西侧，邻居为空：画一块墙（SW-NW）
            if not has_fuel(j, i - 1):
                x1, y1, _ = verts[0]  # SW
                x2, y2, _ = verts[3]  # NW
                shell_quads.append([
                    (x1, y1, z_bottom),
                    (x2, y2, z_bottom),
                    (x2, y2, z_top),
                    (x1, y1, z_top),
                ])

            # 东侧，邻居为空：画一块墙（SE-NE）
            if not has_fuel(j, i + 1):
                x1, y1, _ = verts[1]  # SE
                x2, y2, _ = verts[2]  # NE
                shell_quads.append([
                    (x1, y1, z_bottom),
                    (x2, y2, z_bottom),
                    (x2, y2, z_top),
                    (x1, y1, z_top),
                ])

            # 南侧（j+1），邻居为空：画一块墙（SW-SE）
            if not has_fuel(j + 1, i):
                x1, y1, _ = verts[0]  # SW
                x2, y2, _ = verts[1]  # SE
                shell_quads.append([
                    (x1, y1, z_bottom),
                    (x2, y2, z_bottom),
                    (x2, y2, z_top),
                    (x1, y1, z_top),
                ])

            # 北侧（j-1），邻居为空：画一块墙（NW-NE）
            if not has_fuel(j - 1, i):
                x1, y1, _ = verts[3]  # NW
                x2, y2, _ = verts[2]  # NE
                shell_quads.append([
                    (x1, y1, z_bottom),
                    (x2, y2, z_bottom),
                    (x2, y2, z_top),
                    (x1, y1, z_top),
                ])

    if shell_quads:
        shell = Poly3DCollection(
            shell_quads,
            facecolors=(1.0, 1.0, 1.0, face_alpha),  # 灰白半透明包壳
            edgecolors=edge_color,                   # 包壳轮廓线
            linewidths=0.6,
        )
        ax.add_collection3d(shell)