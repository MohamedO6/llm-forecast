"""Share results in the formats people already use: an Excel workbook, a PDF, a single HTML page
and Parquet files.

Everything is built from the files a run already wrote (the CSV tables, summary.json and the
chart and card images), so nothing is recomputed and the numbers match the run exactly. Nothing
is sent anywhere: files are written next to the results.

    from llm_forecast import export_results
    export_results("results/llm_forecast", ["excel", "pdf", "html"],
                   price_check="results/price_check")
"""

from __future__ import annotations

import base64
import html
import json
import math
import os
from typing import Dict, Iterable, List, Optional

import pandas as pd

from . import __version__
from .report import csv_unsafe, fmt_money, fmt_tokens, pct

FORMATS = ("excel", "pdf", "html", "parquet")

TABLES = [  # (file, name, Excel sheet)
    ("forecast_models.csv", "models", "Models"),
    ("forecast_providers.csv", "providers", "Providers"),
    ("method_comparison.csv", "comparison", "Methods"),
    ("model_stages.csv", "stages", "Stages"),
    ("account_segments.csv", "account_segments", "Segments"),
    ("accounts_now.csv", "accounts_now", "Accounts now"),
]


# ----------------------------------------------------------------------------- reading

def _read_run(folder: str) -> Dict:
    path = os.path.join(folder, "summary.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"No forecast found in {folder}. Run 'llm-forecast run' first.")
    with open(path) as f:
        summary = json.load(f)
    tables = {}
    for fname, name, _sheet in TABLES:
        p = os.path.join(folder, fname)
        if os.path.exists(p) and os.path.getsize(p) > 2:  # a table with no rows is written empty
            try:
                tables[name] = csv_unsafe(pd.read_csv(p))
            except pd.errors.EmptyDataError:
                continue
    images = {k: os.path.join(folder, v) for k, v in (("chart", "chart.png"), ("card", "card.png"))
              if os.path.exists(os.path.join(folder, v))}
    return {"summary": summary, "tables": tables, "images": images, "folder": folder}


def _read_price(folder: Optional[str]) -> Optional[Dict]:
    if not folder:
        return None
    path = os.path.join(folder, "price_check.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"No price check found in {folder}. Run 'llm-forecast price-check' first.")
    with open(path) as f:
        data = json.load(f)
    card = os.path.join(folder, "price_check_card.png")
    return {"data": data, "card": card if os.path.exists(card) else None}


# ----------------------------------------------------------------------------- small tables

def _summary_rows(summary: Dict) -> List[tuple]:
    t, a = summary["total"], summary.get("accuracy", {})
    rows = [("Forecast window", f"{t['horizon_days']} days from {t['forecast_start']}"),
            ("Expected tokens", fmt_tokens(t["tokens_forecast"])),
            ("Range, low to high", f"{fmt_tokens(t['tokens_low'])} to {fmt_tokens(t['tokens_high'])}")]
    if t.get("spend_forecast") is not None:
        rows += [("Expected spend", fmt_money(t["spend_forecast"])),
                 ("Spend range, low to high", f"{fmt_money(t['spend_low'])} to {fmt_money(t['spend_high'])}")]
    if a.get("best_method"):
        rows.append(("Best method on your history", a["best_method"]))
    cut = a.get("error_cut_vs_avg28_pct")
    if isinstance(cut, (int, float)) and math.isfinite(cut):
        rows.append(("Error vs 28-day average (per model)", f"{cut:.0f}% " + ("lower" if cut >= 0 else "higher")))
    for n in summary.get("notes", []):
        rows.append(("Note", n))
    rows.append(("Made with", f"llm-forecast {summary.get('version', __version__)}"))
    return rows


def _price_rows(price: Dict) -> List[tuple]:
    d = price["data"]
    p, u, m = d["plan"], d["usage_m_tokens_per_unit_month"], d["margin_pct"]
    rows = [("Status", d["status"]), ("Headline", d["headline"]), ("Plan", p["type"]),
            ("Price per unit per month", f"${p['price_per_unit_month']:,.2f}"),
            ("Cost per million tokens", f"${p['cost_per_m_tokens']:,.4f}"),
            ("Paying units", f"{p['billed_units']:,.0f}"),
            ("Target margin", pct(p["target_margin"])),
            ("Usage per unit per month (M tokens)",
             f"light {u['light']:,.2f}, expected {u['expected']:,.2f}, heavy {u['heavy']:,.2f}"),
            ("Usage source", d.get("usage_source", "")),
            ("Margin", f"light {m['light']:.0f}%, expected {m['expected']:.0f}%, heavy {m['heavy']:.0f}%")]
    be = d.get("break_even_m_tokens_per_unit")
    if isinstance(be, (int, float)) and math.isfinite(be):
        rows.append(("Break-even usage (M tokens per unit)", f"{be:,.2f}"))
    for i, o in enumerate(d.get("options", []), 1):
        rows.append((f"Option {i}", o))
    return rows


# ----------------------------------------------------------------------------- Excel

def _need(module: str, extra: str):
    try:
        return __import__(module)
    except ImportError as e:
        raise ImportError(f"This export needs the optional package '{module}'. "
                          f"Install it with: pip install \"llm-forecast[{extra}]\"") from e


def _atomic(path: str):
    """A temporary name next to the target, so a failed export never leaves a broken file behind."""
    root, ext = os.path.splitext(path)
    return root + ".partial" + ext


def _discard(path: str) -> None:
    """Remove a temporary file. On Windows the file can still be held open for a moment after a
    failure, so release what Python still holds and try again; never hide the real error."""
    import gc
    for _ in range(3):
        if not os.path.exists(path):
            return
        try:
            os.remove(path)
            return
        except OSError:
            gc.collect()


def _write_atomic(path: str, write, unwrap_index_error: bool = False) -> None:
    """Write to a temporary file and move it into place. On any failure the temporary file is
    removed and the real error is raised. The error's stack is released first, because on Windows
    it still holds the half-written file open."""
    tmp = _atomic(path)
    err = None
    try:
        write(tmp)
    except BaseException as e:      # re-raised below, after the file handle is released
        err = e
        # openpyxl hides the real cause behind "At least one sheet must be visible"
        if unwrap_index_error and isinstance(e, IndexError) and e.__context__ is not None:
            err = e.__context__
    if err is None:
        os.replace(tmp, path)
        return
    err.__traceback__ = None
    if err.__context__ is not None:
        err.__context__.__traceback__ = None
    _discard(tmp)
    raise err


def to_excel(run: Dict, path: str, price: Optional[Dict] = None) -> str:
    _need("openpyxl", "excel")
    from openpyxl.styles import Alignment, Font
    _write_atomic(path, lambda tmp: _write_excel(run, tmp, price, Alignment, Font), unwrap_index_error=True)
    return path


def _write_excel(run, path, price, Alignment, Font):
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        pd.DataFrame(_summary_rows(run["summary"]), columns=["Item", "Value"]).to_excel(
            xl, sheet_name="Summary", index=False)
        for _fname, name, sheet in TABLES:
            if name in run["tables"]:
                run["tables"][name].to_excel(xl, sheet_name=sheet, index=False)
        if price:
            pd.DataFrame(_price_rows(price), columns=["Item", "Value"]).to_excel(
                xl, sheet_name="Price check", index=False)
        for ws in xl.book.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if c.data_type == "f":  # a model or account name that starts with = must stay text
                        c.data_type = "s"
            for cell in ws[1]:
                cell.font = Font(bold=True)
            ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max((len(str(c.value)) for c in col if c.value is not None), default=8)
                ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 10), 70)
            if ws.title in ("Summary", "Price check"):
                for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
                    for c in row:
                        c.alignment = Alignment(wrap_text=True, vertical="top")


