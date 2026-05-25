#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" AXS-DF ratio calculator

Parse paired `*-1.txs` and `*-2.txs` files and export selected AXS-DF ratios.

Original txt: ADF.txt
"""

import re
from pathlib import Path


# ===================== 需要你修改的部分 =====================

# 总目录：包含 125000、125100、210000 等子文件夹的上一级目录
base_dir = r"C:\Users\24-zhaxidongzhu\Documents\NetSarang Computer\7\Xftp\Temporary"

# 输出目录：所有结果文件会输出到这里
output_dir = r"C:\Users\24-zhaxidongzhu\Documents\NetSarang Computer\7\Xftp\Temporary\ratio_results"

# 只处理这个数据块
target_section = "AXS-DF"

# 指定要提取 AXS-DF 的哪些行，行号从 1 开始
# 例如只提取第 1 行：
target_rows = [1]

# 例如提取第 1、2、7 行：
# target_rows = [1, 2, 7]

# 如果想提取 AXS-DF 全部行：
# target_rows = None


# 指定要提取 AXS-DF 的哪些列，列号从 1 开始
# 例如只提取第 1 列：
target_cols = [1]

# 例如提取第 1、2 列：
# target_cols = [1, 2]

# 如果想提取该行全部列：
# target_cols = None


# 比例方向：
# True  表示 xxx-1.txs / xxx-2.txs
# False 表示 xxx-2.txs / xxx-1.txs
file1_div_file2 = True

# ==========================================================


def is_number(s):
    """判断字符串是否为数字，包括科学计数法。"""
    try:
        float(s)
        return True
    except ValueError:
        return False


def clean_tokens(line):
    """去掉竖线等符号，并按空格切分。"""
    line = line.replace("|", " ")
    return line.strip().split()


def parse_txs_file(filename):
    """
    解析 txs 文件。

    返回结构：
    {
        1: {
            "meta_labels": ["BU", "BC", "TF", "TM", "CR"],
            "meta_values": ["0.00000000E+00", "6.00000000E+02", ...],
            "sections": {
                "AXS-DF": [
                    [0.9449805533, 0.3373830205],
                    [0.0044006088, 0.0973815771],
                    ...
                ]
            }
        }
    }
    """

    states = {}

    current_state = None
    current_section = None

    waiting_for_meta_values = False
    meta_labels = []

    state_pattern = re.compile(r"State\s+Point\s+#\s+(\d+)", re.IGNORECASE)

    with open(filename, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    for line in lines:
        stripped = line.strip()

        if not stripped:
            continue

        # 识别 State Point
        m = state_pattern.search(stripped)
        if m:
            current_state = int(m.group(1))

            states[current_state] = {
                "meta_labels": [],
                "meta_values": [],
                "sections": {}
            }

            current_section = None
            waiting_for_meta_values = False
            meta_labels = []
            continue

        if current_state is None:
            continue

        # 处理 % 开头的行
        if stripped.startswith("%"):
            content = stripped.lstrip("%").strip()

            if not content:
                continue

            # 跳过分隔线
            if set(content.replace(" ", "")) <= {"="}:
                continue

            tokens = clean_tokens(content)

            if not tokens:
                continue

            # 识别 BU BC TF TM CR 这一行
            known_meta_labels = {"BU", "BC", "TF", "TM", "CR"}

            if (
                len(tokens) >= 2
                and all(not is_number(t) for t in tokens)
                and any(t.upper() in known_meta_labels for t in tokens)
            ):
                meta_labels = tokens
                states[current_state]["meta_labels"] = meta_labels
                waiting_for_meta_values = True
                current_section = None
                continue

            # 其他 % 行作为 section 名称，例如 AXS-DF、Kinetics
            current_section = content
            states[current_state]["sections"].setdefault(current_section, [])
            continue

        # 普通数据行
        tokens = clean_tokens(stripped)

        if not tokens:
            continue

        # 如果上一行是 BU BC TF TM CR，那么当前行就是对应数值
        if waiting_for_meta_values:
            states[current_state]["meta_values"] = tokens
            waiting_for_meta_values = False
            meta_labels = []
            current_section = None
            continue

        # 读取 section 里的数值
        if current_section is not None:
            numeric_row = []

            for t in tokens:
                if is_number(t):
                    numeric_row.append(float(t))

            if numeric_row:
                states[current_state]["sections"][current_section].append(numeric_row)

    return states


def find_section_name(sections, target_name):
    """
    容错查找 section 名称。
    例如 AXS-DF、axs-df、 AXS-DF 都可以匹配。
    """
    target_norm = target_name.strip().lower()

    for name in sections.keys():
        if name.strip().lower() == target_norm:
            return name

    return None


def divide_tables(table1, table2, target_rows=None, target_cols=None):
    """
    对两个 AXS-DF 表格的指定行、指定列逐项相除。

    target_rows:
        None       表示所有行
        [1]        表示第 1 行
        [1, 2, 7]  表示第 1、2、7 行

    target_cols:
        None       表示所有列
        [1]        表示第 1 列
        [1, 2]     表示第 1、2 列

    行号和列号均从 1 开始。
    """

    result = []

    # 选择行
    if target_rows is None:
        row_indices = range(min(len(table1), len(table2)))
    else:
        row_indices = [r - 1 for r in target_rows]

    for i in row_indices:
        ratio_row = []

        if i < 0 or i >= len(table1) or i >= len(table2):
            result.append([None])
            continue

        row1 = table1[i]
        row2 = table2[i]

        # 选择列
        if target_cols is None:
            col_indices = range(min(len(row1), len(row2)))
        else:
            col_indices = [c - 1 for c in target_cols]

        for j in col_indices:
            if j < 0 or j >= len(row1) or j >= len(row2):
                ratio_row.append(None)
                continue

            v1 = row1[j]
            v2 = row2[j]

            if file1_div_file2:
                ratio_row.append(v1 / v2 if v2 != 0 else None)
            else:
                ratio_row.append(v2 / v1 if v1 != 0 else None)

        result.append(ratio_row)

    return result


def format_value(value):
    """
    按 txs 风格输出科学计数法。
    None 表示无法计算，输出 NAN。
    """
    if value is None:
        return f"{'NAN':>18}"

    return f"{value:18.10E}"


def find_file_pairs(root_dir):
    """
    递归查找所有 xxx-1.txs 和 xxx-2.txs 文件对。
    """

    root_dir = Path(root_dir)

    pair_dict = {}

    pattern = re.compile(r"(.+)-([12])\.txs$", re.IGNORECASE)

    for path in root_dir.rglob("*.txs"):
        m = pattern.match(path.name)

        if not m:
            continue

        prefix = m.group(1)
        index = m.group(2)

        key = (path.parent, prefix)

        if key not in pair_dict:
            pair_dict[key] = {}

        pair_dict[key][index] = path

    complete_pairs = []
    incomplete_pairs = []

    for (folder, prefix), files in pair_dict.items():
        if "1" in files and "2" in files:
            complete_pairs.append({
                "folder": folder,
                "prefix": prefix,
                "file1": files["1"],
                "file2": files["2"]
            })
        else:
            incomplete_pairs.append({
                "folder": folder,
                "prefix": prefix,
                "files": files
            })

    complete_pairs.sort(key=lambda x: str(x["folder"]))

    return complete_pairs, incomplete_pairs


def write_ratio_file(output_path, folder_name, prefix, data1, data2):
    """
    输出一个文件夹对应的 ratio 文件。
    每个 State Point 保留：
    1. State Point 编号
    2. BU BC TF TM CR 标签
    3. BU BC TF TM CR 对应数值
    4. AXS-DF 指定行列的比例
    """

    common_states = sorted(set(data1.keys()) & set(data2.keys()))

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"% Ratio file generated from folder: {folder_name}\n")
        f.write(f"% Source pair: {prefix}-1.txs and {prefix}-2.txs\n")

        if file1_div_file2:
            f.write("% Ratio direction: file1 / file2\n")
        else:
            f.write("% Ratio direction: file2 / file1\n")

        f.write("%\n")

        for sid in common_states:
            state1 = data1[sid]
            state2 = data2[sid]

            f.write(f"%============================== State Point # {sid:5d} ==============================\n")
            f.write("%\n")

            # 写 BU BC TF TM CR 标签行
            labels = state1.get("meta_labels", [])
            values = state1.get("meta_values", [])

            if labels:
                f.write("%")
                for label in labels:
                    f.write(f"{label:>18}")
                f.write("\n")

                f.write("|")
                for value in values:
                    f.write(f"{value:>18}")
                f.write("\n")

            # 只处理 AXS-DF
            real_section_1 = find_section_name(state1["sections"], target_section)
            real_section_2 = find_section_name(state2["sections"], target_section)

            f.write(f"% {target_section}\n")

            if real_section_1 is None or real_section_2 is None:
                f.write("% WARNING: AXS-DF section not found in one of the files\n\n")
                continue

            table1 = state1["sections"][real_section_1]
            table2 = state2["sections"][real_section_2]

            ratio_table = divide_tables(
                table1,
                table2,
                target_rows=target_rows,
                target_cols=target_cols
            )

            for row in ratio_table:
                f.write(" ")
                for value in row:
                    f.write(format_value(value))
                f.write("\n")

            f.write("\n")


def main():
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    pairs, incomplete_pairs = find_file_pairs(base_dir)

    if not pairs:
        raise RuntimeError("没有找到任何完整的 -1.txs 和 -2.txs 文件对。")

    print(f"共找到 {len(pairs)} 对完整文件。")

    for pair in pairs:
        folder = pair["folder"]
        prefix = pair["prefix"]
        file1 = pair["file1"]
        file2 = pair["file2"]

        print(f"正在处理：{folder.name} / {file1.name} 与 {file2.name}")

        try:
            data1 = parse_txs_file(file1)
            data2 = parse_txs_file(file2)

            ratio_filename = f"{folder.name}_ratio.txs"
            ratio_file_path = output_path / ratio_filename

            write_ratio_file(
                output_path=ratio_file_path,
                folder_name=folder.name,
                prefix=prefix,
                data1=data1,
                data2=data2
            )

            print(f"已输出：{ratio_file_path}")

        except Exception as e:
            error_file = output_path / f"{folder.name}_ERROR.txt"

            with open(error_file, "w", encoding="utf-8") as f:
                f.write(f"处理失败：{folder}\n")
                f.write(f"文件1：{file1}\n")
                f.write(f"文件2：{file2}\n")
                f.write(f"错误信息：{e}\n")

            print(f"处理失败：{folder.name}，错误已写入 {error_file}")

    if incomplete_pairs:
        skipped_file = output_path / "skipped_incomplete_pairs.txt"

        with open(skipped_file, "w", encoding="utf-8") as f:
            f.write("以下文件对不完整，已跳过：\n\n")

            for item in incomplete_pairs:
                f.write(f"文件夹：{item['folder']}\n")
                f.write(f"前缀：{item['prefix']}\n")
                f.write(f"已有文件编号：{list(item['files'].keys())}\n\n")

        print(f"存在不完整文件对，记录在：{skipped_file}")

    print("\n全部处理完成！")


if __name__ == "__main__":
    main()