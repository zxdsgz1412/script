#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" KINF value extractor

Extract first KINF values and save them to a text file.

Original txt: 读取特征值.txt
"""

# extract_kinf_first_value_to_txt.py
# 用法: python extract_kinf_first_value_to_txt.py
# 输出: found_values.txt

from pathlib import Path
import re

root = Path('.')

# 支持整数、小数、科学计数法、带正负号
num_re = re.compile(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?')

results = []

for p in root.rglob('*'):
    if not p.is_file():
        continue

    name_low = p.name.lower()
    # 匹配后缀为 .kinf 或文件名直接以 kinf 结尾（无扩展名但以 kinf 结尾）
    if p.suffix.lower() == '.kinf' or name_low.endswith('.kinf') or name_low.endswith('kinf'):
        first_value = ''
        try:
            with p.open('r', encoding='utf-8', errors='ignore') as f:
                # 读取第一行（若为空则继续找第一个非空行）
                first_line = f.readline()
                if first_line is not None:
                    first_line = first_line.strip()
                if not first_line:
                    for line in f:
                        s = line.strip()
                        if s:
                            first_line = s
                            break

                if first_line:
                    m = num_re.search(first_line)
                    if m:
                        first_value = m.group(0)
        except Exception as e:
            first_value = f'ERROR: {e}'

        results.append((str(p.resolve()), first_value))

out_file = Path('found_values.txt')
with out_file.open('w', encoding='utf-8') as fout:
    fout.write('file_path\tfirst_value\n')
    for fp, val in results:
        fout.write(f'{fp}\t{val}\n')

print(f'已完成，找到 {len(results)} 个匹配文件，结果保存在: {out_file.resolve()}')