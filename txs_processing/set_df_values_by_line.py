# -*- coding: utf-8 -*-
"""DF value replacer

Replace selected numeric values in DF-style text files while preserving numeric format.

Original txt: DF.txt
"""

import os
import re
import shutil

# ------------------ 可配置项 ------------------
BACKUP = True                 # 是否备份原文件
BACKUP_DIR = "_bak"           # 备份目录名
# 文件名末尾 -> (需要替换的行号列表，行号从1开始)
RULES = {
    "0": [3, 5],
    "1": [2, 5],
    "2": [3, 4],
    "3": [3, 5],
}
# --------------------------------------------

# 匹配浮点/整数/科学计数法（含 Fortran D 指数）
NUM_RE = re.compile(r"""
[+-]?
(?:\d+\.\d*|\.\d+|\d+)
(?:[EeDd][+-]?\d+)?
""", re.VERBOSE)

SCI_RE = re.compile(r"^([+-]?)(\d+)(?:\.(\d+))?([EeDd])([+-]?)(\d+)$")

def format_like(token: str, value: float) -> str:
    """
    将 value 按 token 的科学计数法风格格式化：
    - 若 token 为科学计数法(含 E/D)，沿用小数位数、指数位数、E/D 字母
    - 否则使用默认科学计数法
    同时尽量保持 token 的宽度（不足则左侧补空格）。
    """
    m = SCI_RE.match(token.strip())
    if m:
        decimals = len(m.group(3) or "")
        letter = m.group(4)  # E/e/D/d
        exp_digits = len(m.group(6))

        s = f"{value:.{decimals}E}"  # 先用 E 生成，再改指数宽度/字母
        mant, exp = s.split("E")     # exp 形如 +00
        exp_sign = exp[0]
        exp_num = exp[1:].rjust(exp_digits, "0")
        s2 = mant + letter + exp_sign + exp_num
    else:
        # 默认：16位小数的科学计数法（你也可改成 .8E / .12E 等）
        s2 = f"{value:.16E}"

    # 尽量保持与原 token 相同宽度（右对齐）
    if len(s2) < len(token):
        s2 = s2.rjust(len(token))
    return s2

def replace_two_numbers_in_line(line: str, value: float = 1.0) -> str:
    """
    把该行中前两个“数值”替换为 value（科学计数格式），其余内容不动。
    """
    matches = list(NUM_RE.finditer(line))
    if len(matches) < 2:
        # 不满足“两数值”的行，直接返回（也可改为 raise）
        return line

    # 只替换前2个数值
    spans = [matches[0].span(), matches[1].span()]
    tokens = [matches[0].group(0), matches[1].group(0)]

    repl1 = format_like(tokens[0], value)
    repl2 = format_like(tokens[1], value)

    # 逐段拼接，避免破坏空格等布局
    out = []
    last = 0
    out.append(line[last:spans[0][0]])
    out.append(repl1)
    last = spans[0][1]
    out.append(line[last:spans[1][0]])
    out.append(repl2)
    last = spans[1][1]
    out.append(line[last:])
    return "".join(out)

def safe_read_text(path: str) -> str:
    # 尝试 utf-8，失败则用系统默认/宽容方式
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="mbcs", errors="ignore") as f:
            return f.read()

def safe_write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)

def main():
    cwd = os.getcwd()

    if BACKUP:
        os.makedirs(os.path.join(cwd, BACKUP_DIR), exist_ok=True)

    for name in os.listdir(cwd):
        full = os.path.join(cwd, name)
        if not os.path.isfile(full):
            continue
        if name.startswith("."):
            continue
        if name.endswith(".py"):
            continue

        suffix = name[-1]
        if suffix not in RULES:
            continue

        text = safe_read_text(full)
        lines = text.splitlines(keepends=True)

        # 备份
        if BACKUP:
            shutil.copy2(full, os.path.join(cwd, BACKUP_DIR, name))

        # 按规则替换指定行
        for ln in RULES[suffix]:
            idx = ln - 1
            if 0 <= idx < len(lines):
                lines[idx] = replace_two_numbers_in_line(lines[idx], 1.0)

        new_text = "".join(lines)
        safe_write_text(full, new_text)
        print(f"Updated: {name}  (rule suffix={suffix}, lines={RULES[suffix]})")

    print("Done.")

if __name__ == "__main__":
    main()
