#!/usr/bin/env python3
# encoding: utf-8
"""DXS scatter generator

Generate scatter-oriented DXS output from recursively collected numeric values.

Original txt: dxs_scatter.txt
"""

"""
reorder_and_transform.py

遍历目录下所有 .txt 文件：
- 逐行读取源文件（行号从1开始）
- 每行提取第一个数字字符串
- 根据指定规则重排/计算
- 生成新的输出文件：原名 + "_reordered.txt"
- 全部输出为科学计数法 (大写E，6位小数)

用法示例：
    python reorder_and_transform.py -i ./txs_out -o ./final_out -v
"""

import os
import re
import argparse
from shutil import copy2

# 匹配一个行里的第一个数字（整数/小数/科学计数）
NUM_RE = re.compile(r'[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?')

# 输出统一格式：科学计数法、大写E
def fmt_sci(val: float) -> str:
    return "{:.6E}".format(val)

def extract_first_number_from_line(line: str):
    """返回该行第一个匹配到的数字字符串（原始大小写保留）"""
    m = NUM_RE.search(line)
    return m.group(0) if m else None

def tofloat(s: str):
    try:
        return float(s)
    except:
        return None

def make_out_lines(values_raw, verbose=False):
    """
    values_raw[i] 是原文件第 i+1 行的第一个数字字符串
    返回 dict: {行号: [两个或多个科学计数字符串]}
    """

    # 检查需要的行是否都存在
    needed_src_lines = list(range(1, 25))  # 我们引用了1..24行
    for idx in needed_src_lines:
        if idx-1 >= len(values_raw) or values_raw[idx-1] is None:
            if verbose:
                print(f"[错误] 源文件第 {idx} 行没有可用数值")
            return None

    # 拿到前两行，后面要做倒数
    a1 = tofloat(values_raw[0])  # 源第1行
    a2 = tofloat(values_raw[1])  # 源第2行
    if a1 is None or a2 is None:
        if verbose:
            print("[错误] 第1或第2行无法转为浮点数，不能做倒数计算")
        return None
    if a1 == 0.0 or a2 == 0.0:
        if verbose:
            print("[错误] 第1或第2行为0，倒数发散，跳过此文件")
        return None

    inv1 = 1.0 / (3.0 * a1)
    inv2 = 1.0 / (3.0 * a2)

    # 根据你的规则构建输出 1~15 行
    out_lines = {i: [] for i in range(1, 16)}

    # 第1~4行：17-24行两两成对
    out_lines[1] = [ fmt_sci(tofloat(values_raw[17-1])), fmt_sci(tofloat(values_raw[18-1])) ]
    out_lines[2] = [ fmt_sci(tofloat(values_raw[19-1])), fmt_sci(tofloat(values_raw[20-1])) ]
    out_lines[3] = [ fmt_sci(tofloat(values_raw[21-1])), fmt_sci(tofloat(values_raw[22-1])) ]
    out_lines[4] = [ fmt_sci(tofloat(values_raw[23-1])), fmt_sci(tofloat(values_raw[24-1])) ]

    # 第5、6行：每行两个数，都是1
    out_lines[5] = [ fmt_sci(1.0), fmt_sci(1.0) ]
    out_lines[6] = [ fmt_sci(1.0), fmt_sci(1.0) ]

    # 第7行：第一个数值填1，第二个数值填0
    out_lines[7] = [ fmt_sci(1.0), fmt_sci(0.0) ]

    # 第8行：第1、2行数值 -> 先乘3取倒数，结果写第8行
    out_lines[8] = [ fmt_sci(inv1), fmt_sci(inv2) ]

    # 第9行：原始第1、2行的数值（不做处理）
    out_lines[9] = [ fmt_sci(tofloat(values_raw[1-1])), fmt_sci(tofloat(values_raw[2-1])) ]

    # 第10行：原始第3、4行
    out_lines[10] = [ fmt_sci(tofloat(values_raw[3-1])), fmt_sci(tofloat(values_raw[4-1])) ]

    # 第11行：原始第5、6行
    out_lines[11] = [ fmt_sci(tofloat(values_raw[5-1])), fmt_sci(tofloat(values_raw[6-1])) ]

    # 第12行：原始第7、8行
    out_lines[12] = [ fmt_sci(tofloat(values_raw[7-1])), fmt_sci(tofloat(values_raw[8-1])) ]

    # 第13行：原始第9、10行
    out_lines[13] = [ fmt_sci(tofloat(values_raw[9-1])), fmt_sci(tofloat(values_raw[10-1])) ]

    # 第14行：原始第13、14行
    out_lines[14] = [ fmt_sci(tofloat(values_raw[13-1])), fmt_sci(tofloat(values_raw[14-1])) ]

    # 第15行：原始第15、16行
    out_lines[15] = [ fmt_sci(tofloat(values_raw[15-1])), fmt_sci(tofloat(values_raw[16-1])) ]

    return out_lines

