#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HPR section rewriter

Rewrite or zero selected HPR numeric sections while keeping original formatting.

Original txt: hpr.txt
"""

import os
import re
import argparse
from pathlib import Path

# 匹配常见数字（含科学计数法）
NUM_RE = re.compile(r"""
    [-+]?(
        (?:\d+\.\d*|\.\d+|\d+)      # 1.23 / .23 / 123 / 123.
    )
    (?:[Ee][-+]?\d+)?               # optional exponent
""", re.VERBOSE)


def extract_number_tokens(line: str):
    """提取一行中所有数字token（按出现顺序，返回原始字符串形式以保留格式）"""
    return [m.group(0) for m in NUM_RE.finditer(line)]


def replace_numbers_in_line(line: str, new_tokens):
    """
    将 line 中按顺序出现的数字 token 依次替换为 new_tokens。
    若 new_tokens 数量与原数字数量不同，则直接返回整行 = 原第2行（更符合“填充一整行”的直觉）。
    """
    matches = list(NUM_RE.finditer(line))
    if not matches:
        return line

    if len(matches) != len(new_tokens):
        # 数量不一致：退化为整行替换（由调用者决定传入哪一行）
        return None

    it = iter(new_tokens)

    def _sub(_m):
        return next(it)

    return NUM_RE.sub(_sub, line)


def zero_like(token: str) -> str:
    """
    将一个数字token按“相近格式”置零。
    - 科学计数法：尽量保留小数位数与指数位数（E+00 / E+000）
    - 非科学计数：直接 '0' 或 '0.000'（保留小数位）
    """
    # 科学计数
    m = re.fullmatch(r"([-+]?)(\d+)(?:\.(\d*))?([Ee])([-+]?)(\d+)", token)
    if m:
        sign, intpart, frac, e_char, esign, expdigits = m.groups()
        frac = frac if frac is not None else ""
        # 保留小数位数
        if frac != "":
            mant = "0." + ("0" * len(frac))
        else:
            # 原来没有小数点就给 0
            mant = "0"
        # 指数位数保持
        exp = "0" * len(expdigits)
        return f"{mant}{e_char.upper()}+{exp}"

    # 普通小数/整数
    m2 = re.fullmatch(r"([-+]?)(\d+)(?:\.(\d*))?", token)
    if m2:
        _, _, frac = m2.groups()
        frac = frac if frac is not None else None
        if frac is None:
            return "0"
        # 有小数点：保留小数位数
        return "0." + ("0" * len(frac))

    return "0"


def zero_numbers_in_line(line: str) -> str:
    """将一行中的所有数字token置零（尽量保留格式）"""
    def _sub(m):
        return zero_like(m.group(0))
    return NUM_RE.sub(_sub, line)


def ensure_backup(path: Path):
    """生成 .bak 备份（若不存在）"""
    bak = path.with_name(path.name + ".bak")
    if not bak.exists():
        bak.write_bytes(path.read_bytes())


def apply_rules(lines, mode: str):
    """
    mode: '1'/'2'/'3'/'4'
    约定：行号从1开始；这里用0-based索引：
      第2行 -> idx 1
      第3行 -> idx 2
      第4行 -> idx 3
      第5行 -> idx 4
    """
    if len(lines) < 5:
        raise ValueError("文件行数不足 5 行，无法按规则填充。")

    src_line = lines[1]
    src_tokens = extract_number_tokens(src_line)
    if not src_tokens:
        raise ValueError("第2行未检测到任何数值，无法填充。")

    def fill_target(target_idx: int):
        # 只替换目标行中的数值token；若数量不匹配，则用“整行替换”为第2行（保留换行符风格）
        replaced = replace_numbers_in_line(lines[target_idx], src_tokens)
        if replaced is None:
            # 整行替换：沿用第2行的文本，但保留目标行原有换行符（若有）
            newline = "\n" if lines[target_idx].endswith("\n") else ""
            lines[target_idx] = src_line.rstrip("\n") + newline
        else:
            lines[target_idx] = replaced

    if mode == "1":
        fill_target(3)  # 第4行
    elif mode == "2":
        fill_target(4)  # 第5行
    elif mode == "3":
        fill_target(2)  # 第3行
        fill_target(4)  # 第5行
        lines[1] = zero_numbers_in_line(lines[1])  # 第2行置零
    elif mode == "4":
        fill_target(2)  # 第3行
        fill_target(3)  # 第4行
        lines[1] = zero_numbers_in_line(lines[1])  # 第2行置零
    else:
        raise ValueError(f"未知模式: {mode}")

    return lines


def build_variant_path(src: Path, new_suffix: str) -> Path:
    """
    将 src 的“去扩展名后最后一个字符”替换为 new_suffix，并保留扩展名。
    例如：
      abc1.txs -> abc2.txs
      abc1     -> abc2
    """
    stem = src.stem
    if not stem.endswith("1"):
        raise ValueError("源文件 stem 不以 1 结尾。")
    new_stem = stem[:-1] + new_suffix
    return src.with_name(new_stem + src.suffix)


def main():
    ap = argparse.ArgumentParser(description="复制 *1 文件为 *2/*3/*4 并按规则填充/置零。")
    ap.add_argument("-d", "--dir", default=".", help="目标目录（默认当前目录）")
    ap.add_argument("--dry-run", action="store_true", help="只打印将执行的操作，不实际写入")
    args = ap.parse_args()

    root = Path(args.dir).resolve()
    if not root.is_dir():
        raise SystemExit(f"目录不存在: {root}")

    # 先拍快照，避免把新生成的文件又纳入遍历
    all_files = [p for p in root.iterdir() if p.is_file()]
    src_files = []
    for p in all_files:
        if p.name.endswith(".bak"):
            continue
        if p.stem.endswith("1"):
            src_files.append(p)

    if not src_files:
        print(f"未找到任何 stem 以 '1' 结尾的文件: {root}")
        return

    for src in sorted(src_files):
        try:
            original_bytes = src.read_bytes()
            # 以二进制读写可能导致换行不一致，这里用文本读取但保留行尾
            text = original_bytes.decode("utf-8", errors="ignore")
            base_lines = text.splitlines(keepends=True)

            # 生成四个版本内容：1(原文件)、2、3、4
            v1 = apply_rules(base_lines.copy(), "1")
            v2 = apply_rules(base_lines.copy(), "2")
            v3 = apply_rules(base_lines.copy(), "3")
            v4 = apply_rules(base_lines.copy(), "4")

            p2 = build_variant_path(src, "2")
            p3 = build_variant_path(src, "3")
            p4 = build_variant_path(src, "4")

            ops = [
                ("WRITE", src, v1),
                ("WRITE", p2, v2),
                ("WRITE", p3, v3),
                ("WRITE", p4, v4),
            ]

            for op, path, lines in ops:
                if args.dry_run:
                    print(f"[DRY] {op}: {path.name}")
                    continue

                if path.exists():
                    ensure_backup(path)
                else:
                    # 对原文件也做备份
                    if path == src:
                        ensure_backup(path)

                # 写入（utf-8）
                path.write_text("".join(lines), encoding="utf-8")

            if args.dry_run:
                print(f"[DRY] 完成: {src.name} -> {p2.name}, {p3.name}, {p4.name}")
            else:
                print(f"完成: {src.name} -> {p2.name}, {p3.name}, {p4.name}")

        except Exception as e:
            print(f"跳过 {src.name}: {e}")


if __name__ == "__main__":
    main()
