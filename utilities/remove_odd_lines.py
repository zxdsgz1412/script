#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Odd line remover

Remove odd-numbered lines with a one-time backup.

Original txt: odd.txt
"""

from pathlib import Path

def backup_once(p: Path):
    bak = p.with_name(p.name + ".bak")
    if not bak.exists():
        bak.write_bytes(p.read_bytes())

def main():
    root = Path(".").resolve()

    for p in sorted([x for x in root.iterdir() if x.is_file() and not x.name.endswith(".bak")],
                    key=lambda x: x.name):
        backup_once(p)

        lines = p.read_bytes().splitlines(keepends=True)
        kept = lines[0::2]  # 保留奇数行（1,3,5...），即删除偶数行（2,4,6...）

        p.write_bytes(b"".join(kept))
        print(f"{p.name}: {len(lines)} -> {len(kept)}")

if __name__ == "__main__":
    main()
