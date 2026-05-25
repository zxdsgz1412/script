#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Library file lister

List library files under a directory for quick inventory checks.

Original txt: library.txt
"""

from pathlib import Path
import argparse

def main():
    ap = argparse.ArgumentParser(description="汇总当前目录文件名到 library（每行一个）")
    ap.add_argument("--dir", default=".", help="目标目录（默认当前目录）")
    ap.add_argument("--with-ext", action="store_true", help="写入时保留扩展名")
    ap.add_argument("--pattern", default="*", help="通配符过滤（例如 'ref*'、'*.txs'）")
    args = ap.parse_args()

    root = Path(args.dir).resolve()
    if not root.is_dir():
        raise SystemExit(f"目录不存在: {root}")

    out_path = root / "library"

    files = []
    for p in root.glob(args.pattern):
        if not p.is_file():
            continue

        # 跳过 library 自身及其可能的扩展名版本（library、library.txt等）
        if p.name == "library" or p.stem == "library":
            continue

        files.append(p)

    # 排序：按文件名（含扩展名）排序
    files.sort(key=lambda x: x.name)

    lines = []
    for p in files:
        lines.append(p.name if args.with_ext else p.stem)

    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    print(f"已写入 {out_path}，共 {len(lines)} 个文件名。")

if __name__ == "__main__":
    main()
