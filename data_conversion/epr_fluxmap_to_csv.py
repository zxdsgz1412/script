#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" EPR flux map converter

Parse EPR flux map text and export structured CSV data.

Original txt: epr_fluxmap.txt
"""

import os
import re
import csv
import sys

# ---------- 用户定义的字段列表（按提取顺序） ----------
# 前10行提取最后一个冒号后的内容（字符串或数值），
# 第11行提取P1~P5，随后的3行提取三个关键数值
fields = [
    'ReactorName',
    'CoreNumber',
    'SomeField3',
    'SomeField4',
    'SomeField5',
    'SomeField6',
    'SomeField7',
    'SomeField8',
    'SomeField9',
    'SomeField10',
    'P1', 'P2', 'P3', 'P4', 'P5',
    'B10ppm', 'TotalBppm', 'StabilizationHours'
]

root_dir = os.getcwd()
output_csv = os.path.join(root_dir, 'all_results.csv')

# 打开文件时尝试多种编码
def open_with_fallback(path, encs=('gbk', 'utf-8', 'latin-1')):
    for enc in encs:
        try:
            return open(path, 'r', encoding=enc, errors='ignore')
        except UnicodeDecodeError:
            continue
    return open(path, 'r', encoding='latin-1', errors='ignore')

# 处理单个 txt 返回一行数据列表
def process_file(path):
    with open_with_fallback(path) as f:
        # 去掉空行并保留顺序
        lines = [l.rstrip() for l in f if l.strip()]

    vals = []
    # 提取前10行末尾值
    for i in range(10):
        if i < len(lines):
            # 取最后一个 ':' 之后的内容
            parts = lines[i].split(':')
            vals.append(parts[-1].strip())
        else:
            vals.append('')

    # 第11行（索引10）提取P1~P5
    p_vals = []
    if len(lines) > 10:
        p_line = lines[10]
        # 按分号切分每个 Pn 段
        segments = re.split(r'[;；]', p_line)
        for seg in segments:
            m = re.search(r'P\d+[:：]\s*([0-9]+)', seg)
            if m:
                p_vals.append(m.group(1))
        # 补齐到5个
        p_vals = (p_vals + ['']*5)[:5]
    else:
        p_vals = ['']*5

    # 提取第12-14行（索引11-13）的数值
    extra = []
    for j in range(11, 14):
        if len(lines) > j:
            m = re.search(r'([0-9]+\.?[0-9]*)$', lines[j])
            extra.append(m.group(1) if m else '')
        else:
            extra.append('')

    vals.extend(p_vals)
    vals.extend(extra)
    return vals

# 遍历目录
all_rows = []
for dirpath, _, filenames in os.walk(root_dir):
    rel_folder = os.path.relpath(dirpath, root_dir)
    if rel_folder == '.':
        rel_folder = ''

    for fname in sorted(filenames):
        if not fname.lower().endswith('.txt'):
            continue
        fullpath = os.path.join(dirpath, fname)
        try:
            row = process_file(fullpath)
        except Exception as e:
            print(f"[WARN] 处理失败：{fullpath}  -> {e}", file=sys.stderr)
            continue
        all_rows.append([rel_folder, fname] + row)

# 写入 CSV
header = ['Folder', 'File'] + fields
with open(output_csv, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(header)
    writer.writerows(all_rows)

print(f"✅ 完成：输出文件 {output_csv}")