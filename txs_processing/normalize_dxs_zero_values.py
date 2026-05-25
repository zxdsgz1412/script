# -*- coding: utf-8 -*-
"""DXS zero normalizer

Normalize zero-like numeric fields in DXS files.

Original txt: dxs_handel.txt
"""

from pathlib import Path
import re
import shutil
import os

# 匹配“第一个数值 token”（支持整数/小数/科学计数 eE 以及 Fortran 的 dD）
NUM_RE = re.compile(r"""
    [+-]?
    (?:
        (?:\d+\.\d*|\.\d+|\d+)
        (?:[eEdD][+-]?\d+)?
    )
""", re.VERBOSE)

def detect_encoding(p: Path) -> str:
    # 小文件场景下足够：优先 utf-8，其次 gbk，最后 latin-1 兜底
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            with p.open("r", encoding=enc, newline="") as f:
                f.read()
            return enc
        except UnicodeDecodeError:
            pass
    return "utf-8"

def format_zero_like(original: str) -> str:
    """
    若 original 是科学计数（含 e/E/d/D），输出同风格的 0：
      - 保持 e/E/d/D 字母
      - 保持指数位数（如 E+00 / E+000）
      - 尽量保持尾数小数位数（如 0.00000E+00）
    否则输出 '0.0'
    """
    m = re.search(r"([eEdD])([+-]?)(\d+)$", original)
    if not m:
        return "0.0"

    letter = m.group(1)              # e/E/d/D
    exp_digits = len(m.group(3))     # 指数位数

    mantissa = original[:m.start(1)]
    has_dot = "." in mantissa
    if has_dot:
        decimals = len(mantissa.split(".", 1)[1])
        mant = "0." + ("0" * decimals)  # decimals=0 -> "0."
    else:
        mant = "0"

    exp = "+" + ("0" * exp_digits)
    return f"{mant}{letter}{exp}"

def process_file(p: Path) -> bool:
    enc = detect_encoding(p)
    with p.open("r", encoding=enc, newline="") as f:
        text = f.read()

    lines = text.splitlines(keepends=True)
    if len(lines) < 16:
        return False

    line = lines[15]  # 第16行（从1开始计数）
    m = NUM_RE.search(line)
    if not m:
        return False

    old_num = m.group(0)
    new_num = format_zero_like(old_num)

    new_line = line[:m.start()] + new_num + line[m.end():]
    if new_line == line:
        return False

    # 备份：原文件 -> 原文件名 + ".bak"
    bak = Path(str(p) + ".bak")
    if not bak.exists():
        shutil.copy2(p, bak)

    # 写临时文件再原子替换
    tmp = Path(str(p) + ".tmp")
    lines[15] = new_line
    new_text = "".join(lines)

    with tmp.open("w", encoding=enc, newline="") as f:
        f.write(new_text)

    os.replace(tmp, p)  # 原子替换
    return True

def main():
    here = Path(".").resolve()
    self_name = Path(__file__).name

    modified, skipped = 0, 0
    for p in here.iterdir():
        if not p.is_file():
            continue
        # 跳过脚本本身、备份和临时文件
        if p.name == self_name or p.name.endswith(".bak") or p.name.endswith(".tmp"):
            continue

        if process_file(p):
            modified += 1
        else:
            skipped += 1

    print(f"Done. Modified: {modified}, Skipped: {skipped}")
    print("Backups: <original>.bak")

if __name__ == "__main__":
    main()
