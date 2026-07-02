import numpy as np
import pandas as pd


def _range_mask(columns, search_range):
    wavelengths = np.asarray(columns, dtype=float)
    if search_range is None:
        return np.ones_like(wavelengths, dtype=bool)
    low, high = search_range
    return (wavelengths >= low) & (wavelengths <= high)


def parse_search_range(text):
    if not text:
        return None
    normalized = text.replace(",", "-").replace(" ", "")
    parts = [p for p in normalized.split("-") if p]
    if len(parts) != 2:
        raise ValueError("Search range must use the format 2150-2250.")
    low, high = float(parts[0]), float(parts[1])
    if low >= high:
        raise ValueError("Search range minimum must be smaller than maximum.")
    return low, high


def validate_peak_inputs(spectrum, peak_position, search_range=None):
    if spectrum is None or spectrum.empty:
        raise ValueError("No spectra loaded.")
    peak_position = float(peak_position)
    wavelengths = np.asarray(spectrum.columns, dtype=float)
    if peak_position < wavelengths.min() or peak_position > wavelengths.max():
        raise ValueError("Peak position is outside the wavelength range.")
    if search_range is not None:
        low, high = search_range
        if low < wavelengths.min() or high > wavelengths.max():
            raise ValueError("Search range is outside the wavelength range.")
    return peak_position


def find_peak_reflectance(spectrum, peak_position, search_range=None):
    validate_peak_inputs(spectrum, peak_position, search_range)
    wavelengths = np.asarray(spectrum.columns, dtype=float)
    mask = _range_mask(wavelengths, search_range)
    if search_range is None:
        width = 100
        mask = (wavelengths >= peak_position - width) & (wavelengths <= peak_position + width)
    if not mask.any():
        raise ValueError("No wavelengths were found in the search range.")

    rows = []
    local_waves = wavelengths[mask]
    for sample, row in spectrum.astype(float).iterrows():
        values = row.values[mask]
        idx = int(np.nanargmin(values))
        rows.append({
            "sample": sample,
            "peak_position": float(local_waves[idx]),
            "peak_reflectance": float(values[idx]),
            "status": "ok",
        })
    return pd.DataFrame(rows)


def _nearest_level_position(waves, values, target):
    if len(values) == 0:
        return np.nan
    return float(waves[int(np.nanargmin(np.abs(values - target)))])


def find_peak_continuum_removal(spectrum, peak_position, search_range=None, shoulder_threshold=0.01):
    validate_peak_inputs(spectrum, peak_position, search_range)
    wavelengths = np.asarray(spectrum.columns, dtype=float)
    if search_range is None:
        search_range = (peak_position - 100, peak_position + 100)
    mask = _range_mask(wavelengths, search_range)
    if not mask.any():
        raise ValueError("No wavelengths were found in the search range.")

    rows = []
    local_waves = wavelengths[mask]
    for sample, row in spectrum.astype(float).iterrows():
        try:
            values = row.values[mask]
            peak_idx = int(np.nanargmin(values))
            peak_wave = float(local_waves[peak_idx])
            peak_reflectance = float(values[peak_idx])
            depth = float(1.0 - peak_reflectance)

            left_values = values[:peak_idx + 1]
            right_values = values[peak_idx:]
            left_waves = local_waves[:peak_idx + 1]
            right_waves = local_waves[peak_idx:]

            left_shoulder = _nearest_level_position(left_waves, left_values, 1.0)
            right_shoulder = _nearest_level_position(right_waves, right_values, 1.0)
            half_level = peak_reflectance + depth / 2.0
            left_half = _nearest_level_position(left_waves, left_values, half_level)
            right_half = _nearest_level_position(right_waves, right_values, half_level)
            fwhm = float(right_half - left_half) if np.isfinite(left_half) and np.isfinite(right_half) else np.nan
            left_width = peak_wave - left_half if np.isfinite(left_half) else np.nan
            right_width = right_half - peak_wave if np.isfinite(right_half) else np.nan
            symmetry = float(left_width / right_width) if np.isfinite(left_width) and np.isfinite(right_width) and right_width != 0 else np.nan

            status = "ok"
            if abs(values[0] - 1.0) > shoulder_threshold and abs(values[-1] - 1.0) > shoulder_threshold:
                status = "shoulders not near continuum"

            rows.append({
                "sample": sample,
                "left_shoulder": left_shoulder,
                "right_shoulder": right_shoulder,
                "left_half_height": left_half,
                "right_half_height": right_half,
                "peak_position": peak_wave,
                "peak_reflectance": peak_reflectance,
                "absorption_depth": depth,
                "fwhm": fwhm,
                "symmetry": symmetry,
                "status": status,
            })
        except Exception as exc:
            rows.append({
                "sample": sample,
                "left_shoulder": np.nan,
                "right_shoulder": np.nan,
                "left_half_height": np.nan,
                "right_half_height": np.nan,
                "peak_position": np.nan,
                "peak_reflectance": np.nan,
                "absorption_depth": np.nan,
                "fwhm": np.nan,
                "symmetry": np.nan,
                "status": str(exc),
            })
    return pd.DataFrame(rows)


def parse_peak_positions(text):
    if not text or not text.strip():
        raise ValueError("At least one peak position is required.")
    parts = [p.strip() for p in text.replace(";", ",").split(",") if p.strip()]
    return [float(p) for p in parts]


def parse_search_ranges(text, peak_positions, default_half_width=100):
    if not text or not text.strip():
        return [(p - default_half_width, p + default_half_width) for p in peak_positions]
    chunks = [c.strip() for c in text.replace(";", ",").split(",") if c.strip()]
    ranges = [parse_search_range(chunk) for chunk in chunks]
    if len(ranges) == 1 and len(peak_positions) > 1:
        return ranges * len(peak_positions)
    if len(ranges) != len(peak_positions):
        raise ValueError("Search range count must be 1 or match the number of peak positions.")
    return ranges


def find_multi_peak_reflectance(spectrum, peak_positions, search_ranges=None):
    rows = []
    if search_ranges is None:
        search_ranges = [(p - 100, p + 100) for p in peak_positions]
    for peak_position, search_range in zip(peak_positions, search_ranges):
        result = find_peak_reflectance(spectrum, peak_position, search_range)
        result.insert(1, "target_peak", float(peak_position))
        result.insert(2, "search_range", f"{search_range[0]:g}-{search_range[1]:g}")
        rows.append(result)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def find_multi_peak_continuum_removal(spectrum, peak_positions, search_ranges=None, shoulder_threshold=0.01):
    rows = []
    if search_ranges is None:
        search_ranges = [(p - 100, p + 100) for p in peak_positions]
    for peak_position, search_range in zip(peak_positions, search_ranges):
        result = find_peak_continuum_removal(spectrum, peak_position, search_range, shoulder_threshold)
        result.insert(1, "target_peak", float(peak_position))
        result.insert(2, "search_range", f"{search_range[0]:g}-{search_range[1]:g}")
        rows.append(result)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
