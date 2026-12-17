"""Ways to get data in and results out: table objects, exports, init, samples and messages.
None of these change a forecast number."""

import json
from importlib import resources
from pathlib import Path

import pandas as pd
import pytest

from llm_forecast import export_results, forecast_tokens, load_tokens
from llm_forecast.cli import main
from llm_forecast.readers import describe

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "samples"


@pytest.fixture(scope="module")
def raw():
    rows = []
    for d in pd.date_range("2026-01-01", periods=200):
        for i, m in enumerate(["gpt-a", "claude-b", "mini-c"]):
            for acct in ("x", "y"):
                rows.append({"date": d.date().isoformat(), "model": m,
                             "tokens": int(1e6 * (i + 1) * (1 + 0.01 * (d - pd.Timestamp("2026-01-01")).days)),
                             "account": acct})
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def run_dir(raw, tmp_path_factory):
    d = tmp_path_factory.mktemp("run")
    csv = d / "usage.csv"
    raw.to_csv(csv, index=False)
    prices = d / "prices.csv"
    prices.write_text("model,price_per_million\ngpt-a,3\nclaude-b,4\nmini-c,0.5\n")
    main(["run", str(csv), "--next", "4w", "--prices", str(prices), "--out", str(d / "fc")])
    main(["price-check", "--from", str(d / "fc"), "--plan", "credits", "--price", "60", "--included", "10",
          "--overage", "2.5", "--units", "50", "--target-margin", "0.3", "--yes", "--out", str(d / "pc")])
    return d


# ----------------------------------------------------------------------------- input

def test_dataframe_gives_the_same_table_as_the_file(raw, tmp_path):
    csv = tmp_path / "u.csv"
    raw.to_csv(csv, index=False)
    pd.testing.assert_frame_equal(load_tokens(raw), load_tokens(str(csv)))


def test_list_mixing_a_table_and_a_path(raw, tmp_path):
    csv = tmp_path / "u.csv"
    raw.to_csv(csv, index=False)
    both = load_tokens([raw, str(csv)])
    assert both["tokens"].sum() == pytest.approx(2 * load_tokens(raw)["tokens"].sum())


def test_input_frame_is_not_changed(raw):
    before = raw.copy()
    load_tokens(raw)
    pd.testing.assert_frame_equal(raw, before)


def test_polars_and_duckdb_tables(raw):
    expected = load_tokens(raw)
    pl = pytest.importorskip("polars")
    pd.testing.assert_frame_equal(load_tokens(pl.from_pandas(raw)), expected)
    duckdb = pytest.importorskip("duckdb")
    rel = duckdb.sql("select * from raw")
    pd.testing.assert_frame_equal(load_tokens(rel), expected)


def test_unknown_object_gives_a_clear_error():
    with pytest.raises((TypeError, FileNotFoundError, ValueError)):
        load_tokens(12345)


def test_column_hint_names_the_likely_column(raw):
    with pytest.raises(KeyError) as e:
        load_tokens(raw.rename(columns={"date": "booking_day"}))
    assert "--map date=booking_day" in str(e.value)
    with pytest.raises(KeyError) as e:
        load_tokens(raw.rename(columns={"tokens": "n_tok_count"}))
    assert "--map tokens=n_tok_count" in str(e.value)


# ----------------------------------------------------------------------------- output

def test_result_tables_are_dataframes(raw):
    res = forecast_tokens(load_tokens(raw), "4w", compare=False)
    tables = res.tables()
    assert {"models", "providers", "comparison", "stages"} <= set(tables)
    assert all(isinstance(t, pd.DataFrame) for t in tables.values())


def test_html_export_is_self_contained(run_dir):
    paths = export_results(str(run_dir / "fc"), ["html"], price_check=str(run_dir / "pc"))
    text = Path(paths["html"]).read_text(encoding="utf-8")
    assert "<script" not in text.lower()
    assert "http://" not in text and "https://" not in text.replace("github.com", "")
    assert "Price check" in text and "data:image/png;base64" in text


def test_html_escapes_the_label(run_dir):
    paths = export_results(str(run_dir / "fc"), ["html"], label="<b>x</b>", out=str(run_dir / "esc"))
    assert "<b>x</b>" not in Path(paths["html"]).read_text(encoding="utf-8")


