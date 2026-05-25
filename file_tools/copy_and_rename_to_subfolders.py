#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" Batch copy and rename

Copy one source file into subfolders and rename it according to each folder.

Original txt: 批量复制加改名.txt
"""

import os
import shutil

def copy_and_rename_to_subfolders(source_file):
    # 获取当前工作目录
    current_dir = os.getcwd()

    # 检查源文件是否存在
    if not os.path.isfile(source_file):
        print(f"源文件不存在: {source_file}")
        return

    # 获取原文件后缀
    _, ext = os.path.splitext(source_file)

    # 遍历当前目录下所有一级子文件夹
    for item in os.listdir(current_dir):
        subfolder_path = os.path.join(current_dir, item)

        if os.path.isdir(subfolder_path):
            # 构造新的文件名（子文件夹名 + 原后缀）
            new_filename = item + ext
            destination_path = os.path.join(subfolder_path, new_filename)

            # 复制文件
            shutil.copy2(source_file, destination_path)

            print(f"已复制到: {destination_path}")

    print("全部完成。")


if __name__ == "__main__":
    # 在这里填写要复制的文件路径
    source_file_path = r"your_file_path_here"
    copy_and_rename_to_subfolders(source_file_path)