import numpy as np
import pandas as pd
from scipy.signal import savgol_filter


def _nearest_column_index(columns, wavelength):
    values = np.asarray(columns, dtype=float)
    return int(np.argmin(np.abs(values - float(wavelength))))


def correct(spectrum, breakpoints=(1000, 1800)):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    corrected = spectrum.copy().astype(float)
    for wavelength in breakpoints:
        idx = _nearest_column_index(corrected.columns, wavelength)
        if idx < 1 or idx + 2 >= corrected.shape[1]:
            continue
        left_step = corrected.iloc[:, idx + 1] - corrected.iloc[:, idx]
        right_step = corrected.iloc[:, idx + 2] - corrected.iloc[:, idx + 1]
        difference = left_step - right_step
        corrected.iloc[:, idx + 1:] = corrected.iloc[:, idx + 1:].sub(difference, axis=0)
    return corrected


def denoise(spectrum, window_length=11, polyorder=2):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    window_length = int(window_length)
    polyorder = int(polyorder)
    if window_length % 2 == 0:
        raise ValueError("Window length must be odd.")
    if window_length <= polyorder:
        raise ValueError("Window length must be greater than polynomial order.")
    if window_length > spectrum.shape[1]:
        raise ValueError("Window length must not exceed the number of spectral bands.")
    values = savgol_filter(spectrum.astype(float).values, window_length, polyorder, axis=1)
    return pd.DataFrame(values, index=spectrum.index, columns=spectrum.columns)


def _continuum_removed_row(y):
    x = np.arange(len(y), dtype=float)
    y = np.asarray(y, dtype=float)
    hull = [0]
    for i in range(1, len(x)):
        hull.append(i)
        while len(hull) >= 3:
            a, b, c = hull[-3], hull[-2], hull[-1]
            slope_ab = (y[b] - y[a]) / max(x[b] - x[a], 1e-12)
            slope_bc = (y[c] - y[b]) / max(x[c] - x[b], 1e-12)
            if slope_bc > slope_ab:
                hull.pop(-2)
            else:
                break
    continuum = np.interp(x, x[hull], y[hull])
    continuum[continuum == 0] = np.nan
    return y / continuum


def continuum_removal(spectrum):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    try:
        import pysptools.spectro
        data = []
        wavelengths = np.asarray(spectrum.columns, dtype=float)
        for _, row in spectrum.astype(float).iterrows():
            data.append(pysptools.spectro.convex_hull_removal(row.values, wavelengths)[0])
    except Exception:
        data = [_continuum_removed_row(row.values) for _, row in spectrum.astype(float).iterrows()]
    return pd.DataFrame(data, index=spectrum.index, columns=spectrum.columns)


def _gap_gradient(values, wavelengths, interval):
    n_bands = values.shape[1]
    interval = int(interval)
    if interval < 1:
        raise ValueError("Derivative interval must be at least 1 band.")
    if interval >= n_bands:
        raise ValueError("Derivative interval must be smaller than the number of spectral bands.")

    result = np.empty_like(values, dtype=float)
    for idx in range(n_bands):
        left = max(0, idx - interval)
        right = min(n_bands - 1, idx + interval)
        denominator = float(wavelengths[right] - wavelengths[left])
        if denominator == 0:
            raise ValueError("Wavelength columns must be strictly increasing for derivative calculation.")
        result[:, idx] = (values[:, right] - values[:, left]) / denominator
    return result


def derivative(spectrum, order=1, interval=1):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    order = int(order)
    if order not in (1, 2):
        raise ValueError("Derivative order must be 1 or 2.")
    wavelengths = np.asarray(spectrum.columns, dtype=float)
    if np.any(np.diff(wavelengths) <= 0):
        raise ValueError("Wavelength columns must be strictly increasing for derivative calculation.")
    values = spectrum.astype(float).values
    for _ in range(order):
        values = _gap_gradient(values, wavelengths, interval)
    return pd.DataFrame(values, index=spectrum.index, columns=spectrum.columns)


def crop_wavelength(spectrum, wavelength_min=None, wavelength_max=None):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    columns = np.asarray(spectrum.columns, dtype=float)
    mask = np.ones_like(columns, dtype=bool)
    if wavelength_min is not None:
        mask &= columns >= float(wavelength_min)
    if wavelength_max is not None:
        mask &= columns <= float(wavelength_max)
    if not mask.any():
        raise ValueError("No wavelengths remain after cropping.")
    return spectrum.loc[:, spectrum.columns[mask]].copy()


def resample(spectrum, start=None, end=None, step=10):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    columns = np.asarray(spectrum.columns, dtype=float)
    start = float(columns.min() if start is None else start)
    end = float(columns.max() if end is None else end)
    step = float(step)
    if step <= 0:
        raise ValueError("Resampling step must be greater than zero.")
    if start >= end:
        raise ValueError("Resampling start must be smaller than end.")
    new_columns = np.arange(start, end + step / 2.0, step)
    rows = [np.interp(new_columns, columns, row.astype(float).values) for _, row in spectrum.iterrows()]
    return pd.DataFrame(rows, index=spectrum.index, columns=new_columns)


def moving_average(spectrum, window_size=5):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    window_size = int(window_size)
    if window_size < 1:
        raise ValueError("Window size must be at least 1.")
    return spectrum.astype(float).T.rolling(window=window_size, min_periods=1, center=True).mean().T


def normalize(spectrum, method="minmax"):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    values = spectrum.astype(float)
    if method == "minmax":
        row_min = values.min(axis=1)
        row_range = values.max(axis=1) - row_min
        row_range = row_range.replace(0, np.nan)
        result = values.sub(row_min, axis=0).div(row_range, axis=0)
    elif method == "max":
        denom = values.abs().max(axis=1).replace(0, np.nan)
        result = values.div(denom, axis=0)
    elif method == "area":
        denom = values.sum(axis=1).replace(0, np.nan)
        result = values.div(denom, axis=0)
    else:
        raise ValueError("Normalization method must be minmax, max, or area.")
    return result.fillna(0.0)


def snv(spectrum):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    values = spectrum.astype(float)
    mean = values.mean(axis=1)
    std = values.std(axis=1).replace(0, np.nan)
    return values.sub(mean, axis=0).div(std, axis=0).fillna(0.0)


def msc(spectrum, reference=None):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    values = spectrum.astype(float)
    ref = values.mean(axis=0).values if reference is None else np.asarray(reference, dtype=float)
    corrected = []
    for _, row in values.iterrows():
        slope, intercept = np.polyfit(ref, row.values, 1)
        if slope == 0:
            corrected.append(row.values)
        else:
            corrected.append((row.values - intercept) / slope)
    return pd.DataFrame(corrected, index=spectrum.index, columns=spectrum.columns)


def absorbance(spectrum, log_base=10, epsilon=1e-12):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame()
    values = spectrum.astype(float).clip(lower=epsilon)
    if int(log_base) == 10:
        data = -np.log10(values)
    elif int(log_base) == 2:
        data = -np.log2(values)
    else:
        data = -np.log(values)
    return pd.DataFrame(data, index=spectrum.index, columns=spectrum.columns)

