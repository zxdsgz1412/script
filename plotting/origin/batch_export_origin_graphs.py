#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" Origin graph exporter

OriginPro automation for exporting graph windows.

Original txt: origin.txt
"""

# 适用于 Origin 2021 的稳健脚本（直接在 LabTalk 层面对所有 Graph Window 操作）
import originpro as op

try:
    op.attach()
except Exception:
    pass

print("准备开始（Origin 2021）...")

# 1) 全局 gap 设为 0
op.lt_exec('system.symbol.gap = 0;')

# 2) 在 LabTalk 层面对所有 Graph Windows 执行：逐 layer、逐 plot 设 plot.gap=0 并把线放在符号前
labtalk_all_graphs = r'''
doc -e GW {
    // 对每个激活的 graph window 内的 page 执行
    for(int li=1; li<=page.nlayers; li++)
    {
        layer -a $(li);                 // 激活 layer
        int pc = layer.nplots;
        for(int pi=1; pi<=pc; pi++)
        {
            plot -i %(pi);              // 激活第 pi 个 plot
            // 关闭 plot 层面的 gap（按 symbol 大小百分比）
            plot.gap = 0;
            // 强制线绘制在符号前面（若你的版本没有该属性，这条会被忽略/报错）
            plot.lineinfront = 1;
        }
    }
}
'''

# 执行 LabTalk 块（对所有 Graph Window）
ok = op.lt_exec(labtalk_all_graphs)
print("LabTalk 执行返回：", ok)
print("完成。请检查图中线与符号是否接触。")