def test_excel_export_sheets_match_the_csv_files(run_dir):
    openpyxl = pytest.importorskip("openpyxl")
    paths = export_results(str(run_dir / "fc"), ["excel"], price_check=str(run_dir / "pc"))
    wb = openpyxl.load_workbook(paths["excel"])
    assert {"Summary", "Models", "Methods", "Stages", "Price check"} <= set(wb.sheetnames)
    models = pd.read_csv(run_dir / "fc" / "forecast_models.csv")
    assert wb["Models"].max_row == len(models) + 1
    summary = json.loads((run_dir / "fc" / "summary.json").read_text())
    values = {r[0].value: r[1].value for r in wb["Summary"].iter_rows(min_row=2)}
    assert values["Forecast window"].startswith(f"{summary['total']['horizon_days']} days")


def test_pdf_export_has_pages_and_no_math_text_errors(run_dir):
    paths = export_results(str(run_dir / "fc"), ["pdf"], price_check=str(run_dir / "pc"))
    data = Path(paths["pdf"]).read_bytes()
    assert data.startswith(b"%PDF") and data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") >= 3


def test_parquet_export_round_trips(run_dir):
    pytest.importorskip("pyarrow")
    paths = export_results(str(run_dir / "fc"), ["parquet"])
    back = pd.read_parquet(Path(paths["parquet"]) / "models.parquet")
    pd.testing.assert_frame_equal(back, pd.read_csv(run_dir / "fc" / "forecast_models.csv"),
                                  check_dtype=False)


def test_unknown_export_format_is_rejected(run_dir):
    with pytest.raises(ValueError):
        export_results(str(run_dir / "fc"), ["docx"])


def test_export_needs_a_run(tmp_path):
    with pytest.raises(FileNotFoundError):
        export_results(str(tmp_path))


def test_run_export_option_writes_files(raw, tmp_path):
    csv = tmp_path / "u.csv"
    raw.to_csv(csv, index=False)
    main(["run", str(csv), "--next", "2w", "--out", str(tmp_path / "o"), "--export", "html"])
    assert (tmp_path / "o" / "llm_forecast_report.html").exists()


# ----------------------------------------------------------------------------- try-out helpers

def test_init_writes_templates_and_keeps_existing_files(tmp_path, capsys):
    main(["init", str(tmp_path)])
    csv = tmp_path / "my_usage_export.csv"
    assert csv.exists() and (tmp_path / "prices.csv").exists()
    assert {"date", "model", "tokens", "account"} <= set(pd.read_csv(csv).columns)
    csv.write_text("mine")
    main(["init", str(tmp_path)])
    assert csv.read_text() == "mine"
    main(["init", str(tmp_path), "--force"])
    assert csv.read_text() != "mine"


@pytest.mark.parametrize("name,source", [("openai", "openai"), ("anthropic", "anthropic"),
                                         ("openrouter", "openrouter"), ("focus", "focus"),
                                         ("litellm", "litellm"), ("langfuse", "langfuse"),
                                         ("bedrock", "bedrock")])
def test_each_sample_export_is_detected_and_forecasts(name, source):
    ext = "jsonl" if name == "bedrock" else "csv"
    df = load_tokens(str(SAMPLES / f"{name}_sample.{ext}"))
    assert source in df.attrs["sources"]
    assert "Total tokens" in describe(df)
    if name != "langfuse":  # the Langfuse sample is only two days long, for the check step
        res = forecast_tokens(df, "2w", compare=False)
        assert res.total["tokens_forecast"] > 0


def test_price_check_without_cost_explains_both_ways_to_give_it(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["price-check", "--from", str(tmp_path / "none"), "--plan", "seat", "--price", "30",
              "--units", "100", "--expected", "20", "--yes"])
    err = capsys.readouterr().err
    assert "--cost" in err and "--prices" in err


def test_missing_significance_is_explained_in_the_notes(raw):
    for cut in ("2026-02-20", "2026-04-10", "2026-07-01"):
        res = forecast_tokens(load_tokens(raw[raw["date"] < cut]), "4w")
        if not len(res.comparison):
            continue
        flagged = res.comparison["p_value_vs_recent_level"].isna().all()
        assert flagged == any("Significance tests" in n for n in res.notes)


def test_export_works_when_a_run_has_no_method_comparison(raw, tmp_path):
    csv = tmp_path / "u.csv"
    raw.to_csv(csv, index=False)
    main(["run", str(csv), "--next", "2w", "--no-compare", "--out", str(tmp_path / "o")])
    paths = export_results(str(tmp_path / "o"), ["html", "pdf"])
    assert Path(paths["html"]).exists() and Path(paths["pdf"]).exists()


