#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" Row-wise bias reader

Function for reading layer bias data according to mask rows.

Original txt: 画图/3d/新建 文本文档 (3).txt
"""

# This file is a reusable snippet; it expects variables from the caller context.

import numpy as np

def read_bias_info(info_file, mask, n_layers):
    """
    按 mask 的布局，从 info_file 中读取 n_layers 层偏差数据。
    每层的数据存成一个 2D 数组 (height, width)，最后返回 list[bias_layer].
    允许：
      - 中间有空列（多空格 / tab）
      - 空行（该行视为所有组件偏差 0）
      - 每层以 'END' 结束
    """
    height, width = mask.shape
    layers = []

    with open(info_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    idx = 0  # 当前读到的行号

    for k in range(n_layers):
        arr = np.zeros((height, width), dtype=float)

        # ---- 按 j=0..height-1 填这一层 ----
        for j in range(height):
            # 当前这一行需要填多少个数（mask>0 的格子数量）
            cols = [i for i in range(width) if mask[j, i] != 0]
            need = len(cols)

            # 完全没有组件的行：不占用 info 里的任何一行
            if need == 0:
                continue

            # 从文件中找到下一行“真的拿来填这一行数据”的行
            while idx < len(lines):
                raw = lines[idx]
                idx += 1
                line = raw.strip()

                # 跳过注释
                if line.startswith('!'):
                    continue

                # 碰到 END，说明这一层剩余行都是 0，直接退出
                if line.upper().startswith('END'):
                    # 回退一行，让外层吃 END
                    idx -= 1
                    break

                # 空行：视为这一行所有组件偏差 = 0（不再继续读这一行）
                if line == "":
                    break

                # 正常有内容的行：按空格/Tab 切分成数字
                tokens = line.replace('\t', ' ').split()
                if not tokens:
                    # 相当于空行
                    break

                vals = [float(t) for t in tokens]

                if len(vals) < need:
                    # 数不够，可以给个提示，但先按现有的填
                    # print(f"[Warn] layer {k}, row {j}: need {need} values, got {len(vals)}")
                    pass

                # 按 mask 中为 1/2 的位置，从左到右依次填入
                for n, i_col in enumerate(cols[:len(vals)]):
                    arr[j, i_col] = vals[n]

                break  # 这一行 j 填完，去填下一行 j

        # ---- 吃掉本层的 END 行（让 idx 跳到下一层起始处）----
        while idx < len(lines):
            line = lines[idx].strip()
            idx += 1
            if line.upper().startswith('END'):
                break
            # 不是 END 的行（空行 / 注释）就直接略过

        layers.append(arr)

    return layers