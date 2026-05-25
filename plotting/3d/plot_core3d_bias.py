#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 3D core bias plotter

Read core layout and bias data, then render a 3D bias plot.

Original txt: 画图/3d/plot_core3d_bias.txt
"""

import os
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import matplotlib.colors as mcolors


# ---------------------------------------------------------
# 1. 读取 core3d.conf：shape / layers / pitch / dz / conf / mask
# ---------------------------------------------------------
def read_core3d_conf(conf_file="core3d.conf"):
    """
    core3d.conf 示例：

    shape  rec
    layers 7
    pitch  1.0
    dz     3.0

    conf
    ...
    endconf

    mask
    ...
    endmask
    """

    if not os.path.exists(conf_file):
        raise FileNotFoundError(f"Config file not found: {conf_file}")

    shape = "rec"
    layers = 7
    pitch = 1.0
    dz = 1.0

    conf_lines = []
    mask_lines = []
    mode = None  # None / "conf" / "mask"

    with open(conf_file, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("!"):
                continue

            low = line.lower()

            # 区块切换
            if low.startswith("conf"):
                mode = "conf"
                continue
            if low.startswith("endconf"):
                mode = None
                continue
            if low.startswith("mask"):
                mode = "mask"
                continue
            if low.startswith("endmask"):
                mode = None
                continue

            # conf / mask 区块内部
            if mode == "conf":
                conf_lines.append([int(x) for x in line.split()])
                continue
            if mode == "mask":
                mask_lines.append([int(x) for x in line.split()])
                continue

            # 其它设置行
            parts = line.split()
            if len(parts) < 2:
                continue
            key = parts[0].lower()
            val = parts[1]

            if key == "shape":
                shape = val.lower()
            elif key == "layers":
                layers = int(val)
            elif key == "pitch":
                pitch = float(val)
            elif key == "dz":
                dz = float(val)

    if shape != "rec":
        raise ValueError("当前脚本仅支持矩形单元：shape 必须为 'rec'")

    if not conf_lines or not mask_lines:
        raise ValueError("config 文件中没有找到 conf 或 mask 区块")

    conf = np.array(conf_lines, dtype=int)
    mask = np.array(mask_lines, dtype=int)

    if conf.shape != mask.shape:
        raise ValueError(f"conf 形状 {conf.shape} 与 mask 形状 {mask.shape} 不一致")

    height, width = conf.shape
    return shape, layers, pitch, dz, conf, mask, height, width


# ---------------------------------------------------------
# 2. 读取 bias.info：多层相对偏差
#    （新的简化版，确保读全所有 !...END 块）
# ---------------------------------------------------------
def read_bias_layers(info_file="bias.info", expected_layers=7):
    """
    bias.info 格式（示例）：

    ! HPR activity_bias 1
    <15 行 15 列>
    END

    ! HPR activity_bias 2
    ...
    END
    ...
    """

    if not os.path.exists(info_file):
        raise FileNotFoundError(f"Bias info file not found: {info_file}")

    layers = []
    current_block = []

    with open(info_file, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")

            # 去掉首尾空白用于判断
            stripped = line.strip()
            if not stripped:
                continue

            # 新块开始
            if stripped.startswith("!"):
                if current_block:
                    layers.append(np.array(current_block, dtype=float))
                    current_block = []
                continue

            # 当前块结束
            if stripped.startswith("END"):
                if current_block:
                    layers.append(np.array(current_block, dtype=float))
                    current_block = []
                continue

            # 普通数据行
            # 去掉行尾可能的注释
            if "!" in line:
                line = line[: line.index("!")]
            tokens = line.split()
            if tokens:
                current_block.append(tokens)

    # 防止最后一个块没有 END 也能被读到
    if current_block:
        layers.append(np.array(current_block, dtype=float))

    if expected_layers is not None and len(layers) != expected_layers:
        print(f"Warning: expected {expected_layers} layers, got {len(layers)}")

    return layers


# ---------------------------------------------------------
# 3. 方形顶点
# ---------------------------------------------------------
def square_vertices(xc, yc, z, pitch):
    half = pitch / 2.0
    return [
        (xc - half, yc - half, z),
        (xc + half, yc - half, z),
        (xc + half, yc + half, z),
        (xc - half, yc + half, z),
    ]


# ---------------------------------------------------------
# 4. 3D 分层绘图（隐藏坐标轴 + 高精度 PNG）
# ---------------------------------------------------------
def plot_core3d_bias(conf, mask, bias_layers,
                     pitch, dz,
                     cmap_name="jet",
                     mask2_gray=True,
                     save_png=True,
                     png_dpi=600,
                     output_dir="png",
                     bias_info_file="bias.info"):

    n_layers = len(bias_layers)
    height, width = conf.shape

    # 每层尺寸检查
    for k, arr in enumerate(bias_layers):
        if arr.shape != conf.shape:
            raise ValueError(f"第 {k} 层 shape={arr.shape} 与 conf={conf.shape} 不一致")

    # colormap 范围：只统计 mask==1 的格子
    vals = []
    for arr in bias_layers:
        valid = (conf == 1) & (mask == 1)
        vals.extend(arr[valid])
    vals = np.array(vals, dtype=float)
    vmin, vmax = vals.min(), vals.max()

    cmap = plt.get_cmap(cmap_name)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)

    fig = plt.figure(figsize=(7, 9))
    ax = fig.add_subplot(111, projection="3d")

    # 关掉坐标轴与网格，只留色块 + colorbar
    ax.set_axis_off()
    ax.grid(False)

    # Z 方向拉长（第三个数越大，轴向越高）
    ax.set_box_aspect([1, 1, 2.5])

    # 逐层画
    for k in range(n_layers):
        z = k * dz
        arr = bias_layers[k]

        for j in range(height):
            for i in range(width):
                if conf[j, i] == 0:
                    continue
                if mask[j, i] == 0:
                    continue

                xc = (i - (width - 1) / 2.0) * pitch
                yc = ((height - 1) / 2.0 - j) * pitch

                verts = square_vertices(xc, yc, z, pitch)

                if mask[j, i] == 2 and mask2_gray:
                    color = (0.85, 0.85, 0.85, 1.0)  # 灰格
                else:
                    color = cmap(norm(float(arr[j, i])))

                poly = Poly3DCollection(
                    [verts],
                    facecolors=[color],
                    edgecolors="k",
                    linewidths=0.12,
                    alpha=0.97
                )
                ax.add_collection3d(poly)

    # 只保留 colorbar
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, shrink=0.7, pad=0.03)
    cbar.set_label("Relative bias / %", fontsize=13)

    plt.tight_layout()

    # 保存 PNG
    if save_png:
        os.makedirs(output_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(bias_info_file))[0]
        outpath = os.path.join(output_dir, f"{base}_3d.png")
        plt.savefig(outpath, dpi=png_dpi, bbox_inches="tight", pad_inches=0.05)
        print(f">>> PNG saved: {outpath}")

    plt.show()


# ---------------------------------------------------------
# 5. main
# ---------------------------------------------------------
if __name__ == "__main__":
    conf_file = "core3d.conf"
    bias_file = "bias.info"

    shape, layers_conf, pitch, dz, conf, mask, h, w = read_core3d_conf(conf_file)
    bias_layers = read_bias_layers(bias_file, expected_layers=layers_conf)

    print(f"shape={shape}, layers={layers_conf}, grid={h}x{w}, read {len(bias_layers)} layers")

    plot_core3d_bias(conf, mask, bias_layers,
                     pitch=pitch,
                     dz=dz,
                     cmap_name="jet",
                     mask2_gray=True,
                     save_png=True,
                     png_dpi=600,
                     output_dir="png",
                     bias_info_file=bias_file)