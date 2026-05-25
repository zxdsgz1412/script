# -*- coding: utf-8 -*-
"""TXS to Excel exporter

Read target TXS line ranges and export them to workbook sheets.

Original txt: txstoexcel.txt
"""

import re
from pathlib import Path
from typing import List
from openpyxl import Workbook, load_workbook

# =============== 你需要改的配置 ===============
INPUT_DIR = r".\txs_folder"         # 你的 txs 文件所在文件夹（可写绝对路径）
EXCEL_PATH = r".\output.xlsx"       # 目标 Excel
RECURSIVE = False                   # True=递归遍历子文件夹；False=只遍历该文件夹
# ===========================================

# “文件名以 -* 结尾”的常用理解：文件名中必须含 '-'，且以 .txs 结尾
FILE_REGEX = re.compile(r".+-.*\.txs$", re.IGNORECASE)

SHEET_PREFIX = "sheet"             # sheet*
LINE_START = 1054                  # 起始行（1-based）
LINE_END = 1068                    # 结束行（1-based，含）
WRITE_START_COL = 1                # A列=1

NUM_REGEX = re.compile(r"[-+]?\d*\.?\d+(?:[Ee][-+]?\d+)?")


def read_text_safely(p: Path) -> str:
    """优先 UTF-8，失败再 GBK，适配常见内网编码。"""
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return p.read_text(encoding="gbk", errors="ignore")


def extract_numbers_from_line(line: str) -> List[float]:
    """提取一行中的所有数字（含科学计数法）。"""
    return [float(x) for x in NUM_REGEX.findall(line)]


def read_target_lines(txs_path: Path, line_start: int, line_end: int) -> List[List[float]]:
    """读取指定行号范围（含）的数值。"""
    lines = read_text_safely(txs_path).splitlines()
    if len(lines) < line_end:
        raise ValueError(f"{txs_path} 行数不足：只有 {len(lines)} 行，但需要到第 {line_end} 行。")

    block: List[List[float]] = []
    for idx in range(line_start - 1, line_end):  # 0-based
        block.append(extract_numbers_from_line(lines[idx]))
    return block


def sheet_name_from_file(txs_path: Path) -> str:
    """
    默认映射：aaa-bbb.txs -> sheetbbb
    """
    stem = txs_path.stem
    suffix = stem.split("-")[-1] if "-" in stem else stem
    return f"{SHEET_PREFIX}{suffix}"


def iter_txs_files(folder: Path):
    if RECURSIVE:
        yield from folder.rglob("*.txs")
    else:
        yield from folder.glob("*.txs")


def main():
    folder = Path(INPUT_DIR)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"INPUT_DIR 不存在或不是文件夹：{folder}")

    txs_files = sorted([p for p in iter_txs_files(folder) if p.is_file() and FILE_REGEX.match(p.name)])
    if not txs_files:
        raise FileNotFoundError(f"在 {folder} 下未找到符合正则 {FILE_REGEX.pattern} 的 .txs 文件")

    xlsx = Path(EXCEL_PATH)
    if xlsx.exists():
        wb = load_workbook(xlsx)
    else:
        wb = Workbook()
        # 不想要默认 "Sheet" 可删：
        # wb.remove(wb.active)

    for txs in txs_files:
        sname = sheet_name_from_file(txs)

        ws = wb[sname] if sname in wb.sheetnames else wb.create_sheet(title=sname)

        block = read_target_lines(txs, LINE_START, LINE_END)

        # 写入：Excel 行号与源文件行号对齐
        for i, nums in enumerate(block):
            excel_row = LINE_START + i
            for j, val in enumerate(nums):
                ws.cell(row=excel_row, column=WRITE_START_COL + j, value=val)

        print(f"[OK] {txs.name} -> {sname} 写入 {LINE_START}-{LINE_END} 行")

    wb.save(xlsx)
    print(f"完成：{xlsx.resolve()}")


if __name__ == "__main__":
    main()
