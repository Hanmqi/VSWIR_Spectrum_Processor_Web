from __future__ import annotations

import base64
import html
import io
import json
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from pyvswir import analysis, dispose, find, quality, read

APP_TITLE = "VSWIR Spectrum Processor Web"
AUTHOR_NAME = "Hanmqi"
AUTHOR_EMAIL = "blkmoo@163.com"
GROUP_COLORS = {
    "Ungrouped": "#6b7280", "Group A": "#2563eb", "Group B": "#dc2626",
    "Group C": "#16a34a", "Group D": "#7c3aed", "Group E": "#f97316",
}
DEFAULTS = {
    "plot_mode": "Current Spectra", "plot_min": "350", "plot_max": "2500",
    "crop_min": "350", "crop_max": "2500", "resample_start": "350",
    "resample_end": "2500", "resample_step": "10", "breakpoints": "1000, 1800",
    "sg_window": 11, "sg_poly": 2, "moving_window": 5,
    "norm_method": "minmax", "absorbance_base": "10", "derivative_interval": 1,
    "peak_positions": "1400,1900,2200",
    "search_ranges": "1350-1450,1850-1950,2150-2250",
    "shoulder_threshold": 0.01, "pca_components": 3,
    "pca_center": True, "pca_scale": False,
}

st.set_page_config(page_title=APP_TITLE, page_icon="V", layout="wide")
st.markdown("""
<style>
.block-container { padding-top: 1.1rem; padding-bottom: 2rem; }
div[data-testid="stMetric"] { background: #f8fafc; border: 1px solid #e5e7eb; border-radius: 8px; padding: 8px 10px; }
div[data-testid="stDataFrame"] { border: 1px solid #e5e7eb; border-radius: 8px; }
.author-line { margin-top: -0.35rem; margin-bottom: 0.45rem; color: #64748b; font-size: 0.95rem; }
.author-line a { color: #2563eb; text-decoration: none; }
.author-line a:hover { text-decoration: underline; }
</style>
""", unsafe_allow_html=True)


def empty_frame() -> pd.DataFrame:
    return pd.DataFrame()


def init_state() -> None:
    frame_keys = [
        "original_spectra", "current_spectra", "continuum_spectra", "first_derivative",
        "second_derivative", "qc_results", "peak_results", "pca_scores",
        "pca_loadings", "pca_variance",
    ]
    for key in frame_keys:
        st.session_state.setdefault(key, empty_frame())
    st.session_state.setdefault("sample_groups", {})
    st.session_state.setdefault("selected_samples", [])
    st.session_state.setdefault("undo_stack", [])
    st.session_state.setdefault("redo_stack", [])
    st.session_state.setdefault("status", "Ready.")
    for key, value in DEFAULTS.items():
        st.session_state.setdefault(key, value)

    pending_plot_mode = st.session_state.pop("pending_plot_mode", None)
    if pending_plot_mode:
        st.session_state["plot_mode"] = pending_plot_mode

    pending = st.session_state.pop("pending_config", None)
    if isinstance(pending, dict):
        for key in DEFAULTS:
            if key in pending:
                st.session_state[key] = pending[key]
        st.session_state.status = "Configuration loaded."


init_state()


def set_status(message: str) -> None:
    st.session_state.status = message


def set_plot_mode(mode: str) -> None:
    st.session_state.pending_plot_mode = mode


def optional_float(text: str | None) -> float | None:
    if text is None or str(text).strip() == "":
        return None
    return float(str(text).strip())


def parse_breakpoints(text: str) -> list[float]:
    return [float(p.strip()) for p in text.replace(";", ",").split(",") if p.strip()]


def selected_samples() -> list[str]:
    loaded = list(st.session_state.current_spectra.index.astype(str)) if not st.session_state.current_spectra.empty else []
    return [s for s in st.session_state.selected_samples if s in loaded]


def selected_frame(frame: pd.DataFrame | None = None) -> pd.DataFrame:
    data = st.session_state.current_spectra if frame is None else frame
    if data is None or data.empty:
        return empty_frame()
    selected = selected_samples()
    return data.loc[selected] if selected else data.iloc[0:0]


