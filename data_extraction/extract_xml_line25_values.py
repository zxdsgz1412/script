#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" XML line value extractor

Batch extract target values from XML-like files and write a summary.

Original txt: 读取xml中数值.txt
"""

import os
import re
import sys

def extract_value_from_line_25(file_path):
    """从文件的第25行提取唯一数值"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            # 读取前25行
            lines = []
            for i, line in enumerate(file):
                if i < 25:
                    lines.append(line.strip())
                else:
                    break

            # 检查文件是否有25行
            if len(lines) < 25:
                print(f"警告: {file_path} 不足25行 (实际行数: {len(lines)})")
                return None

            # 获取第25行内容
            line_25 = lines[24]  # 索引从0开始

            # 使用正则表达式提取数值
            numbers = re.findall(r'[-+]?\d*\.?\d+', line_25)

            if not numbers:
                print(f"警告: {file_path} 的第25行未找到数值: '{line_25}'")
                return None

            if len(numbers) > 1:
                print(f"警告: {file_path} 的第25行找到多个数值: {numbers}，将使用第一个")

            # 返回第一个找到的数值
            return numbers[0]

    except UnicodeDecodeError:
        # 尝试其他编码
        try:
            with open(file_path, 'r', encoding='latin-1') as file:
                lines = []
                for i, line in enumerate(file):
                    if i < 25:
                        lines.append(line.strip())
                    else:
                        break

                if len(lines) < 25:
                    return None

                line_25 = lines[24]
                numbers = re.findall(r'[-+]?\d*\.?\d+', line_25)
                return numbers[0] if numbers else None

        except Exception as e:
            print(f"错误: 无法读取 {file_path} - {str(e)}")
            return None

    except Exception as e:
        print(f"错误: 处理 {file_path} 时出错 - {str(e)}")
        return None

def process_xml_files(root_folder):
    """处理所有XML文件并收集结果"""
    results = []
    file_count = 0
    processed_count = 0

    for foldername, subfolders, filenames in os.walk(root_folder):
        for filename in filenames:
            if filename.lower().endswith('.xml'):
                file_count += 1
                file_path = os.path.join(foldername, filename)
                value = extract_value_from_line_25(file_path)

                if value is not None:
                    processed_count += 1
                    results.append((file_path, value))

    # 打印摘要
    print(f"\n{'='*50}")
    print(f"扫描完成: 共找到 {file_count} 个XML文件")
    print(f"成功提取数值: {processed_count} 个文件")
    print(f"失败: {file_count - processed_count} 个文件")
    print(f"{'='*50}")

    return results

def save_results(results, output_file):
    """将结果保存到文本文件"""
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("文件路径,第25行数值\n")
        for path, value in results:
            f.write(f'"{path}",{value}\n')
    print(f"\n结果已保存到: {output_file}")

if __name__ == "__main__":
    # 配置参数
    target_folder = r"C:\Your\Target\Folder"  # 替换为你的文件夹路径
    output_file = "xml_line25_values.csv"     # 输出文件名

    if not os.path.exists(target_folder):
        print(f"错误: 文件夹不存在 - {target_folder}")
        sys.exit(1)

    # 处理文件
    results = process_xml_files(target_folder)

    # 打印前10个结果示例
    if results:
        print("\n前10个结果示例:")
        for path, value in results[:10]:
            print(f"- {os.path.basename(path)}: {value}")

    # 保存结果
    save_results(results, output_file)