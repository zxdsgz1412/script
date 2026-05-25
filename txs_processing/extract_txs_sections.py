#!/usr/bin/env python3
# encoding: utf-8
"""TXS section extractor

Extract numeric blocks between markers from TXS files into organized outputs.

Original txt: txs.txt
"""

"""
递归遍历目录下所有 .txs 文件，提取 start..end 之间的原始数字字符串，输出为同名 .txt（保留子目录结构）。
"""
import os
import re
import argparse

# 匹配整数、小数、科学计数法，保留原始字符串
NUM_RE = re.compile(r'[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?')

def extract_numbers_as_strings(text):
    if not text:
        return []
    return NUM_RE.findall(text)

def find_all_between_markers(text, start, end, regex_markers=False, flags=0):
    """
    返回所有 start..end 之间的中间文本（非包含端点）
    如果 regex_markers=False，则把 start,end 当做普通文本并自动转义；
    否则作为正则表达式直接使用。
    """
    if regex_markers:
        pat = re.compile(rf"{start}(.*?){end}", flags)
    else:
        s = re.escape(start)
        e = re.escape(end)
        pat = re.compile(rf"{s}(.*?){e}", flags)
    return pat.findall(text)

def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("_")

def process_single_file(in_path, base_indir, out_base_dir, start, end, regex_markers=False, ignore_case=False, create_empty=False, verbose=False):
    # 读取文件
    try:
        with open(in_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
    except Exception as e:
        if verbose:
            print(f"[读取失败] {in_path}: {e}")
        return None

    flags = re.DOTALL
    if ignore_case:
        flags |= re.IGNORECASE

    middles = find_all_between_markers(content, start, end, regex_markers=regex_markers, flags=flags)
    all_nums = []
    for m in middles:
        nums = extract_numbers_as_strings(m)
        if nums:
            all_nums.extend(nums)

    # 若没有找到且不创建空文件，则跳过
    if not all_nums and not create_empty:
        if verbose:
            print(f"[跳过] {in_path}：未找到数字")
        return None

    # 生成输出路径：在 out_base_dir 下保留相对路径
    rel = os.path.relpath(in_path, base_indir)
    rel_dir = os.path.dirname(rel)
    src_basename = os.path.splitext(os.path.basename(in_path))[0]
    out_dir = os.path.join(out_base_dir, rel_dir)
    os.makedirs(out_dir, exist_ok=True)
    out_name = safe_filename(src_basename) + ".txt"
    out_path = os.path.join(out_dir, out_name)

    # 如果文件已存在，覆盖（因为不同源文件不会落在同一路径）
    try:
        with open(out_path, "w", encoding="utf-8") as out_f:
            for s in all_nums:
                out_f.write(s + "\n")
        if verbose:
            print(f"[写入] {in_path} -> {out_path} （{len(all_nums)} 个数字）")
        return out_path
    except Exception as e:
        if verbose:
            print(f"[写入失败] {out_path}: {e}")
        return None

def process_recursive(indir, outdir, ext, start, end, regex_markers=False, ignore_case=False, create_empty=False, verbose=False):
    created = []
    skipped = []
    total = 0
    for root, dirs, files in os.walk(indir):
        for fn in files:
            if fn.lower().endswith(ext.lower()):
                total += 1
                in_path = os.path.join(root, fn)
                out = process_single_file(in_path, base_indir=indir, out_base_dir=outdir,
                                          start=start, end=end, regex_markers=regex_markers,
                                          ignore_case=ignore_case, create_empty=create_empty, verbose=verbose)
                if out:
                    created.append(out)
                else:
                    skipped.append(in_path)
    return total, created, skipped

def main():
    parser = argparse.ArgumentParser(description="递归提取 .txs 文件中两个标识符之间的原始数字字符串（保留子目录结构）")
    parser.add_argument("--indir", "-i", default=".", help="输入根目录（默认当前目录，会递归其所有子目录）")
    parser.add_argument("--outdir", "-o", default="./txs_out", help="输出根目录（会保留相对子目录结构）")
    parser.add_argument("--ext", default=".txs", help="要处理的文件扩展名（默认为 .txs）")
    parser.add_argument("--start", "-s", required=True, help="起始标识符（字符串或正则）")
    parser.add_argument("--end", "-e", required=True, help="结束标识符（字符串或正则）")
    parser.add_argument("--regex_markers", action="store_true", help="将 start/end 当作正则表达式处理")
    parser.add_argument("--ignore_case", action="store_true", help="匹配标识符时忽略大小写")
    parser.add_argument("--create_empty", action="store_true", help="即使未找到数字也创建空输出文件")
    parser.add_argument("--verbose", "-v", action="store_true", help="打印详细信息")
    args = parser.parse_args()

    total, created, skipped = process_recursive(args.indir, args.outdir, args.ext, args.start, args.end,
                                               regex_markers=args.regex_markers, ignore_case=args.ignore_case,
                                               create_empty=args.create_empty, verbose=args.verbose)
    print(f"扫描到 {total} 个 {args.ext} 文件，写入 {len(created)} 个输出文件，跳过 {len(skipped)} 个文件。")
    if args.verbose and created:
        print("已写入：")
        for p in created:
            print("  ", p)
    if args.verbose and skipped:
        print("跳过：")
        for p in skipped:
            print("  ", p)

if __name__ == "__main__":
    main()
