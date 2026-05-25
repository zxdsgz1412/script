#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" Token-wise bias reader

Function for reading layer bias data as token streams with `N` as NaN.

Original txt: 画图/3d/新建 文本文档 (6).txt
"""

# This file is a reusable snippet; it expects variables from the caller context.

import numpy as np

def read_bias_info(info_file, mask, layers_conf):
    """
    新版读取函数：
    - 每一层的数据视为一维序列，只填到 mask == 1 的格子里
    - info 文件中：
        * 可以有空行、以 '!' 开头的注释行
        * 每一层的数据可以写在一行或多行，只要按顺序给出即可
        * 用一行以 'END' 开头的行作为该层结束
        * 数值里可以出现 'N'，表示这一格不画颜色，后面用灰色显示
    """

    mask = np.asarray(mask, dtype=int)
    height, width = mask.shape
    n_layers = layers_conf

    # 这一层里真正要填数据的格子：mask == 1（正常组件）
    data_pos = [(j, i) for j in range(height) for i in range(width)
                if mask[j, i] == 1]
    n_cells = len(data_pos)

    bias_layers = []
    cur_tokens = []   # 暂存当前层所有 token

    def flush_one_layer(tokens, layer_id):
        """把当前层的 token 写入一个 2D 数组"""
        arr = np.full((height, width), np.nan, dtype=float)

        if not tokens:
            print(f"[Warn] layer {layer_id}: no data tokens, all NaN.")
            return arr

        if len(tokens) < n_cells:
            print(f"[Warn] layer {layer_id}: need {n_cells} values, "
                  f"got {len(tokens)}; tail cells keep NaN.")
        elif len(tokens) > n_cells:
            print(f"[Warn] layer {layer_id}: extra {len(tokens)-n_cells} "
                  f"values ignored.")
            tokens = tokens[:n_cells]

        for idx, (j, i) in enumerate(data_pos):
            if idx >= len(tokens):
                break
            t = tokens[idx]
            if t.upper() == 'N':
                # N -> NaN，后面画图时用灰色
                arr[j, i] = np.nan
            else:
                arr[j, i] = float(t)

        return arr

    # ------- 逐行解析 info 文件 -------
    with open(info_file, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()

            # 空行
            if not line:
                continue
            # 注释行
            if line.lstrip().startswith("!"):
                continue
            # 层结束
            if line.upper().startswith("END"):
                if cur_tokens:
                    layer_id = len(bias_layers) + 1
                    arr = flush_one_layer(cur_tokens, layer_id)
                    bias_layers.append(arr)
                    cur_tokens = []
                continue

            # 正常数据行：允许 Tab，多空格
            parts = line.replace("\t", " ").split()
            cur_tokens.extend(parts)

    # 文件最后一层如果没有写 END，也尝试再冲一次
    if cur_tokens:
        layer_id = len(bias_layers) + 1
        arr = flush_one_layer(cur_tokens, layer_id)
        bias_layers.append(arr)

    if len(bias_layers) != n_layers:
        print(f"[Warn] conf 中层数 = {n_layers}，info 中实际读到 {len(bias_layers)} 层")

    return bias_layers