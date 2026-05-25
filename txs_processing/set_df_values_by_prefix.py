# -*- coding: utf-8 -*-
"""DF prefix batch replacer

Batch replace target lines according to the first two digits in each filename.

Original txt: df_node1.txt
"""

"""
按文件名前两位规则批量替换指定行的两个数值为 1（科学计数法）。

规则（1-based 行号）：
11: 第2、4行
22: 第4行
33: 第3、4行
44: 第2行
55: 不改
66: 第3行
77: 第2、5行
88: 第5行
99: 第3、5行

每行有两个数值：替换该行中“前两个数值”为 1.000000E+00，保留其它字符/空格/注释。
"""

import re
from pathlib import Path

# ========= 你需要改的配置 =========
TARGET_DIR = r"."          # 目标文件夹：默认当前目录，可改成 r"D:\data\case"
RECURSIVE = False          # True=递归子目录；False=只遍历该目录
EXTS = None                # 例如只处理 .txs：EXTS = {".txs"}；None 表示不过滤扩展名
BACKUP = True              # True=生成 .bak 备份；False=不备份
REPLACEMENT = "1.000000E+00"
# ================================

# 文件名前两位 -> 需要修改的行号（1-based）
RULES = {
    "11": [2, 4],
    "22": [4],
    "33": [3, 4],
    "44": [2],
    "55": [],        # 不改
    "66": [3],
    "77": [2, 5],
    "88": [5],
    "99": [3, 5],
}

# 匹配数值（含科学计数法）
NUM_RE = re.compile(r"[-+]?\d*\.?\d+(?:[Ee][-+]?\d+)?")

def read_text_safely(p: Path):
    """尽量兼容内网常见编码：优先 utf-8，失败则 gbk。返回(text, encoding_used)"""
    try:
        return p.read_text(encoding="utf-8"), "utf-8"
    except UnicodeDecodeError:
        return p.read_text(encoding="gbk", errors="ignore"), "gbk"

def replace_first_two_numbers(line: str, replacement: str) -> str:
    """把一行中前两个数值替换为 replacement，保留其他内容与空格。"""
    matches = list(NUM_RE.finditer(line))
    if len(matches) < 2:
        # 如果行里不足两个数值，则按实际情况尽量替换已有的
        if not matches:
            return line
        # 只有一个数值
        m0 = matches[0]
        return line[:m0.start()] + replacement + line[m0.end():]

    m0, m1 = matches[0], matches[1]
    out = []
    out.append(line[:m0.start()])
    out.append(replacement)
    out.append(line[m0.end():m1.start()])
    out.append(replacement)
    out.append(line[m1.end():])
    return "".join(out)

def iter_files(folder: Path):
    if RECURSIVE:
        yield from folder.rglob("*")
    else:
        yield from folder.glob("*")

def main():
    folder = Path(TARGET_DIR)
    if not folder.is_dir():
        raise FileNotFoundError(f"目标文件夹不存在或不是目录：{folder}")

    changed = 0
    scanned = 0

    for p in sorted(iter_files(folder)):
        if not p.is_file():
            continue

        if EXTS is not None and p.suffix.lower() not in {e.lower() for e in EXTS}:
            continue

        name = p.name
        prefix = name[:2]
        if prefix not in RULES:
            continue

        line_nums = RULES[prefix]
        if not line_nums:
            continue  # 例如 55 不改

        scanned += 1
        text, enc = read_text_safely(p)
        lines = text.splitlines(keepends=True)  # 保留换行符

        max_need = max(line_nums)
        if len(lines) < max_need:
            print(f"[SKIP] {p} 行数不足：{len(lines)} < 需要 {max_need}")
            continue

        original_lines = lines[:]
        for ln in line_nums:
            idx = ln - 1
            lines[idx] = replace_first_two_numbers(lines[idx], REPLACEMENT)

        if lines != original_lines:
            if BACKUP:
                bak = p.with_suffix(p.suffix + ".bak")
                # 避免覆盖已有备份：如存在则追加数字
                if bak.exists():
                    i = 1
                    while True:
                        bak2 = p.with_suffix(p.suffix + f".bak{i}")
                        if not bak2.exists():
                            bak = bak2
                            break
                        i += 1
                bak.write_text(text, encoding=enc)
            p.write_text("".join(lines), encoding=enc)
            changed += 1
            print(f"[OK] {p.name}  修改行：{line_nums}")

    print(f"完成：扫描命中文件 {scanned} 个，实际修改 {changed} 个。")

if __name__ == "__main__":
    main()
