#!/usr/bin/env python3
# encoding: utf-8
"""DXS generator

Extract numeric values and generate DXS formatted output recursively.

Original txt: dxs.txt
"""

"""
reorder_and_transform.py

递归遍历指定目录下所有 .txt 文件：
- 每个源文件逐行读入（行号从1开始）
- 从每一行提取第一个数字字符串
- 根据指定规则进行重排/计算
- 统一以科学计数法 (大写E, 6位小数) 写成 15 行输出
- 输出到新文件：原名 + "_reordered.txt"
- 保留子目录结构

运行示例：
    python reorder_and_transform.py -i ./txs_out -o ./final_out -v
"""

import os
import re
import argparse
from shutil import copy2

# 正则：提取一行中第一个数字（整数/小数/科学计数法）
NUM_RE = re.compile(r'[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?')

def fmt_sci(val: float) -> str:
    """格式化为科学计数法（大写E，6位小数）"""
    return "{:.6E}".format(val)

def extract_first_number_from_line(line: str):
    """从一行文本中找到第一个数值串，并原样返回这个串（字符串形式）"""
    m = NUM_RE.search(line)
    return m.group(0) if m else None

def tofloat(s: str):
    """把提取到的字符串转成 float，失败返回 None"""
    try:
        return float(s)
    except:
        return None

def make_out_lines(values_raw, verbose=False):
    """
    根据业务规则，生成输出文件的 1~15 行。

    values_raw[i] = 原文件第 i+1 行第一个数字的原始字符串
    前提：
    - 源文件至少包含 24 行，并且第1~24行都能提取到数值
    - 第1、2行不能为0（因为要做 1/(3*x)）

    规则：
    1  <- src17,src18
    2  <- src19,src20
    3  <- src21,src22
    4  <- src23,src24
    5  <- [1,1]
    6  <- [1,1]
    7  <- [1,0]
    8  <- [1/(3*src1), 1/(3*src2)]
    9  <- [src1,src2]
    10 <- [src3,src4]
    11 <- [src5,src6]
    12 <- [src7,src8]
    13 <- [src9,src10]
    14 <- [src13,src14]
    15 <- [0, src16]   <-- 更新要求：第15行第一个数值强制为0，第二个是原文件第16行的值

    所有写入文件的数值都用统一的科学计数法格式输出。
    """

    # 确认源第1~24行都存在数值
    for idx in range(1, 25):
        if idx-1 >= len(values_raw) or values_raw[idx-1] is None:
            if verbose:
                print(f"[错误] 源文件第 {idx} 行没有可用数值")
            return None

    # 第1、2行用于倒数
    a1 = tofloat(values_raw[0])  # 第1行
    a2 = tofloat(values_raw[1])  # 第2行
    if a1 is None or a2 is None:
        if verbose:
            print("[错误] 源第1或第2行无法转成浮点数，无法计算倒数项")
        return None
    if a1 == 0.0 or a2 == 0.0:
        if verbose:
            print("[错误] 源第1或第2行为0，计算 1/(3*x) 会除0，跳过该文件")
        return None

    inv1 = 1.0 / (3.0 * a1)
    inv2 = 1.0 / (3.0 * a2)

    # 构建输出行
    out_lines = {i: [] for i in range(1, 16)}

    # 第1~4行：17-24行，两两成对
    out_lines[1]  = [ fmt_sci(tofloat(values_raw[17-1])), fmt_sci(tofloat(values_raw[18-1])) ]
    out_lines[2]  = [ fmt_sci(tofloat(values_raw[19-1])), fmt_sci(tofloat(values_raw[20-1])) ]
    out_lines[3]  = [ fmt_sci(tofloat(values_raw[21-1])), fmt_sci(tofloat(values_raw[22-1])) ]
    out_lines[4]  = [ fmt_sci(tofloat(values_raw[23-1])), fmt_sci(tofloat(values_raw[24-1])) ]

    # 第5、6行：每行两个1
    out_lines[5]  = [ fmt_sci(1.0), fmt_sci(1.0) ]
    out_lines[6]  = [ fmt_sci(1.0), fmt_sci(1.0) ]

    # 第7行：1,0
    out_lines[7]  = [ fmt_sci(1.0), fmt_sci(0.0) ]

    # 第8行：倒数项
    out_lines[8]  = [ fmt_sci(inv1), fmt_sci(inv2) ]

    # 第9行：原始第1、2行
    out_lines[9]  = [ fmt_sci(tofloat(values_raw[1-1])), fmt_sci(tofloat(values_raw[2-1])) ]

    # 第10行：第3、4行
    out_lines[10] = [ fmt_sci(tofloat(values_raw[3-1])), fmt_sci(tofloat(values_raw[4-1])) ]

    # 第11行：第5、6行
    out_lines[11] = [ fmt_sci(tofloat(values_raw[5-1])), fmt_sci(tofloat(values_raw[6-1])) ]

    # 第12行：第7、8行
    out_lines[12] = [ fmt_sci(tofloat(values_raw[7-1])), fmt_sci(tofloat(values_raw[8-1])) ]

    # 第13行：第9、10行
    out_lines[13] = [ fmt_sci(tofloat(values_raw[9-1])), fmt_sci(tofloat(values_raw[10-1])) ]

    # 第14行：第13、14行
    out_lines[14] = [ fmt_sci(tofloat(values_raw[13-1])), fmt_sci(tofloat(values_raw[14-1])) ]

    # 第15行：第一个数强制为0，第二个数 = 源第16行
    out_lines[15] = [ fmt_sci(0.0), fmt_sci(tofloat(values_raw[16-1])) ]

    return out_lines

def process_one_file(in_path, base_indir, out_base_dir, inplace=False, backup=False, verbose=False):
    # 读入原文件的全部行
    with open(in_path, "r", encoding="utf-8", errors="ignore") as f:
        raw_lines = f.readlines()

    # 要至少 24 行
    if len(raw_lines) < 24:
        if verbose:
            print(f"[跳过] {in_path} —— 行数 {len(raw_lines)} < 24")
        return None

    # 提取每行第一个数字
    values_raw = []
    for ln in raw_lines:
        token = extract_first_number_from_line(ln)
        values_raw.append(token)

    # 生成输出内容
    out_lines = make_out_lines(values_raw, verbose=verbose)
    if out_lines is None:
        return None  # 错误原因已经在 verbose 模式下输出

    # 输出路径（保持子目录结构）
    rel      = os.path.relpath(in_path, base_indir)
    rel_dir  = os.path.dirname(rel)
    base     = os.path.splitext(os.path.basename(in_path))[0]
    out_dir  = os.path.join(out_base_dir, rel_dir)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{base}_reordered.txt")

    # 如果是原地覆盖
    if inplace:
        if backup:
            copy2(in_path, in_path + ".bak")
            if verbose:
                print(f"[备份] {in_path} -> {in_path}.bak")
        out_path = in_path

    # 写结果文件：固定 1~15 行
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
    total   = 0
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
    parser.add_argument("--outdir", "-o", default="./final_out", help="输出根目录（保留子目录结构）")
    parser.add_argument("--ext", default=".txt", help="处理的文件扩展名（默认 .txt）")
    parser.add_argument("--inplace", action="store_true", help="直接覆盖原文件而不是输出到新目录")
    parser.add_argument("--backup", action="store_true", help="与 --inplace 一起用：覆盖前先写 .bak 备份")
    parser.add_argument("--verbose", "-v", action="store_true", help="打印详细处理日志")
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
