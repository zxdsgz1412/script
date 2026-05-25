#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" TVSM polynomial evaluator

Extract polynomial coefficients and evaluate them over tabular inputs.

Original txt: tvsm.txt
"""

import re
import numpy as np
import pandas as pd
from collections import defaultdict

# ========== 用户配置 ==========

txt_path = "input.txt"         # 原始txt文件路径
output_csv = "y_vectors.csv"   # 输出文件名

# 严格标识符列表（整词匹配）
identifiers = ["K(TM)", "NFC_VE", "ABC_XYZ"]  # 例子，可按需增减
case_insensitive = False

# x 向量（统一用于计算 y）
x_values = np.linspace(0, 1, 51)  # 示例：0~1 共51个点
coeff_order = "asc"  # "asc": a0 + a1*x + a2*x^2,  "desc": numpy.polyval风格

# ==============================

# 正则匹配数字（支持科学计数法）
num_re = re.compile(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?')

def extract_numbers(line):
    return [float(x) for x in num_re.findall(line)]

def evaluate_poly(coeffs, x, order="asc"):
    if order == "asc":
        coeffs = list(reversed(coeffs))
    return np.polyval(coeffs, x)

def find_identifier_blocks(lines, identifiers):
    blocks = defaultdict(list)
    ident_set = {i.lower(): i for i in identifiers} if case_insensitive else {i: i for i in identifiers}

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].strip()
        tokens = re.split(r'[\s,:;()\[\]<>|/\\]+', line)
        for token in tokens:
            match = None
            if case_insensitive:
                if token.lower() in ident_set:
                    match = ident_set[token.lower()]
            else:
                if token in ident_set:
                    match = ident_set[token]
            if match:
                blocks[match].append(i)
        i += 1
    return blocks

def extract_coefficients(lines, blocks):
    all_coeffs = defaultdict(list)
    for ident, positions in blocks.items():
        for pos in positions:
            i = pos + 1
            n = len(lines)
            # 寻找“相同行”块
            same_lines = []
            while i < n and lines[i].strip() != "":
                same_lines.append(lines[i].strip())
                i += 1
            # 找重复行
            repeated = [l for l in same_lines if same_lines.count(l) >= 2]
            if not repeated:
                continue
            rep_line = repeated[0]
            # 找出重复行最后一次出现的位置
            last_idx = None
            for j in range(pos + 1, n):
                if lines[j].strip() == rep_line:
                    last_idx = j
                else:
                    break
            # 下一行是系数行
            if last_idx is not None and last_idx + 1 < n:
                coeff_line = lines[last_idx + 1].strip()
                coeffs = extract_numbers(coeff_line)
                if coeffs:
                    all_coeffs[ident].append(coeffs)
    return all_coeffs

def main():
    with open(txt_path, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    blocks = find_identifier_blocks(lines, identifiers)
    coeff_data = extract_coefficients(lines, blocks)

    if not coeff_data:
        print("未找到任何拟合系数，请检查标识符或文件格式。")
        return

    x = np.asarray(x_values)
    df = pd.DataFrame({"x": x})

    for ident, coeff_sets in coeff_data.items():
        for idx, coeffs in enumerate(coeff_sets):
            y = evaluate_poly(coeffs, x, coeff_order)
            df[f"{ident}_set{idx+1}"] = y

    df.to_csv(output_csv, index=False, float_format="%.12g")
    print(f"✅ 拟合结果已保存至 {output_csv}")

if __name__ == "__main__":
    main()