# ----------------------------------------------------------------------------- HTML

_CSS = ("body{font-family:system-ui,-apple-system,Segoe UI,sans-serif;color:#13203A;max-width:960px;"
        "margin:2rem auto;padding:0 1rem;line-height:1.5}h1{font-size:1.5rem}h2{font-size:1.15rem;margin-top:2rem}"
        "table{border-collapse:collapse;width:100%;font-size:.85rem;margin:.5rem 0}"
        "th,td{border:1px solid #d8d5cc;padding:.3rem .5rem;text-align:left}th{background:#F6F4EE}"
        "img{max-width:100%;height:auto}.note{color:#4A5568;font-size:.8rem}")


def _img_tag(path: Optional[str], alt: str) -> str:
    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f'<img alt="{html.escape(alt)}" src="data:image/png;base64,{b64}">'


def _table_html(df: pd.DataFrame, limit: Optional[int] = None) -> str:
    d = df.head(limit) if limit else df
    return d.to_html(index=False, escape=True, na_rep="", border=0,
                     float_format=lambda x: f"{x:,.4g}" if abs(x) < 10 else f"{x:,.0f}")


def to_html(run: Dict, path: str, price: Optional[Dict] = None, label: str = "") -> str:
    title = "LLM token forecast" + (f": {label}" if label else "")
    parts = [f"<h1>{html.escape(title)}</h1>",
             "<table>" + "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(v))}</td></tr>"
                                 for k, v in _summary_rows(run["summary"])) + "</table>",
             _img_tag(run["images"].get("chart"), "Forecast chart")]
    sections = [("Models", "models", 15), ("Providers", "providers", None),
                ("Methods compared on your history", "comparison", None),
                ("Model stages", "stages", None), ("Account segments", "account_segments", 20)]
    for head, key, lim in sections:
        if key in run["tables"]:
            parts.append(f"<h2>{html.escape(head)}</h2>" + _table_html(run["tables"][key], lim))
    if price:
        parts.append("<h2>Price check</h2><table>" + "".join(
            f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(v))}</td></tr>" for k, v in _price_rows(price))
            + "</table>" + _img_tag(price["card"], "Price check card"))
    parts.append('<p class="note">Made with llm-forecast ' + html.escape(__version__) +
                 ". Method: Replacement and Expansion (Chopra). github.com/azc21086/llm-forecast</p>")
    doc = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width,initial-scale=1">'
           f"<title>{html.escape(title)}</title><style>{_CSS}</style></head><body>"
           + "\n".join(parts) + "</body></html>")
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return path