def test_missing_optional_package_gives_a_short_message(run_dir, monkeypatch, capsys):
    import builtins
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "openpyxl":
            raise ImportError("No module named 'openpyxl'")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    with pytest.raises(SystemExit):
        main(["export", str(run_dir / "fc"), "--to", "excel"])
    err = capsys.readouterr().err
    assert "llm-forecast[excel]" in err and "Traceback" not in err


def test_init_template_is_long_enough_to_forecast(tmp_path):
    main(["init", str(tmp_path)])
    df = load_tokens(str(tmp_path / "my_usage_export.csv"))
    res = forecast_tokens(df, "8w")
    assert res.total["tokens_forecast"] > 0
    assert len(res.comparison) > 0


def _block_import(monkeypatch, blocked):
    import builtins
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == blocked:
            raise ImportError(f"No module named {blocked!r}")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)


def test_run_still_shows_the_forecast_when_an_export_package_is_missing(raw, tmp_path, monkeypatch, capsys):
    csv = tmp_path / "u.csv"
    raw.to_csv(csv, index=False)
    _block_import(monkeypatch, "openpyxl")
    main(["run", str(csv), "--next", "2w", "--out", str(tmp_path / "o"), "--export", "excel", "html"])
    cap = capsys.readouterr()
    assert "Next 14 days" in cap.out
    assert (tmp_path / "o" / "llm_forecast_report.html").exists()  # the export that needs no extra still runs
    assert "llm-forecast[excel]" in cap.err and "Traceback" not in cap.err
    assert (tmp_path / "o" / "summary.json").exists()


def test_export_checks_packages_before_writing_anything(run_dir, tmp_path, monkeypatch):
    _block_import(monkeypatch, "pyarrow")
    out = tmp_path / "half"
    with pytest.raises(ImportError):
        export_results(str(run_dir / "fc"), ["html", "pdf", "parquet"], out=str(out))
    assert not out.exists() or not any(out.iterdir())


def test_column_error_is_printed_without_extra_quotes(raw, tmp_path, capsys):
    csv = tmp_path / "bad.csv"
    raw.rename(columns={"date": "booking_day"}).to_csv(csv, index=False)
    with pytest.raises(SystemExit):
        main(["check", str(csv)])
    err = capsys.readouterr().err
    assert 'Could not run: Could not find a date column' in err
    assert "Closest match: 'booking_day'" in err and "Tip:" in err


def test_empty_comparison_is_explained(raw):
    res = forecast_tokens(load_tokens(raw[raw["date"] < "2026-02-10"]), "4w")
    if not len(res.comparison):
        assert any("not enough history for a backtest" in n for n in res.notes)


def test_vendor_samples_hold_only_that_vendors_models():
    openai = pd.read_csv(SAMPLES / "openai_sample.csv")
    anthropic = pd.read_csv(SAMPLES / "anthropic_sample.csv")
    assert all(m.startswith("gpt") for m in openai["model"].unique())
    assert all(m.startswith("claude") for m in anthropic["model"].unique())


def _flat_formula_csv(tmp_path):
    rows = []
    for d in pd.date_range("2026-01-01", periods=200):
        for m in ["gpt-a", '=HYPERLINK("http://example.com","x")']:
            for a in ("x", "y"):
                rows.append({"date": d.date().isoformat(), "model": m, "tokens": 1_000_000, "account": a})
    csv = tmp_path / "flat.csv"
    pd.DataFrame(rows).to_csv(csv, index=False)
    return csv


def test_excel_keeps_formula_looking_names_as_text(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    csv = _flat_formula_csv(tmp_path)
    main(["run", str(csv), "--next", "4w", "--out", str(tmp_path / "o"), "--export", "excel", "html", "pdf"])
    wb = openpyxl.load_workbook(tmp_path / "o" / "llm_forecast.xlsx")
    formulas = [c.coordinate for ws in wb for row in ws.iter_rows() for c in row if c.data_type == "f"]
    assert formulas == []
    assert (tmp_path / "o" / "llm_forecast_report.pdf").exists()


def test_a_failed_export_leaves_no_partial_file(run_dir, tmp_path, monkeypatch):
    pytest.importorskip("openpyxl")

    def boom(*a, **k):
        raise RuntimeError("disk full")

    monkeypatch.setattr(pd.DataFrame, "to_excel", boom)
    out = tmp_path / "x"
    with pytest.raises(RuntimeError):
        export_results(str(run_dir / "fc"), ["excel"], out=str(out))
    assert list(out.iterdir()) == []
