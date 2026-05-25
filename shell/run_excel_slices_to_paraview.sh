#!/usr/bin/env bash
# ParaView conversion command
# Example shell command for running the Excel-to-ParaView converter.
# Original txt: 画图/3d/csv_bash.txt

python slices_to_paraview.py --xlsx data.xlsx --sheets s1 s2 s3 s4 s5 s6 s7 \
  --z 0 10 20 30 40 50 60 \
  --has-row-index \
  --out-dir out_slices \
  -o all_slices_xyz.csv
