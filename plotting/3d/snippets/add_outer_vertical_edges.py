#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 3D outer vertical edges

Snippet for drawing vertical lines only along the outside boundary.

Original txt: 画图/3d/新建 文本文档 (2).txt
"""

# This file is a reusable snippet; it expects variables from the caller context.

# 先把每一层的顶点都存起来，后面连竖线要用
layer_verts = []   # 每层：dict[(j,i)] -> verts

for k in range(n_layers):
    z = k * dz
    arr = bias_layers[k]
    alpha_k = alpha_by_layer[k]

    this_layer = {}

    for j in range(height):
        for i in range(width):

            # 0：没有组件，跳过
            if conf[j, i] == 0 or mask[j, i] == 0:
                continue

            # 计算这个方块中心坐标
            xc = (i - (width - 1) / 2.0) * pitch
            yc = ((height - 1) / 2.0 - j) * pitch

            verts = square_vertices(xc, yc, z, pitch)
            this_layer[(j, i)] = verts  # 记录这一层这个方格的四个顶点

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

    layer_verts.append(this_layer)

# ======================================================================
# 下面这段是“只在外围方格的外围顶点画竖线”
# ======================================================================

# 辅助函数：判断某个顶点是不是“外侧顶点”
def is_outer_vertex(j, i, vidx, mask, height, width):
    """
    vidx: 0,1,2,3 对应 square_vertices 返回的四个点：
          0: 左下(SW), 1: 右下(SE), 2: 右上(NE), 3: 左上(NW)
    逻辑：该顶点关联的两条边（例如 SW 对西边+南边），
          如果这两条边两侧都有组件，则认为是内部顶点；否则是外侧顶点。
    """
    def exists(jj, ii):
        return (0 <= jj < height) and (0 <= ii < width) and (mask[jj, ii] != 0)

    if vidx == 0:        # SW -> 西边(i-1) & 南边(j+1)
        west  = exists(j,   i-1)
        south = exists(j+1, i)
        return not (west and south)
    elif vidx == 1:      # SE -> 东边(i+1) & 南边(j+1)
        east  = exists(j,   i+1)
        south = exists(j+1, i)
        return not (east and south)
    elif vidx == 2:      # NE -> 东边(i+1) & 北边(j-1)
        east  = exists(j,   i+1)
        north = exists(j-1, i)
        return not (east and north)
    elif vidx == 3:      # NW -> 西边(i-1) & 北边(j-1)
        west  = exists(j,   i-1)
        north = exists(j-1, i)
        return not (west and north)
    else:
        return False

# 先找出“外围方格”（周围至少有一个方向是空的）
boundary_cells = []
for j in range(height):
    for i in range(width):
        if mask[j, i] == 0:
            continue

        # 只要上下左右有一个是空的/出界，就是外围方格
        is_edge_cell = False
        for dj, di in [(1,0),(-1,0),(0,1),(0,-1)]:
            jj, ii = j + dj, i + di
            if not (0 <= jj < height and 0 <= ii < width) or mask[jj, ii] == 0:
                is_edge_cell = True
                break

        if is_edge_cell:
            boundary_cells.append((j, i))

# 现在只对“外围方格”的“外侧顶点”画竖线
for (j, i) in boundary_cells:
    for k in range(n_layers - 1):
        v1 = layer_verts[k].get((j, i))
        v2 = layer_verts[k+1].get((j, i))
        if v1 is None or v2 is None:
            continue

        for vidx in range(4):
            # 只连外围顶点
            if not is_outer_vertex(j, i, vidx, mask, height, width):
                continue

            x = [v1[vidx][0], v2[vidx][0]]
            y = [v1[vidx][1], v2[vidx][1]]
            z = [v1[vidx][2], v2[vidx][2]]

            ax.plot(x, y, z,
                    color=(0.55, 0.55, 0.55, 0.8),  # 颜色/透明度你可以自己调
                    linewidth=0.7)