def push_current_state() -> None:
    current = st.session_state.current_spectra
    if current is not None and not current.empty:
        st.session_state.undo_stack.append(current.copy())
        st.session_state.undo_stack = st.session_state.undo_stack[-30:]
        st.session_state.redo_stack = []


def set_current_spectra(frame: pd.DataFrame, message: str, push_history: bool = True) -> None:
    if push_history:
        push_current_state()
    st.session_state.current_spectra = frame.copy()
    set_plot_mode("Current Spectra")
    set_status(message)


def load_uploaded_spectra(uploaded_files) -> pd.DataFrame:
    if not uploaded_files:
        raise ValueError("Please upload at least one spectrum file.")
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for uploaded in uploaded_files:
            target = Path(tmp) / Path(uploaded.name).name
            target.write_bytes(uploaded.getvalue())
            paths.append(str(target))
        spectra = read.read_spectra(paths)
    return read.validate_spectra(spectra)


def load_uploaded_metadata(uploaded_file) -> pd.DataFrame:
    suffix = Path(uploaded_file.name).suffix.lower()
    buffer = io.BytesIO(uploaded_file.getvalue())
    if suffix == ".csv":
        metadata = pd.read_csv(buffer)
    elif suffix in {".xlsx", ".xls"}:
        metadata = pd.read_excel(buffer)
    else:
        raise ValueError("Metadata must be CSV or Excel.")
    if not {"sample", "group"}.issubset(set(metadata.columns)):
        raise ValueError("Metadata must contain sample and group columns.")
    return metadata


def apply_metadata(metadata: pd.DataFrame) -> None:
    groups = dict(zip(metadata["sample"].astype(str), metadata["group"].astype(str)))
    for sample in st.session_state.current_spectra.index.astype(str):
        if sample in groups:
            st.session_state.sample_groups[sample] = groups[sample]
    set_status(f"Loaded metadata for {len(groups)} samples.")


def filter_results_to_selection(frame: pd.DataFrame) -> pd.DataFrame:
    if frame is None or frame.empty or "sample" not in frame.columns:
        return frame
    selected = set(selected_samples())
    return frame[frame["sample"].astype(str).isin(selected)].reset_index(drop=True) if selected else frame.iloc[0:0]


def group_for_sample(sample: str) -> str:
    return st.session_state.sample_groups.get(str(sample), "Ungrouped")


def figure_for_spectra(frame: pd.DataFrame, title: str, include_peaks: bool = True):
    fig, ax = plt.subplots(figsize=(11, 6), dpi=120)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    if frame is None or frame.empty:
        ax.text(0.5, 0.5, "No spectra selected", ha="center", va="center", transform=ax.transAxes, color="#6b7280")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
    else:
        x = np.asarray(frame.columns, dtype=float)
        show_labels = len(frame) <= 18
        for sample, row in frame.astype(float).iterrows():
            group = group_for_sample(sample)
            label = f"{sample} ({group})" if show_labels else None
            ax.plot(x, row.values, linewidth=1.2, alpha=0.9, color=GROUP_COLORS.get(group), label=label)
        if include_peaks and not st.session_state.peak_results.empty:
            peaks = filter_results_to_selection(st.session_state.peak_results)
            if {"sample", "peak_position"}.issubset(peaks.columns):
                for _, peak in peaks.iterrows():
                    sample = str(peak["sample"])
                    if sample in frame.index and pd.notna(peak["peak_position"]):
                        wave = float(peak["peak_position"])
                        y = float(np.interp(wave, x, frame.loc[sample].astype(float).values))
                        ax.scatter([wave], [y], color="#111827", s=24, zorder=4)
        xmin, xmax = optional_float(st.session_state.plot_min), optional_float(st.session_state.plot_max)
        if xmin is not None or xmax is not None:
            ax.set_xlim(left=xmin, right=xmax)
        if show_labels:
            ax.legend(fontsize=8, loc="best", frameon=False)
    ax.set_title(title, fontsize=13, weight="bold")
    ax.set_xlabel("Wavelength (nm)")
    ax.set_ylabel("Value")
    ax.grid(True, color="#e5e7eb", linewidth=0.7)
    fig.tight_layout()
    return fig


