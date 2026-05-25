#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OP eigenvalue extractor

Extract selected numeric eigenvalues from `.op` files and save CSV results.

Original txt: 读取op文件特征值.txt
"""

import re
import csv
import argparse
from pathlib import Path
from typing import List, Optional, Tuple, Union, Dict

_num_re = re.compile(r'[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?')

def _line_matches(line: str, identifier: str, mode: str) -> bool:
    if mode == "exact":
        return line.strip() == identifier
    if mode == "substring":
        return identifier in line
    if mode == "whole_word":
        return re.search(r'\b' + re.escape(identifier) + r'\b', line) is not None
    if mode == "regex":
        return re.search(identifier, line) is not None
    if mode == "ci_substring":
        return identifier.lower() in line.lower()
    raise ValueError(f"Unknown match mode: {mode}")

def _extract_nth_from_line(line: str, n: int) -> Optional[Union[int,float]]:
    nums = _num_re.findall(line)
    if len(nums) >= n:
        s = nums[n-1]
        if any(ch in s for ch in ".eE"):
            return float(s)
        try:
            return int(s)
        except Exception:
            return float(s)
    return None

def extract_from_op_files(
    root_dir: Union[str, Path],
    identifier: str,
    n: int = 3,
    mode: str = "exact",
    encoding: str = "utf-8",
    recursive: bool = True
) -> Dict[str, List[Tuple[Optional[Union[int,float]], int, int]]]:
    """
    返回字典: { filepath: [ (value_or_None, id_line_no, prev_line_no), ... ] }
    line numbers are 1-based.
    """
    root = Path(root_dir)
    if not root.exists():
        raise FileNotFoundError(f"目录不存在: {root_dir}")

    results: Dict[str, List[Tuple[Optional[Union[int,float]], int, int]]] = {}

    # 支持大小写后缀
    pattern_iter = root.rglob("*.op") if recursive else root.glob("*.op")
    # 也包括 .OP
    files = list(pattern_iter) + ([p for p in (root.rglob("*.OP") if recursive else root.glob("*.OP"))])
    # 去重
    files = sorted(set(files))

    for fp in files:
        try:
            with fp.open("r", encoding=encoding, errors="replace") as f:
                lines = f.readlines()
        except Exception:
            results[str(fp)] = []
            continue

        matches: List[Tuple[Optional[Union[int,float]], int, int]] = []
        for idx, line in enumerate(lines):
            if _line_matches(line, identifier, mode):
                id_line_no = idx + 1
                prev_idx = idx - 1
                prev_line_no = prev_idx + 1 if prev_idx >= 0 else 0
                if prev_idx < 0:
                    val = None
                else:
                    val = _extract_nth_from_line(lines[prev_idx], n)
                matches.append((val, id_line_no, prev_line_no))
        results[str(fp)] = matches

    return results

def export_results_to_csv(
    results: Dict[str, List[Tuple[Optional[Union[int,float]], int, int]]],
    csv_path: Union[str, Path],
    header: bool = True,
    encoding: str = "utf-8"
):
    csv_path = Path(csv_path)
    with csv_path.open("w", newline='', encoding=encoding) as csvfile:
        writer = csv.writer(csvfile)
        if header:
            writer.writerow(["filepath", "match_index", "id_line_no", "prev_line_no", "value"])
        for fp, matches in results.items():
            if not matches:
                writer.writerow([fp, "", "", "", ""])
            else:
                for i, (val, id_line_no, prev_line_no) in enumerate(matches, start=1):
                    writer.writerow([fp, i, id_line_no if id_line_no else "", prev_line_no if prev_line_no else "", "" if val is None else val])

def main():
    parser = argparse.ArgumentParser(description="遍历目录 .op 文件：提取指定标识符上一行的第 n 个数并导出 CSV")
    parser.add_argument("root_dir", help="要遍历的根目录")
    parser.add_argument("identifier", help="要匹配的标识符（默认整行精确匹配）")
    parser.add_argument("--n", type=int, default=3, help="上一行中第 n 个数（默认 3）")
    parser.add_argument("--mode", choices=["exact","substring","whole_word","regex","ci_substring"], default="exact", help="匹配模式（默认 exact：整行精确匹配）")
    parser.add_argument("--out", default="op_extraction_results.csv", help="输出 CSV 文件路径（默认 op_extraction_results.csv）")
    parser.add_argument("--encoding", default="utf-8", help="读取文件与写入 CSV 的编码（默认 utf-8）")
    parser.add_argument("--no-recursive", action="store_true", help="如果设置则不递归子目录（只处理 root_dir 下一级文件）")
    args = parser.parse_args()

    results = extract_from_op_files(args.root_dir, args.identifier, n=args.n, mode=args.mode, encoding=args.encoding, recursive=not args.no_recursive)
    export_results_to_csv(results, args.out, encoding=args.encoding)
    print(f"已导出 {args.out}")

if __name__ == "__main__":
    main()
