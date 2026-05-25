# -*- coding: utf-8 -*-
"""Excel slices to ParaView

Convert Excel slice sheets into aligned 15x15 data for ParaView workflows.

Original txt: 画图/3d/csv.txt
"""

import argparse
import os
import pandas as pd

COL_ORDER_DEFAULT = ["R","P","N","M","L","K","J","H","G","F","E","D","C","B","A"]

def read_xlsx(path, sheet, has_row_index):
    df = pd.read_excel(path, sheet_name=sheet, header=0)
    if has_row_index:
        df = df.set_index(df.columns[0])
    df = df.apply(pd.to_numeric, errors="coerce")
    return df

def align_15x15(mat, col_order):
    mat = mat.reindex(columns=col_order)
    try:
        mat = mat.reindex(index=pd.Index(range(1, 16)))
    except Exception:
        pass
    return mat

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--sheets", nargs="+", required=True)   # 7 data sheets
    ap.add_argument("--mask-sheet", required=True)          # 0/1 mask sheet
    ap.add_argument("--z", nargs="+", type=float, required=True)
    ap.add_argument("--has-row-index", action="store_true")
    ap.add_argument("--fill", type=float, default=0.0)      # fill blank values inside core if any
    ap.add_argument("--col-order", nargs="+", default=COL_ORDER_DEFAULT)
    ap.add_argument("-o", "--output", required=True)
    args = ap.parse_args()

    if len(args.sheets) != 7 or len(args.z) != 7:
        raise SystemExit("ERROR: need exactly 7 --sheets and 7 --z.")

    mask = align_15x15(read_xlsx(args.xlsx, args.mask_sheet, args.has_row_index), args.col_order)
    mask = mask.fillna(0)
    mask = (mask > 0).astype("int8")  # ensure 0/1

    rows = []
    for i in range(7):
        mat = align_15x15(read_xlsx(args.xlsx, args.sheets[i], args.has_row_index), args.col_order)
        mat = mat.fillna(args.fill)

        for y in range(mat.shape[0]):
            for x in range(mat.shape[1]):
                if int(mask.iat[y, x]) == 0:
                    continue  # 关键：堆芯外直接不写
                v = float(mat.iat[y, x])
                rows.append((x, y, float(args.z[i]), v))

    out = pd.DataFrame(rows, columns=["x","y","z","value"])
    out.to_csv(args.output, index=False)
    print(f"Saved: {args.output}, rows={len(out)}")

if __name__ == "__main__":
    main()