def figure_for_pca():
    fig, ax = plt.subplots(figsize=(11, 6), dpi=120)
    scores = st.session_state.pca_scores
    if scores is None or scores.empty or scores.shape[1] < 2:
        ax.text(0.5, 0.5, "Run PCA to show scores", ha="center", va="center", transform=ax.transAxes, color="#6b7280")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
    else:
        for sample, row in scores.iterrows():
            group = group_for_sample(sample)
            ax.scatter(row["PC1"], row["PC2"], s=46, color=GROUP_COLORS.get(group, "#2563eb"), label=group)
            ax.annotate(str(sample), (row["PC1"], row["PC2"]), textcoords="offset points", xytext=(4, 4), fontsize=8)
        handles, labels = ax.get_legend_handles_labels()
        unique = dict(zip(labels, handles))
        ax.legend(unique.values(), unique.keys(), frameon=False)
    ax.set_title("PCA Scores", fontsize=13, weight="bold")
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.grid(True, color="#e5e7eb", linewidth=0.7)
    fig.tight_layout()
    return fig


def active_plot():
    mode = st.session_state.plot_mode
    if mode == "Original Spectra":
        return figure_for_spectra(selected_frame(st.session_state.original_spectra), "Original Spectra")
    if mode == "Continuum-Removed Spectra":
        return figure_for_spectra(selected_frame(st.session_state.continuum_spectra), "Continuum-Removed Spectra")
    if mode == "First Derivative":
        return figure_for_spectra(selected_frame(st.session_state.first_derivative), "First Derivative", include_peaks=False)
    if mode == "Second Derivative":
        return figure_for_spectra(selected_frame(st.session_state.second_derivative), "Second Derivative", include_peaks=False)
    if mode == "PCA Scores":
        return figure_for_pca()
    return figure_for_spectra(selected_frame(st.session_state.current_spectra), "Current Spectra")


def fig_png_bytes(fig) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=180, bbox_inches="tight")
    return buffer.getvalue()


def csv_bytes(frame: pd.DataFrame) -> bytes:
    data = frame.copy()
    data.index.name = data.index.name or "sample"
    return data.to_csv().encode("utf-8-sig")


def excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        wrote = False
        for name, frame in sheets.items():
            if frame is None or frame.empty:
                continue
            frame.to_excel(writer, sheet_name=name[:31], index=True)
            wrote = True
        if not wrote:
            pd.DataFrame({"message": ["No data available"]}).to_excel(writer, sheet_name="Empty", index=False)
    return buffer.getvalue()



def spectra_export_frames() -> dict[str, pd.DataFrame]:
    return {
        "Original Spectra": st.session_state.original_spectra,
        "Current Spectra": st.session_state.current_spectra,
        "Continuum-Removed Spectra": st.session_state.continuum_spectra,
        "First Derivative": st.session_state.first_derivative,
        "Second Derivative": st.session_state.second_derivative,
    }


def frame_for_sample_scope(frame: pd.DataFrame, scope: str) -> pd.DataFrame:
    if frame is None or frame.empty:
        return empty_frame()
    if scope == "Selected Samples":
        selected = [sample for sample in selected_samples() if sample in frame.index]
        return frame.loc[selected] if selected else frame.iloc[0:0]
    return frame


def export_file_name(label: str, extension: str) -> str:
    safe = label.lower().replace("-", "").replace(" ", "_")
    return f"{safe}.{extension}"

def current_config() -> dict:
    return {key: st.session_state[key] for key in DEFAULTS if key in st.session_state}


