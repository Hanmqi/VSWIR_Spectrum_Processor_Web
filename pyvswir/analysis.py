import numpy as np
import pandas as pd


def pca(spectrum, n_components=3, center=True, scale=False):
    if spectrum is None or spectrum.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    n_components = int(n_components)
    if n_components < 1:
        raise ValueError("Number of PCA components must be at least 1.")
    values = spectrum.astype(float).values
    x = values.copy()
    if center:
        x = x - np.nanmean(x, axis=0)
    if scale:
        std = np.nanstd(x, axis=0)
        std[std == 0] = 1.0
        x = x / std
    x = np.nan_to_num(x)
    max_components = min(x.shape[0], x.shape[1])
    n_components = min(n_components, max_components)
    u, singular_values, vt = np.linalg.svd(x, full_matrices=False)
    scores = u[:, :n_components] * singular_values[:n_components]
    loadings = vt[:n_components, :]
    eigenvalues = (singular_values ** 2) / max(x.shape[0] - 1, 1)
    explained = eigenvalues / eigenvalues.sum() if eigenvalues.sum() else eigenvalues

    component_names = [f"PC{i + 1}" for i in range(n_components)]
    scores_df = pd.DataFrame(scores, index=spectrum.index, columns=component_names)
    loadings_df = pd.DataFrame(loadings.T, index=spectrum.columns, columns=component_names)
    variance_df = pd.DataFrame({
        "component": component_names,
        "explained_variance_ratio": explained[:n_components],
        "explained_variance_percent": explained[:n_components] * 100.0,
    })
    return scores_df, loadings_df, variance_df