# ----------------------------------------------------------------------------- PDF

_PCT_COLS = {"error_per_model_wape": "Error per model", "error_per_provider_wape": "Error per provider",
             "error_on_total": "Error on total", "bias": "Bias", "share_of_volume_now": "Share of volume"}


def _fmt_cell(v, col: str = "") -> str:
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        if col in _PCT_COLS:
            return f"{v * 100:.1f}%"
        return f"{v:,.4g}" if abs(v) < 10 else f"{v:,.0f}"
    return str(v)


def _tx(s) -> str:
    """Matplotlib reads $...$ as math, so escape dollar signs in text."""
    s = str(s)
    s = s if len(s) <= 160 else s[:157] + "..."     # very long names break the text renderer
    return s.replace("$", r"\$")


def to_pdf(run: Dict, path: str, price: Optional[Dict] = None, label: str = "") -> str:
    import matplotlib.image as mpimg
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    def image_page(pdf, img_path):
        fig = Figure(figsize=(8.5, 11))
        ax = fig.add_axes([0.04, 0.04, 0.92, 0.92])
        ax.imshow(mpimg.imread(img_path))
        ax.axis("off")
        pdf.savefig(fig)

    def text_page(pdf, title, rows, tables):
        fig = Figure(figsize=(8.5, 11))
        fig.text(0.06, 0.95, title, fontsize=15, fontweight="bold", color="#13203A")
        y = 0.91
        for k, v in rows:
            line = f"{k}: {v}"
            for i in range(0, len(line), 95):
                fig.text(0.06, y, _tx(line[i:i + 95]), fontsize=8.5, color="#13203A")
                y -= 0.016
        for head, df, cols in tables:
            if df is None or not len(df):
                continue
            cols = [c for c in cols if c in df.columns]
            y -= 0.02
            fig.text(0.06, y, head, fontsize=10, fontweight="bold", color="#1F7A8C")
            h = min(0.022 * (len(df) + 1), max(y - 0.05, 0.1))
            ax = fig.add_axes([0.06, y - 0.01 - h, 0.88, h])
            ax.axis("off")
            tb = ax.table(cellText=[[_tx(_fmt_cell(v, c)) for v, c in zip(r, cols)]
                                    for r in df[cols].values.tolist()],
                          colLabels=[_PCT_COLS.get(c, c.replace("_", " ").capitalize()) for c in cols],
                          loc="upper center", cellLoc="left")
            tb.auto_set_font_size(False)
            tb.set_fontsize(7)
            tb.auto_set_column_width(list(range(len(cols))))
            y -= h + 0.04
        fig.text(0.06, 0.02, f"Made with llm-forecast {__version__}. github.com/azc21086/llm-forecast",
                 fontsize=7, color="#4A5568")
        pdf.savefig(fig)

    _write_atomic(path, lambda tmp: _write_pdf(run, tmp, price, label, image_page, text_page, PdfPages))
    return path