def html_report_bytes(fig) -> bytes:
    image = base64.b64encode(fig_png_bytes(fig)).decode("ascii")
    params = "".join(f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>" for k, v in current_config().items())
    qc_html = st.session_state.qc_results.to_html(index=False, border=0) if not st.session_state.qc_results.empty else "<p>No QC results.</p>"
    peak_html = st.session_state.peak_results.to_html(index=False, border=0) if not st.session_state.peak_results.empty else "<p>No peak results.</p>"
    pca_html = st.session_state.pca_variance.to_html(index=False, border=0) if not st.session_state.pca_variance.empty else "<p>No PCA results.</p>"
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8" />
<title>{APP_TITLE} Report</title><style>
body {{ font-family: Arial, sans-serif; margin: 32px; color: #111827; }}
h2 {{ margin-top: 28px; border-bottom: 1px solid #e5e7eb; padding-bottom: 6px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
th, td {{ border: 1px solid #e5e7eb; padding: 6px 8px; text-align: left; }}
th {{ background: #f3f4f6; }} img {{ max-width: 100%; border: 1px solid #e5e7eb; }}
</style></head><body><h1>{APP_TITLE} Report</h1><p>Generated from the Streamlit web application.</p>
<h2>Figure</h2><img src="data:image/png;base64,{image}" alt="Current figure" />
<h2>Parameters</h2><table>{params}</table><h2>Quality Control</h2>{qc_html}
<h2>Peak Results</h2>{peak_html}<h2>PCA Variance</h2>{pca_html}</body></html>"""
    return doc.encode("utf-8")


def run_qc() -> None:
    frame = selected_frame()
    st.session_state.qc_results = quality.quality_control(frame)
    set_status(f"QC completed for {len(st.session_state.qc_results)} samples.")


def run_raw_peaks() -> None:
    peak_positions = find.parse_peak_positions(st.session_state.peak_positions)
    search_ranges = find.parse_search_ranges(st.session_state.search_ranges, peak_positions)
    results = find.find_multi_peak_reflectance(selected_frame(), peak_positions, search_ranges)
    st.session_state.peak_results = filter_results_to_selection(results)
    set_plot_mode("Current Spectra")
    set_status(f"Raw peak extraction completed: {len(st.session_state.peak_results)} rows.")


def run_cr_peaks() -> None:
    if st.session_state.continuum_spectra.empty:
        st.session_state.continuum_spectra = dispose.continuum_removal(st.session_state.current_spectra)
    peak_positions = find.parse_peak_positions(st.session_state.peak_positions)
    search_ranges = find.parse_search_ranges(st.session_state.search_ranges, peak_positions)
    results = find.find_multi_peak_continuum_removal(
        selected_frame(st.session_state.continuum_spectra), peak_positions, search_ranges, float(st.session_state.shoulder_threshold)
    )
    st.session_state.peak_results = filter_results_to_selection(results)
    set_plot_mode("Continuum-Removed Spectra")
    set_status(f"Continuum-removed peak extraction completed: {len(st.session_state.peak_results)} rows.")


def run_pca() -> None:
    scores, loadings, variance = analysis.pca(
        selected_frame(), st.session_state.pca_components, st.session_state.pca_center, st.session_state.pca_scale
    )
    st.session_state.pca_scores = scores
    st.session_state.pca_loadings = loadings
    st.session_state.pca_variance = variance
    set_plot_mode("PCA Scores")
    set_status(f"PCA completed with {scores.shape[1] if not scores.empty else 0} components.")


def run_batch() -> None:
    if st.session_state.original_spectra.empty:
        raise ValueError("Load spectra first.")
    st.session_state.current_spectra = st.session_state.original_spectra.copy()
    corrected = dispose.correct(st.session_state.current_spectra, parse_breakpoints(st.session_state.breakpoints))
    denoised = dispose.denoise(corrected, int(st.session_state.sg_window), int(st.session_state.sg_poly))
    st.session_state.current_spectra = denoised.copy()
    st.session_state.continuum_spectra = dispose.continuum_removal(denoised)
    st.session_state.qc_results = quality.quality_control(selected_frame())
    peak_positions = find.parse_peak_positions(st.session_state.peak_positions)
    search_ranges = find.parse_search_ranges(st.session_state.search_ranges, peak_positions)
    results = find.find_multi_peak_continuum_removal(
        selected_frame(st.session_state.continuum_spectra), peak_positions, search_ranges, float(st.session_state.shoulder_threshold)
    )
    st.session_state.peak_results = filter_results_to_selection(results)
    set_plot_mode("Continuum-Removed Spectra")
    set_status(f"Batch completed: {len(st.session_state.peak_results)} peak rows.")


st.title(APP_TITLE)
st.markdown(f'<div class="author-line">{AUTHOR_NAME} · <a href="mailto:{AUTHOR_EMAIL}">{AUTHOR_EMAIL}</a></div>', unsafe_allow_html=True)
st.caption("Upload spectra, choose samples, preprocess, extract peaks, run PCA, and export reports in a browser.")
loaded = not st.session_state.current_spectra.empty
metrics = st.columns(4)
if loaded:
    waves = np.asarray(st.session_state.current_spectra.columns, dtype=float)
    metrics[0].metric("Samples", len(st.session_state.current_spectra))
    metrics[1].metric("Bands", st.session_state.current_spectra.shape[1])
    metrics[2].metric("Range", f"{waves.min():g}-{waves.max():g} nm")
    metrics[3].metric("Selected", len(selected_samples()))
else:
    metrics[0].metric("Samples", 0)
    metrics[1].metric("Bands", 0)
    metrics[2].metric("Range", "-")
    metrics[3].metric("Selected", 0)

left, right = st.columns([2.1, 1.05], gap="large")
with left:
    with st.container(height=760, border=False):
        display_options = ["Original Spectra", "Current Spectra", "Continuum-Removed Spectra", "First Derivative", "Second Derivative", "PCA Scores"]
        st.selectbox("Display", display_options, key="plot_mode")
        current_fig = active_plot()
        st.pyplot(current_fig, clear_figure=False)
        st.info(st.session_state.status)
        result_tabs = st.tabs(["Results", "Quality Control", "PCA"])
        with result_tabs[0]:
            st.caption("No peak results yet.") if st.session_state.peak_results.empty else st.dataframe(st.session_state.peak_results, use_container_width=True, height=260)
        with result_tabs[1]:
            st.caption("No QC results yet.") if st.session_state.qc_results.empty else st.dataframe(st.session_state.qc_results, use_container_width=True, height=260)
        with result_tabs[2]:
            if st.session_state.pca_scores.empty:
                st.caption("No PCA results yet.")
            else:
                st.dataframe(st.session_state.pca_scores, use_container_width=True, height=180)
                st.dataframe(st.session_state.pca_variance, use_container_width=True, height=140)

with right:
    with st.container(height=760, border=False):
        tabs = st.tabs(["1 Data", "2 Preprocess", "3 Analyze", "4 Output", "Help"])

        with tabs[0]:
            uploaded = st.file_uploader("Load Spectra", type=["asd", "txt", "csv", "xlsx", "xls"], accept_multiple_files=True)
            if st.button("Load Spectra", type="primary", use_container_width=True, key="data_load_spectra_button"):
                try:
                    spectra = load_uploaded_spectra(uploaded)
                    st.session_state.original_spectra = spectra.copy()
                    st.session_state.current_spectra = spectra.copy()
                    st.session_state.continuum_spectra = empty_frame()
                    st.session_state.first_derivative = empty_frame()
                    st.session_state.second_derivative = empty_frame()
                    st.session_state.peak_results = empty_frame()
                    st.session_state.qc_results = empty_frame()
                    st.session_state.pca_scores = empty_frame()
                    st.session_state.pca_loadings = empty_frame()
                    st.session_state.pca_variance = empty_frame()
                    st.session_state.sample_groups = {str(sample): "Ungrouped" for sample in spectra.index}
                    st.session_state.selected_samples = list(spectra.index.astype(str))
                    st.session_state.undo_stack = []
                    st.session_state.redo_stack = []
                    set_plot_mode("Current Spectra")
                    set_status(f"Loaded {len(spectra)} spectra.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            if loaded:
                query = st.text_input("Search Samples", "")
                all_samples = list(st.session_state.current_spectra.index.astype(str))
                visible_samples = [s for s in all_samples if query.lower() in s.lower()]
                c1, c2 = st.columns(2)
                if c1.button("Select Visible", use_container_width=True, key="data_select_visible_button"):
                    st.session_state.selected_samples = visible_samples
                    st.rerun()
                if c2.button("Clear", use_container_width=True, key="data_clear_selection_button"):
                    st.session_state.selected_samples = []
                    st.rerun()
                visible_selected = [s for s in st.session_state.selected_samples if s in visible_samples]
                chosen = st.multiselect("Samples", visible_samples, default=visible_selected)
                hidden_selected = [s for s in st.session_state.selected_samples if s not in visible_samples]
                merged_selection = hidden_selected + [s for s in chosen if s not in hidden_selected]
                if merged_selection != st.session_state.selected_samples:
                    st.session_state.selected_samples = merged_selection
                group_name = st.text_input("Group Name", "Group A")
                if st.button("Assign Group", use_container_width=True, key="data_assign_group_button"):
                    for sample in selected_samples():
                        st.session_state.sample_groups[sample] = group_name
                    set_status(f"Assigned {len(selected_samples())} samples to {group_name}.")
                    st.rerun()

                metadata_file = st.file_uploader("Load Metadata", type=["csv", "xlsx", "xls"], accept_multiple_files=False)
                if st.button("Apply Metadata", use_container_width=True, key="data_apply_metadata_button"):
                    try:
                        if metadata_file is None:
                            raise ValueError("Please upload a metadata file first.")
                        apply_metadata(load_uploaded_metadata(metadata_file))
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
                if st.button("Run QC", use_container_width=True, key="data_run_qc_button"):
                    try:
                        run_qc()
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        with tabs[1]:
            st.subheader("Range")
            st.text_input("Plot Min", key="plot_min")
            st.text_input("Plot Max", key="plot_max")
            st.text_input("Crop Min", key="crop_min")
            st.text_input("Crop Max", key="crop_max")
            if st.button("Crop", use_container_width=True, key="pre_crop_button"):
                try:
                    frame = dispose.crop_wavelength(st.session_state.current_spectra, optional_float(st.session_state.crop_min), optional_float(st.session_state.crop_max))
                    set_current_spectra(frame, "Crop completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            r1, r2, r3 = st.columns(3)
            r1.text_input("Start", key="resample_start")
            r2.text_input("End", key="resample_end")
            r3.text_input("Step", key="resample_step")
            if st.button("Resample", use_container_width=True, key="pre_resample_button"):
                try:
                    frame = dispose.resample(st.session_state.current_spectra, optional_float(st.session_state.resample_start), optional_float(st.session_state.resample_end), float(st.session_state.resample_step))
                    set_current_spectra(frame, "Resampling completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            st.subheader("Correction and Smoothing")
            st.text_input("Breakpoints", key="breakpoints")
            if st.button("Correct", use_container_width=True, key="pre_correct_button"):
                try:
                    set_current_spectra(dispose.correct(st.session_state.current_spectra, parse_breakpoints(st.session_state.breakpoints)), "Breakpoint correction completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            c1, c2 = st.columns(2)
            c1.number_input("SG Window", min_value=3, max_value=999, step=2, key="sg_window")
            c2.number_input("SG Polynomial", min_value=1, max_value=10, step=1, key="sg_poly")
            if st.button("Savitzky-Golay", use_container_width=True, key="pre_sg_button"):
                try:
                    set_current_spectra(dispose.denoise(st.session_state.current_spectra, st.session_state.sg_window, st.session_state.sg_poly), "Savitzky-Golay smoothing completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            st.number_input("Moving Avg Window", min_value=1, max_value=999, step=1, key="moving_window")
            if st.button("Moving Average", use_container_width=True, key="pre_moving_average_button"):
                try:
                    set_current_spectra(dispose.moving_average(st.session_state.current_spectra, st.session_state.moving_window), "Moving average completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            if st.button("Continuum", use_container_width=True, key="pre_continuum_button"):
                try:
                    st.session_state.continuum_spectra = dispose.continuum_removal(st.session_state.current_spectra)
                    set_plot_mode("Continuum-Removed Spectra")
                    set_status("Continuum removal completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            st.subheader("Transform")
            st.selectbox("Normalize", ["minmax", "max", "area"], key="norm_method")
            if st.button("Normalize", use_container_width=True, key="pre_normalize_button"):
                try:
                    set_current_spectra(dispose.normalize(st.session_state.current_spectra, st.session_state.norm_method), "Normalization completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            t1, t2 = st.columns(2)
            if t1.button("SNV", use_container_width=True, key="pre_snv_button"):
                try:
                    set_current_spectra(dispose.snv(st.session_state.current_spectra), "SNV completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            if t2.button("MSC", use_container_width=True, key="pre_msc_button"):
                try:
                    set_current_spectra(dispose.msc(st.session_state.current_spectra), "MSC completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            st.selectbox("Absorbance Base", ["10", "2", "e"], key="absorbance_base")
            if st.button("Absorbance", use_container_width=True, key="pre_absorbance_button"):
                try:
                    base = np.e if st.session_state.absorbance_base == "e" else int(st.session_state.absorbance_base)
                    set_current_spectra(dispose.absorbance(st.session_state.current_spectra, base), "Absorbance conversion completed.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            st.number_input("Derivative Interval (bands)", min_value=1, max_value=999, step=1, key="derivative_interval")
            d1, d2 = st.columns(2)
            if d1.button("1st Derivative", use_container_width=True, key="pre_first_derivative_button"):
                try:
                    st.session_state.first_derivative = dispose.derivative(st.session_state.current_spectra, 1, st.session_state.derivative_interval)
                    set_plot_mode("First Derivative")
                    set_status(f"First derivative completed. Interval: {st.session_state.derivative_interval} bands.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            if d2.button("2nd Derivative", use_container_width=True, key="pre_second_derivative_button"):
                try:
                    st.session_state.second_derivative = dispose.derivative(st.session_state.current_spectra, 2, st.session_state.derivative_interval)
                    set_plot_mode("Second Derivative")
                    set_status(f"Second derivative completed. Interval: {st.session_state.derivative_interval} bands.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            st.subheader("History")
            h1, h2, h3 = st.columns(3)
            if h1.button("Undo", use_container_width=True, key="history_undo_button"):
                if st.session_state.undo_stack:
                    st.session_state.redo_stack.append(st.session_state.current_spectra.copy())
                    st.session_state.current_spectra = st.session_state.undo_stack.pop()
                    set_status("Undo completed.")
                    st.rerun()
                else:
                    st.warning("No preprocessing step to undo.")
            if h2.button("Redo", use_container_width=True, key="history_redo_button"):
                if st.session_state.redo_stack:
                    st.session_state.undo_stack.append(st.session_state.current_spectra.copy())
                    st.session_state.current_spectra = st.session_state.redo_stack.pop()
                    set_status("Redo completed.")
                    st.rerun()
                else:
                    st.warning("No preprocessing step to redo.")
            if h3.button("Reset", use_container_width=True, key="history_reset_button"):
                if not st.session_state.original_spectra.empty:
                    push_current_state()
                    st.session_state.current_spectra = st.session_state.original_spectra.copy()
                    set_plot_mode("Current Spectra")
                    set_status("Reset to original spectra.")
                    st.rerun()

        with tabs[2]:
            st.subheader("Peak Analysis")
            st.text_area("Peak Positions", key="peak_positions", height=80)
            st.text_area("Search Ranges", key="search_ranges", height=80)
            st.number_input("Shoulder Threshold", min_value=0.0, max_value=1.0, step=0.005, format="%.3f", key="shoulder_threshold")
            a1, a2 = st.columns(2)
            if a1.button("Find Raw Peaks", use_container_width=True, key="analysis_raw_peaks_button"):
                try:
                    run_raw_peaks()
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            if a2.button("Find CR Peaks", use_container_width=True, key="analysis_cr_peaks_button"):
                try:
                    run_cr_peaks()
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            st.subheader("PCA")
            st.number_input("Components", min_value=1, max_value=20, step=1, key="pca_components")
            st.checkbox("Center", key="pca_center")
            st.checkbox("Scale", key="pca_scale")
            if st.button("Run PCA", use_container_width=True, key="analysis_run_pca_button"):
                try:
                    run_pca()
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        with tabs[3]:
            if st.button("Run Batch", type="primary", use_container_width=True, key="output_run_batch_button"):
                try:
                    run_batch()
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            if st.button("Run QC", use_container_width=True, key="output_run_qc_button"):
                try:
                    run_qc()
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            st.subheader("Configuration")
            st.download_button(
                "Download Config JSON",
                data=json.dumps(current_config(), indent=2).encode("utf-8"),
                file_name="vswir_config.json",
                mime="application/json",
                use_container_width=True,
            )
            config_file = st.file_uploader("Load Config JSON", type=["json"], accept_multiple_files=False)
            if st.button("Apply Config", use_container_width=True, key="output_apply_config_button"):
                try:
                    if config_file is None:
                        raise ValueError("Please upload a config JSON file first.")
                    st.session_state.pending_config = json.loads(config_file.getvalue().decode("utf-8"))
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            st.subheader("Export")
            export_frames = spectra_export_frames()
            spectra_type = st.selectbox(
                "Spectra to Save",
                list(export_frames.keys()),
                key="output_spectra_type",
            )
            sample_scope = st.radio(
                "Samples to Save",
                ["Selected Samples", "All Samples"],
                horizontal=True,
                key="output_sample_scope",
            )
            source_spectra = export_frames[spectra_type]
            spectra_to_save = frame_for_sample_scope(source_spectra, sample_scope)

            if source_spectra.empty:
                st.warning(f"{spectra_type} has not been generated yet.")
                if spectra_type == "Continuum-Removed Spectra" and not st.session_state.current_spectra.empty:
                    if st.button("Generate CR Spectra", use_container_width=True, key="output_generate_cr_button"):
                        st.session_state.continuum_spectra = dispose.continuum_removal(st.session_state.current_spectra)
                        set_plot_mode("Continuum-Removed Spectra")
                        set_status("Continuum-removed spectra generated.")
                        st.rerun()
            elif spectra_to_save.empty:
                st.warning("No samples are selected for this export.")

            st.download_button(
                "Download Selected Spectra CSV",
                data=csv_bytes(spectra_to_save),
                file_name=export_file_name(spectra_type, "csv"),
                mime="text/csv",
                use_container_width=True,
                disabled=spectra_to_save.empty,
            )
            st.download_button(
                "Download Results Excel",
                data=excel_bytes({
                    spectra_type: spectra_to_save,
                    "Peak Results": st.session_state.peak_results,
                    "Quality Control": st.session_state.qc_results,
                    "PCA Scores": st.session_state.pca_scores,
                    "PCA Loadings": st.session_state.pca_loadings,
                    "PCA Variance": st.session_state.pca_variance,
                }),
                file_name="vswir_results.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
            st.download_button(
                "Download Figure PNG",
                data=fig_png_bytes(current_fig),
                file_name="vswir_figure.png",
                mime="image/png",
                use_container_width=True,
            )
            st.download_button(
                "Download HTML Report",
                data=html_report_bytes(current_fig),
                file_name="vswir_report.html",
                mime="text/html",
                use_container_width=True,
            )

        with tabs[4]:
            language = st.radio("Language", ["中文", "English"], horizontal=True)
            doc_path = Path(__file__).parent / "docs" / ("help_zh_CN.md" if language == "中文" else "help_en_US.md")
            try:
                st.markdown(doc_path.read_text(encoding="utf-8"))
            except Exception as exc:
                st.error(f"Unable to load help document: {exc}")










