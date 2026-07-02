from datetime import datetime
from html import escape
from pathlib import Path


def _table_html(frame, max_rows=200):
    if frame is None or frame.empty:
        return "<p>No data.</p>"
    shown = frame.head(max_rows)
    suffix = "" if len(frame) <= max_rows else f"<p>Showing first {max_rows} of {len(frame)} rows.</p>"
    return shown.to_html(index=False, border=0, classes="data-table") + suffix


def export_html_report(path, title, parameters, qc_results=None, peak_results=None, figure_path=None, notes=""):
    path = Path(path)
    fig_html = ""
    if figure_path:
        fig_name = escape(Path(figure_path).name)
        fig_html = f'<h2>Figure</h2><img src="{fig_name}" alt="Spectrum figure" />'

    param_rows = "".join(
        f"<tr><th>{escape(str(k))}</th><td>{escape(str(v))}</td></tr>" for k, v in parameters.items()
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{escape(title)}</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 32px; color: #202124; }}
h1 {{ margin-bottom: 4px; }}
h2 {{ margin-top: 28px; border-bottom: 1px solid #ddd; padding-bottom: 6px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
th, td {{ border: 1px solid #ddd; padding: 6px 8px; text-align: left; }}
th {{ background: #f3f5f7; }}
img {{ max-width: 100%; border: 1px solid #ddd; }}
.meta {{ color: #5f6368; }}
</style>
</head>
<body>
<h1>{escape(title)}</h1>
<p class="meta">Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
<p>{escape(notes)}</p>
<h2>Processing Parameters</h2>
<table>{param_rows}</table>
{fig_html}
<h2>Quality Control</h2>
{_table_html(qc_results)}
<h2>Peak Results</h2>
{_table_html(peak_results)}
</body>
</html>"""
    path.write_text(html, encoding="utf-8")
