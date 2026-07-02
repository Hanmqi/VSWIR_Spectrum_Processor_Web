import numpy as np
import pandas as pd


def quality_control(spectrum, reflectance_min=0.0, reflectance_max=1.2, jump_threshold=0.15, noise_threshold=0.08):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame(columns=["sample", "qc_status", "issues", "min_reflectance", "max_reflectance", "max_jump", "noise_score"])

    rows = []
    values = spectrum.astype(float)
    for sample, row in values.iterrows():
        arr = row.to_numpy(dtype=float)
        issues = []
        finite = np.isfinite(arr)
        if not finite.all():
            issues.append("missing or non-finite values")
        clean = arr[finite]
        if clean.size == 0:
            rows.append({
                "sample": sample,
                "qc_status": "Failed",
                "issues": "no valid values",
                "min_reflectance": np.nan,
                "max_reflectance": np.nan,
                "max_jump": np.nan,
                "noise_score": np.nan,
            })
            continue

        min_ref = float(np.nanmin(clean))
        max_ref = float(np.nanmax(clean))
        diffs = np.diff(clean)
        max_jump = float(np.nanmax(np.abs(diffs))) if diffs.size else 0.0
        noise_score = float(np.nanstd(diffs)) if diffs.size else 0.0

        if min_ref < reflectance_min:
            issues.append("negative reflectance")
        if max_ref > reflectance_max:
            issues.append("reflectance above expected range")
        if max_jump > jump_threshold:
            issues.append("large spectral jump")
        if noise_score > noise_threshold:
            issues.append("high noise")

        status = "Pass"
        if issues:
            status = "Warning"
        if "missing or non-finite values" in issues:
            status = "Failed"

        rows.append({
            "sample": sample,
            "qc_status": status,
            "issues": "; ".join(issues) if issues else "",
            "min_reflectance": min_ref,
            "max_reflectance": max_ref,
            "max_jump": max_jump,
            "noise_score": noise_score,
        })
    return pd.DataFrame(rows)
