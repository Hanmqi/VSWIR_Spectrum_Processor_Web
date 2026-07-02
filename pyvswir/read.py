import os
import re
from pathlib import Path

import numpy as np
import pandas as pd


def _natural_number_key(name):
    nums = re.findall(r"\d+", str(name))
    return tuple(int(x) for x in nums) if nums else (10**9, str(name))


def _normalize_frame(df):
    if df.empty:
        return pd.DataFrame()

    first_col = df.iloc[:, 0]
    first_col_numeric = pd.to_numeric(first_col, errors="coerce")

    if first_col_numeric.notna().all() and df.shape[1] > 2:
        # Numeric first column is usually an ordinary wavelength/data column.
        data = df.copy()
        try:
            data.columns = [float(c) for c in data.columns]
        except Exception:
            pass
    else:
        data = df.iloc[:, 1:].copy()
        data.index = first_col.astype(str).tolist()
        data.columns = [float(c) for c in data.columns]

    data = data.apply(pd.to_numeric, errors="coerce")
    data = data.dropna(axis=1, how="all")
    data = data.dropna(axis=0, how="all")
    data.columns = [float(c) for c in data.columns]
    data = data.reindex(sorted(data.columns), axis=1)
    return data


def read_csv(path):
    return _normalize_frame(pd.read_csv(path))


def read_xlsx(path):
    return _normalize_frame(pd.read_excel(path))


def read_txt(paths):
    if isinstance(paths, (str, Path)):
        path = Path(paths)
        files = sorted(path.glob("*.txt"), key=lambda p: _natural_number_key(p.name)) if path.is_dir() else [path]
    else:
        files = sorted([Path(p) for p in paths], key=lambda p: _natural_number_key(p.name))

    rows = []
    names = []
    for file_path in files:
        values = []
        with open(file_path, "r", encoding="gbk", errors="ignore") as handle:
            for line in handle:
                parts = line.split()
                if not parts:
                    continue
                try:
                    values.append(float(parts[-1]))
                except ValueError:
                    continue
        if values:
            # ViewSpecPro exports often include one header-like numeric line.
            if len(values) >= 2152:
                values = values[-2151:]
            rows.append(values)
            names.append(file_path.stem)

    if not rows:
        return pd.DataFrame()
    min_len = min(len(row) for row in rows)
    rows = [row[:min_len] for row in rows]
    start = 350
    columns = list(range(start, start + min_len))
    return pd.DataFrame(rows, index=names, columns=columns)


def read_asd(paths):
    try:
        from specdal import Collection, Spectrum
    except Exception as exc:
        raise RuntimeError("ASD support requires the specdal package.") from exc

    if isinstance(paths, (str, Path)):
        path = Path(paths)
        files = sorted(path.glob("*.asd"), key=lambda p: _natural_number_key(p.name)) if path.is_dir() else [path]
    else:
        files = sorted([Path(p) for p in paths], key=lambda p: _natural_number_key(p.name))

    collection = Collection(name="spectra")
    for file_path in files:
        collection.append(Spectrum(filepath=str(file_path)))

    data = collection.data.T
    data.index = [Path(str(i)).name for i in data.index]
    data.columns = [float(c) for c in data.columns]
    return data.reindex(sorted(data.columns), axis=1)


def read_spectra(paths):
    if not paths:
        return pd.DataFrame()
    suffixes = {Path(p).suffix.lower() for p in paths}
    if len(suffixes) != 1:
        raise ValueError("Selected files must have the same format.")
    suffix = suffixes.pop()
    if suffix == ".csv" and len(paths) == 1:
        return read_csv(paths[0])
    if suffix in {".xlsx", ".xls"} and len(paths) == 1:
        return read_xlsx(paths[0])
    if suffix == ".txt":
        return read_txt(paths)
    if suffix == ".asd":
        return read_asd(paths)
    raise ValueError(f"Unsupported file format: {suffix}")


def validate_spectra(spectra):
    if spectra is None or spectra.empty:
        raise ValueError("No spectral data was loaded.")
    if spectra.index.duplicated().any():
        raise ValueError("Duplicated sample names were found.")
    numeric_columns = pd.to_numeric(pd.Index(spectra.columns), errors="coerce")
    if numeric_columns.isna().any():
        raise ValueError("Wavelength columns must be numeric.")
    if spectra.isna().any().any():
        raise ValueError("Spectral data contains missing or non-numeric values.")
    return spectra