def _write_pdf(run, path, price, label, image_page, text_page, PdfPages):
    with PdfPages(path) as pdf:
        if run["images"].get("card"):
            image_page(pdf, run["images"]["card"])
        if run["images"].get("chart"):
            image_page(pdf, run["images"]["chart"])
        t = run["tables"]
        text_page(pdf, "LLM token forecast" + (f": {label}" if label else ""), _summary_rows(run["summary"]),
                  [("Top models", t.get("models", pd.DataFrame()).head(12),
                    ["provider", "model", "stage", "forecast", "low", "high"]),
                   ("Methods compared on your history", t.get("comparison"),
                    ["method", "error_per_model_wape", "error_per_provider_wape", "error_on_total", "bias", "rank"]),
                   ("Model stages", t.get("stages"), ["stage", "models_now", "share_of_volume_now"])])
        if price:
            if price["card"]:
                image_page(pdf, price["card"])
            text_page(pdf, "Price check", _price_rows(price), [])


# ----------------------------------------------------------------------------- Parquet

def to_parquet(run: Dict, out_dir: str) -> List[str]:
    _need("pyarrow", "parquet")
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for name, df in run["tables"].items():
        p = os.path.join(out_dir, f"{name}.parquet")
        df.to_parquet(p, index=False)
        paths.append(p)
    return paths


# ----------------------------------------------------------------------------- public

def export_results(folder: str, formats: Iterable[str] = ("excel", "pdf", "html"),
                   price_check: Optional[str] = None, out: Optional[str] = None,
                   label: str = "") -> Dict[str, str]:
    """Write results from a run folder as an Excel workbook, PDF, HTML page or Parquet files.

    folder       : the folder a run wrote (default results/llm_forecast)
    formats      : any of excel, pdf, html, parquet
    price_check  : optional folder of a price check to include (default none)
    out          : where to write (default: inside the run folder)
    """
    formats = [f.lower() for f in ([formats] if isinstance(formats, str) else formats)]
    bad = [f for f in formats if f not in FORMATS]
    if bad:
        raise ValueError(f"Unknown format {bad[0]!r}. Choose from: {', '.join(FORMATS)}.")
    if "excel" in formats:
        _need("openpyxl", "excel")  # check up front so nothing is half written
    if "parquet" in formats:
        _need("pyarrow", "parquet")
    run, price = _read_run(folder), _read_price(price_check)
    out = out or folder
    os.makedirs(out, exist_ok=True)
    paths: Dict[str, str] = {}
    if "excel" in formats:
        paths["excel"] = to_excel(run, os.path.join(out, "llm_forecast.xlsx"), price)
    if "pdf" in formats:
        paths["pdf"] = to_pdf(run, os.path.join(out, "llm_forecast_report.pdf"), price, label)
    if "html" in formats:
        paths["html"] = to_html(run, os.path.join(out, "llm_forecast_report.html"), price, label)
    if "parquet" in formats:
        paths["parquet"] = os.path.join(out, "parquet")
        to_parquet(run, paths["parquet"])
    return paths
