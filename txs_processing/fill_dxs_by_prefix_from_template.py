#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" DXS template filler

Copy and fill DXS files based on prefix and template naming rules.

Original txt: dxs_full.txt
"""

# fill_by_prefix2_from_ending0.py
from pathlib import Path
import shutil

def main():
    base_dir = Path(".")
    # 可选：是否先备份被覆盖的文件（备份到同目录 .bak）
    MAKE_BACKUP = True
    # 可选：只演练不实际写入
    DRY_RUN = False

    # 仅处理当前目录的普通文件（不递归）
    files = [p for p in base_dir.iterdir() if p.is_file()]

    # 按 stem 的前两字符分组
    groups = {}
    for p in files:
        stem = p.stem  # 去掉扩展名；无扩展名时等于文件名
        if len(stem) < 2:
            continue  # 文件名不足两字符，跳过
        key = stem[:2]
        groups.setdefault(key, []).append(p)

    for key, ps in sorted(groups.items()):
        # 在该组里找 stem 最后一个字符为 '0' 的模板文件
        refs = [p for p in ps if p.stem and p.stem[-1] == "0"]
        if not refs:
            print(f"[SKIP] 组 {key}: 未找到 stem 末尾为 '0' 的模板文件")
            continue

        # 若存在多个模板文件，选字典序最小的一个，并提示
        refs.sort(key=lambda x: x.name)
        ref = refs[0]
        if len(refs) > 1:
            print(f"[WARN] 组 {key}: 找到多个模板文件，使用 {ref.name} 作为模板，其余忽略："
                  f"{', '.join(r.name for r in refs[1:])}")

        ref_bytes = ref.read_bytes()

        # 覆盖同组其他文件
        for p in sorted(ps, key=lambda x: x.name):
            if p == ref:
                continue
            if MAKE_BACKUP:
                bak = p.with_name(p.name + ".bak")
                if not DRY_RUN:
                    shutil.copy2(p, bak)
            print(f"[{'DRY' if DRY_RUN else 'DO '}] 组 {key}: {p.name} <= {ref.name}"
                  f"{' (backup .bak)' if MAKE_BACKUP else ''}")
            if not DRY_RUN:
                p.write_bytes(ref_bytes)

if __name__ == "__main__":
    main()