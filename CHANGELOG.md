# Changelog

## 2026-05-26

### Added

- Organized scripts from `D:/桌面/script` into a searchable project repository.
- Converted recognizable `.txt` notes into script files with functional names:
  - Python utilities under `txs_processing/`, `data_extraction/`, `data_conversion/`, `data_analysis/`, `plotting/`, `file_tools/`, `utilities/`, and `workflow/`.
  - CUDA sources under `cuda/`.
  - Fortran source under `fortran/`.
  - Shell helpers under `shell/`.
- Added `README.md` with directory map, script index, usage notes, and dependency hints.
- Added `requirements.txt` for common Python dependencies.
- Preserved all original txt files under `original_txt/` for traceability.
- Added plotting examples under `examples/` and `plotting/3d/examples/`.

### Verified

- Ran Python syntax validation with:

```powershell
python -m compileall -q research-scripts-toolkit
```

### Notes

- Some original files were code fragments rather than standalone programs. These were placed under `plotting/3d/snippets/` and marked as reusable snippets.
- CUDA and OriginPro scripts require their corresponding local runtimes and should be tested in those environments before production use.