def process_one_file(in_path, base_indir, out_base_dir, inplace=False, backup=False, verbose=False):
    # 读源文件所有行
    with open(in_path, "r", encoding="utf-8", errors="ignore") as f:
        raw_lines = f.readlines()

    if len(raw_lines) < 24:
        if verbose:
            print(f"[跳过] {in_path} —— 行数 {len(raw_lines)} < 24")
        return None

    # 提取每一行的第一个数字
    values_raw = []
    for i, ln in enumerate(raw_lines):
        token = extract_first_number_from_line(ln)
        values_raw.append(token)

    # 生成输出各行
    out_lines = make_out_lines(values_raw, verbose=verbose)
    if out_lines is None:
        # 已经在 make_out_lines 里打印了原因
        return None

    # 生成输出路径（保持子目录结构）
    rel = os.path.relpath(in_path, base_indir)
    rel_dir = os.path.dirname(rel)
    base = os.path.splitext(os.path.basename(in_path))[0]
    out_dir = os.path.join(out_base_dir, rel_dir)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{base}_reordered.txt")

    # 覆盖模式（可选）
    if inplace:
        if backup:
            copy2(in_path, in_path + ".bak")
            if verbose:
                print(f"[备份] {in_path} -> {in_path}.bak")
        out_path = in_path

    # 写文件：1到15行
    with open(out_path, "w", encoding="utf-8") as fo:
        for line_idx in range(1, 16):
            row_vals = out_lines.get(line_idx, [])
            if not row_vals:
                fo.write("\n")
            else:
                fo.write(" ".join(row_vals) + "\n")

    if verbose:
        print(f"[写入] {in_path} -> {out_path}")
    return out_path

def process_recursive(indir, outdir, ext, inplace=False, backup=False, verbose=False):
    created = []
    skipped = []
    total = 0
    for root, dirs, files in os.walk(indir):
        for fn in files:
            if fn.lower().endswith(ext.lower()):
                total += 1
                in_path = os.path.join(root, fn)
                out = process_one_file(
                    in_path,
                    base_indir=indir,
                    out_base_dir=outdir,
                    inplace=inplace,
                    backup=backup,
                    verbose=verbose
                )
                if out:
                    created.append(out)
                else:
                    skipped.append(in_path)
    return total, created, skipped

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="按指定规则重排 txt 文件中的数值并输出新文件（科学计数法）")
    parser.add_argument("--indir", "-i", default=".", help="输入根目录（递归遍历）")
    parser.add_argument("--outdir", "-o", default="./final_out", help="输出根目录（保持子目录结构）")
    parser.add_argument("--ext", default=".txt", help="处理的文件扩展名（默认 .txt）")
    parser.add_argument("--inplace", action="store_true", help="直接覆盖原文件而不是输出到新目录")
    parser.add_argument("--backup", action="store_true", help="配合 --inplace：先保存 .bak 备份")
    parser.add_argument("--verbose", "-v", action="store_true", help="打印详细日志")
    args = parser.parse_args()

    total, created, skipped = process_recursive(
        args.indir,
        args.outdir,
        args.ext,
        inplace=args.inplace,
        backup=args.backup,
        verbose=args.verbose
    )

    print(f"扫描到 {total} 个 {args.ext} 文件，成功处理 {len(created)} 个，跳过 {len(skipped)} 个。")
    if args.verbose and skipped:
        print("跳过的文件：")
        for s in skipped:
            print(" ", s)
