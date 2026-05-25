#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" TVSM coefficient fitter

Read fitted coefficients and calculate polynomial values for Excel outputs.

Original txt: tvsm_nihe.txt
"""

import numpy as np
import pandas as pd
import re

def extract_coefficients(txt_file_path, target_identifiers, long_str_pattern=r'={20,}'):
    """
    从txt文件中提取多项式拟合系数（支持科学计数法和无空格分隔）
    支持每个标识符下提取多套系数，且遇到新标识符时立即终止当前标识符的处理

    参数:
        txt_file_path: txt文件路径
        target_identifiers: 目标标识符列表
        long_str_pattern: 长字符串的正则表达式模式

    返回:
        包含元组的列表，每个元组为(标识符, 系数列表, 序号)，序号表示该标识符下的第n套系数
    """
    identifier_coefficients = []
    current_identifier = None  # 当前匹配的标识符
    current_set_index = 0  # 记录当前标识符下的系数套数
    in_target_section = False  # 是否处于目标标识符区域内
    found_long_string = False  # 是否找到长字符串行

    # 支持科学计数法的正则表达式
    coeff_pattern = r'[-+]?\d+\.?\d*[eE][-+]?\d+|[-+]?\d+\.?\d*'

    with open(txt_file_path, 'r') as file:
        for line in file:
            stripped_line = line.strip()

            # 遇到任何目标标识符时（包括新的和当前的）
            if stripped_line in target_identifiers:
                # 如果是新的标识符（与当前处理的不同）
                if stripped_line != current_identifier:
                    # 终止当前标识符的处理
                    current_identifier = stripped_line
                    current_set_index = 0
                    in_target_section = True
                    found_long_string = False
                continue  # 跳过标识符行本身

            # 非目标标识符区域直接跳过
            if not in_target_section:
                continue

            # 在当前标识符区域内寻找长字符串
            if not found_long_string:
                if re.fullmatch(long_str_pattern, stripped_line):
                    found_long_string = True
                    current_set_index += 1  # 找到长字符串，套数+1
                    continue

            # 提取长字符串下一行的系数
            if found_long_string and current_identifier:
                coeff_matches = re.findall(coeff_pattern, stripped_line)
                if coeff_matches:
                    coeff_set = [float(match) for match in coeff_matches if match]
                    identifier_coefficients.append(
                        (current_identifier, coeff_set, current_set_index)
                    )

                # 只重置长字符串标志，保留当前标识符（允许继续寻找下一组）
                found_long_string = False

    return identifier_coefficients

def calculate_y(x, coefficients):
    """根据x向量和多项式系数计算y向量（系数从0次到最高次排列）"""
    y = np.zeros_like(x, dtype=float)
    for i, coeff in enumerate(coefficients):
        y += coeff * (x ** i)
    return y

def main():
    # 1. 定义x向量
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])

    # 2. 定义目标标识符列表
    target_identifiers = [
        "FIT_COEFFS_1",
        "Special-ID-2",
        "任意格式的标识符3",
        "Pressure_Fit_ABC"
    ]

    # 3. 提取系数（严格限制在当前标识符范围内）
    txt_file = "coefficients.txt"
    long_str_pattern = r'-{30,}'
    identifier_coeff_pairs = extract_coefficients(txt_file, target_identifiers, long_str_pattern)

    if not identifier_coeff_pairs:
        print("未提取到任何系数，请检查文件格式")
        return

    # 4. 计算y向量并按"标识符_序号"归类
    results = {'x': x}
    for identifier, coeffs, index in identifier_coeff_pairs:
        column_name = f"{identifier}_{index}"
        results[column_name] = calculate_y(x, coeffs)

    # 5. 保存到CSV
    output_df = pd.DataFrame(results)
    output_csv = "fitted_vectors_by_identifier.csv"
    output_df.to_csv(output_csv, index=False)

    # 打印提取结果统计
    print(f"计算完成，结果已保存到 {output_csv}")
    from collections import defaultdict
    stats = defaultdict(int)
    for identifier, _, _ in identifier_coeff_pairs:
        stats[identifier] += 1
    for identifier, count in stats.items():
        print(f"- 标识符 {identifier} 提取到 {count} 套系数")

if __name__ == "__main__":
    main()