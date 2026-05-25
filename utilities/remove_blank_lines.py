#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Blank line remover

Remove blank lines from text files with backup support.

Original txt: 空行.txt
"""

from pathlib import Path
import os

def backup_once(p: Path):
    bak = p.with_name(p.name + ".bak")
    if not bak.exists():
        bak.write_bytes(p.read_bytes())

def main():
    root = Path(".").resolve()
    self_name = Path(__file__).name

    for p in sorted(root.iterdir(), key=lambda x: x.name):
        if not p.is_file():
            continue
        if p.name.endswith(".bak") or p.name.endswith(".tmp"):
            continue
        if p.name == self_name:
            continue

        try:
            data = p.read_bytes()
            lines = data.splitlines(keepends=True)

            # 删除第41行（索引40）
            if len(lines) >= 41:
                del lines[40]
            else:
                # 不足41行则不处理
                print(f"跳过(不足41行): {p.name}")
                continue

            backup_once(p)

            tmp = p.with_name(p.name + ".tmp")
            tmp.write_bytes(b"".join(lines))
            os.replace(tmp, p)

            print(f"完成: {p.name}（已删除第41行）")

        except PermissionError as e:
            print(f"跳过(权限/占用): {p.name} -> {e}")
        except OSError as e:
            print(f"跳过(OS错误): {p.name} -> {e}")
        except Exception as e:
            print(f"跳过(未知错误): {p.name} -> {e}")

if __name__ == "__main__":
    main()
