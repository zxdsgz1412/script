#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" VTK surface voxelizer

Read VTK data, voxelize surfaces, and write converted datasets.

Original txt: 画图/vtk.txt
"""

import argparse
import math
import os
import vtk

def read_any_vtk(path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".vtk":
        r = vtk.vtkGenericDataObjectReader()
        r.SetFileName(path)
        r.Update()
        obj = r.GetOutput()
    else:
        r = vtk.vtkXMLGenericDataObjectReader()
        r.SetFileName(path)
        r.Update()
        obj = r.GetOutput()

    # 兼容 multiblock：取第一个非空 block
    if obj.IsA("vtkMultiBlockDataSet"):
        mb = obj
        for i in range(mb.GetNumberOfBlocks()):
            blk = mb.GetBlock(i)
            if blk is not None and blk.IsA("vtkDataSet"):
                return blk
        raise RuntimeError("Input is MultiBlock but no vtkDataSet blocks found.")
    if not obj.IsA("vtkDataSet"):
        raise RuntimeError(f"Unsupported VTK object type: {obj.GetClassName()}")
    return obj

def write_any(ds, out_path: str):
    ext = os.path.splitext(out_path)[1].lower()
    if ext == ".vti":
        w = vtk.vtkXMLImageDataWriter()
        w.SetFileName(out_path)
        w.SetInputData(ds)
        w.Write()
    elif ext == ".vtu":
        w = vtk.vtkXMLUnstructuredGridWriter()
        w.SetFileName(out_path)
        w.SetInputData(ds)
        w.Write()
    elif ext == ".vtk":
        w = vtk.vtkDataSetWriter()
        w.SetFileName(out_path)
        w.SetInputData(ds)
        w.Write()
    else:
        raise RuntimeError("Output extension must be one of: .vti / .vtu / .vtk")

def poly_surface_of(ds):
    # 如果本来就是 PolyData，就直接用；否则提取外表面
    if ds.IsA("vtkPolyData"):
        poly = ds
    else:
        surf = vtk.vtkDataSetSurfaceFilter()
        surf.SetInputData(ds)
        surf.Update()
        poly = surf.GetOutput()

    tri = vtk.vtkTriangleFilter()
    tri.SetInputData(poly)
    tri.Update()

    clean = vtk.vtkCleanPolyData()
    clean.SetInputConnection(tri.GetOutputPort())
    clean.Update()
    return clean.GetOutput()

def make_image(bounds, dims):
    xmin, xmax, ymin, ymax, zmin, zmax = bounds
    nx, ny, nz = dims
    if nx < 2 or ny < 2 or nz < 2:
        raise ValueError("dims must all be >= 2")

    sx = (xmax - xmin) / (nx - 1) if nx > 1 else 1.0
    sy = (ymax - ymin) / (ny - 1) if ny > 1 else 1.0
    sz = (zmax - zmin) / (nz - 1) if nz > 1 else 1.0

    img = vtk.vtkImageData()
    img.SetOrigin(xmin, ymin, zmin)
    img.SetSpacing(sx, sy, sz)
    img.SetDimensions(nx, ny, nz)
    return img

def voxelize_mask(surface_poly, img):
    # 生成 stencil
    sten = vtk.vtkPolyDataToImageStencil()
    sten.SetInputData(surface_poly)
    sten.SetOutputOrigin(img.GetOrigin())
    sten.SetOutputSpacing(img.GetSpacing())
    sten.SetOutputWholeExtent(img.GetExtent())
    sten.Update()

    # 先造一个全 1 的 image 作为 mask 输入
    ones = vtk.vtkImageData()
    ones.DeepCopy(img)
    ones.AllocateScalars(vtk.VTK_UNSIGNED_CHAR, 1)

    # 把所有体素先写成 1
    arr = ones.GetPointData().GetScalars()
    arr.Fill(1)

    # stencil 外部置 0，内部保留 1
    st = vtk.vtkImageStencil()
    st.SetInputData(ones)
    st.SetStencilConnection(sten.GetOutputPort())
    st.ReverseStencilOff()
    st.SetBackgroundValue(0)
    st.Update()

    mask = st.GetOutput()
    mask.GetPointData().GetScalars().SetName("mask")
    return mask

def ensure_point_value(ds, value_name: str):
    # 如果 value 在 cell data，则转到 point data
    if ds.GetPointData().HasArray(value_name):
        return ds
    if ds.GetCellData().HasArray(value_name):
        c2p = vtk.vtkCellDataToPointData()
        c2p.SetInputData(ds)
        c2p.PassCellDataOn()
        c2p.Update()
        return c2p.GetOutput()
    raise RuntimeError(f"Cannot find scalar array '{value_name}' in PointData or CellData.")

def interpolate_to_image(ds_src, img_target, value_name: str):
    # 最近邻外推：保证内部“填满”
    interp = vtk.vtkPointInterpolator()
    interp.SetInputData(img_target)     # 目标：规则网格点
    interp.SetSourceData(ds_src)        # 源：你的原始数据
    kernel = vtk.vtkVoronoiKernel()     # 最近邻
    interp.SetKernel(kernel)
    interp.Update()
    out = interp.GetOutput()

    if not out.GetPointData().HasArray(value_name):
        raise RuntimeError(f"Interpolation did not produce array '{value_name}'. "
                           "Check that your input indeed has this PointData scalar.")
    return out

def apply_mask_nan(img_with_value, mask_img, value_name: str):
    # 将 mask==0 的 value 设为 NaN（保持外形不被“补成立方体”）
    val_arr = img_with_value.GetPointData().GetArray(value_name)
    mask_arr = mask_img.GetPointData().GetArray("mask")
    n = val_arr.GetNumberOfTuples()
    if mask_arr.GetNumberOfTuples() != n:
        raise RuntimeError("Mask and value image have different number of points.")

    for i in range(n):
        if int(mask_arr.GetTuple1(i)) == 0:
            val_arr.SetTuple1(i, float("nan"))

    # 同时把 mask 放进输出，方便你后续想用也能用
    img_with_value.GetPointData().AddArray(mask_arr)
    img_with_value.GetPointData().SetActiveScalars(value_name)
    return img_with_value

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", help="input VTK file (.vtk/.vtu/.vtp/.vti etc)")
    ap.add_argument("out", help="output file (.vti or .vtk; .vtu optional)")
    ap.add_argument("--dims", nargs=3, type=int, required=True, metavar=("NX","NY","NZ"))
    ap.add_argument("--value", default="value", help="scalar array name to preserve (default: value)")
    args = ap.parse_args()

    ds = read_any_vtk(args.inp)
    ds = ensure_point_value(ds, args.value)

    # 用外表面定义形状（你说“VTK什么样就什么样”，这里就是用它的外形）
    surface = poly_surface_of(ds)

    # 体素网格范围：用输入数据 bounds
    bounds = ds.GetBounds()
    img = make_image(bounds, tuple(args.dims))

    # mask（内部=1，外部=0）
    mask = voxelize_mask(surface, img)

    # 插值到体素网格（填满）
    filled = interpolate_to_image(ds, img, args.value)

    # 外部置 NaN（避免“补齐成方块/圆柱”的视觉效果）
    filled = apply_mask_nan(filled, mask, args.value)

    write_any(filled, args.out)
    print(f"OK: wrote {args.out}")

if __name__ == "__main__":
    main()