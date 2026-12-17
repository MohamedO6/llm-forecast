"""Odd, broken and hostile input: every case must either run or stop with a plain message,
never hang, crash with a traceback, or write misleading numbers."""

import json

import numpy as np
import pandas as pd
import pytest

from llm_forecast import forecast_tokens, load_tokens
from llm_forecast.cli import main


def table(models=("gpt-a", "claude-b"), days=120, tokens=lambda i: 1e6 * (1 + 0.01 * i), dates=None):
    rows = []
    for i, d in enumerate(pd.date_range("2026-01-01", periods=days)):
        for m in models:
            rows.append({"date": dates(d) if dates else d.date().isoformat(), "model": m, "tokens": tokens(i)})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- dates

@pytest.mark.parametrize("placeholder", ["0001-01-01", "9999-12-31"])
def test_placeholder_dates_are_refused_quickly(placeholder):
    df = table(dates=lambda d: placeholder if d.day == 1 else d.date().isoformat())
    # Pandas 3 reads these dates, so the span check refuses them. Pandas 2 cannot read them, so the
    # rows are skipped, and the loader must say so instead of dropping them quietly.
    import warnings
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            out = load_tokens(df)
        except ValueError as e:
            assert "2000 to 2100" in str(e) or "over 20 years" in str(e)
            return
    assert any("could not be read" in str(w.message) for w in caught)
    assert out["date"].min() >= pd.Timestamp("2026-01-01")


def test_api_path_also_refuses_a_huge_date_span():
    df = load_tokens(table())
    df.loc[0, "date"] = pd.Timestamp("1900-01-01")
    with pytest.raises(ValueError, match="2000 to 2100|over 20 years"):
        forecast_tokens(df)


def test_unreadable_dates_give_a_plain_message():
    with pytest.raises(ValueError, match="No usable rows"):
        load_tokens(table(dates=lambda d: "garbage"))


# ----------------------------------------------------------------------------- tokens

@pytest.mark.parametrize("value", [0, -5e6])
def test_no_positive_tokens_gives_a_plain_message(value):
    with pytest.raises(ValueError, match="none had a token count above zero"):
        load_tokens(table(tokens=lambda i: value))


def test_text_inf_counts_as_missing_not_as_usage():
    df = table()
    df["tokens"] = df["tokens"].astype(str)
    df.loc[::7, "tokens"] = "inf"
    out = load_tokens(df)
    assert np.isfinite(out["tokens"]).all()


def test_absurd_token_counts_are_refused():
    with pytest.raises(ValueError, match="too large"):
        load_tokens(table(tokens=lambda i: 1e308))


def test_header_only_file(tmp_path):
    f = tmp_path / "h.csv"
    f.write_text("date,model,tokens\n")
    with pytest.raises(ValueError, match="No usable rows"):
        load_tokens(str(f))


def test_nan_gaps_do_not_break_the_forecast():
    out = forecast_tokens(load_tokens(table(tokens=lambda i: float("nan") if i % 3 == 0 else 1e6)), horizon="28d")
    assert np.isfinite(out.total["tokens_forecast"])


# ----------------------------------------------------------------------------- models and names

def test_a_column_of_unique_ids_is_not_treated_as_models():
    n = 6000
    df = pd.DataFrame({"date": ["2026-01-01"] * n, "model": [f"req-{i}" for i in range(n)], "tokens": 10})
    with pytest.raises(ValueError, match="request ids"):
        load_tokens(df)


def test_very_long_and_odd_names_still_export(tmp_path):
    names = ("m" * 20000, "$bad", "<script>alert(1)</script>", "x|y", "line\nbreak", "`tick`")
    csv = tmp_path / "u.csv"
    table(models=names).to_csv(csv, index=False)
    out = tmp_path / "o"
    main(["run", str(csv), "--next", "4w", "--out", str(out), "--export", "html", "pdf"])
    html = (out / "llm_forecast_report.html").read_text()
    assert "<script" not in html.lower()
    assert (out / "llm_forecast_report.pdf").stat().st_size > 1000
    md = (out / "report.md").read_text()
    assert "<script>" not in md
    for line in md.splitlines():          # a name with a pipe or line break must not split a table row
        if line.startswith("| ") and "break" in line:
            assert line.count("|") == line.count("\\|") + 8


# ----------------------------------------------------------------------------- prices

def test_negative_price_is_refused():
    out = load_tokens(table())
    with pytest.raises(ValueError, match="negative"):
        forecast_tokens(out, prices=pd.DataFrame({"model": ["gpt-a"], "price_per_million": [-5.0]}))


def test_infinite_price_is_refused():
    out = load_tokens(table())
    with pytest.raises(ValueError, match="not a real number|negative"):
        forecast_tokens(out, prices=pd.DataFrame({"model": ["gpt-a"], "price_per_million": [float("inf")]}))


def test_prices_without_the_right_columns(tmp_path):
    out = load_tokens(table())
    with pytest.raises(ValueError, match="price_per_million"):
        forecast_tokens(out, prices=pd.DataFrame({"model": ["gpt-a"], "cost": [1.0]}))


def test_zero_price_is_allowed():
    out = forecast_tokens(load_tokens(table()), prices=pd.DataFrame({"model": ["gpt-a"], "price_per_million": [0.0]}))
    assert out.models["price_per_million"].notna().any()


# ----------------------------------------------------------------------------- files

def test_deeply_nested_json_gives_a_plain_message(tmp_path):
    f = tmp_path / "d.json"
    f.write_text("[" * 20000 + "]" * 20000)
    with pytest.raises(ValueError, match="nested too deeply"):
        load_tokens(str(f))


@pytest.mark.parametrize("name,body", [("a.json", "{not json"), ("b.xlsx", "not a zip"), ("c.parquet", "no"),
                                       ("e.csv", "")])
def test_broken_files_stop_cleanly_from_the_command_line(tmp_path, capsys, name, body):
    f = tmp_path / name
    f.write_text(body)
    with pytest.raises(SystemExit) as e:
        main(["run", str(f), "--out", str(tmp_path / "o")])
    assert e.value.code == 2
    assert "Could not run" in capsys.readouterr().err


def test_binary_garbage_stops_cleanly(tmp_path, capsys):
    f = tmp_path / "g.csv"
    f.write_bytes(bytes(range(256)) * 400)
    with pytest.raises(SystemExit):
        main(["run", str(f), "--out", str(tmp_path / "o")])
    assert "Could not run" in capsys.readouterr().err


def test_utf8_bom_json_is_read(tmp_path):
    f = tmp_path / "bom.json"
    rows = table().to_dict("records")
    f.write_text(json.dumps(rows), encoding="utf-8-sig")
    assert len(load_tokens(str(f))) > 0


# ----------------------------------------------------------------------------- spreadsheet formulas in CSV

def test_csv_outputs_do_not_hold_formula_looking_names(tmp_path):
    import csv
    names = ('=HYPERLINK("http://x","y")', "+cmd", "@SUM(1)", "-2+3", "gpt-a")
    src = tmp_path / "u.csv"
    table(models=names).to_csv(src, index=False)
    out = tmp_path / "o"
    main(["run", str(src), "--next", "4w", "--out", str(out)])
    for f in ("forecast_models.csv", "forecast_providers.csv", "model_stages.csv", "method_comparison.csv"):
        for row in csv.DictReader(open(out / f)):
            for v in row.values():
                try:
                    float(v)
                except ValueError:
                    assert not v.startswith(("=", "+", "@", "-")), (f, v)
    assert any(r["model"] == "gpt-a" for r in csv.DictReader(open(out / "forecast_models.csv")))


def test_numbers_and_normal_names_are_untouched_in_csv(tmp_path):
    from llm_forecast.report import csv_safe, csv_unsafe
    df = pd.DataFrame({"model": ["gpt-4o", "-5", "=x"], "n": [-1.0, 2.0, 3.0]})
    safe = csv_safe(df)
    assert list(safe["model"]) == ["gpt-4o", "-5", "'=x"]
    assert list(safe["n"]) == [-1.0, 2.0, 3.0]
    assert list(csv_unsafe(safe)["model"]) == ["gpt-4o", "-5", "=x"]


def test_excel_export_shows_the_original_name_not_the_prefix(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from llm_forecast import export_results
    src = tmp_path / "u.csv"
    table(models=("=cmd", "gpt-a")).to_csv(src, index=False)
    out = tmp_path / "o"
    main(["run", str(src), "--next", "4w", "--out", str(out)])
    paths = export_results(str(out), formats=("excel",))
    wb = openpyxl.load_workbook(paths["excel"])
    values = [c.value for row in wb["Models"].iter_rows() for c in row]
    assert "=cmd" in values and "'=cmd" not in values
    assert all(c.data_type != "f" for row in wb["Models"].iter_rows() for c in row)


# ----------------------------------------------------------------------------- AWS Bedrock logs

def _bedrock_rows(n=40, arn="arn:aws:sts::123456789012:assumed-role/team-a/alice@example.com", body=True):
    rows = []
    for i in range(n):
        rec = {"schemaType": "ModelInvocationLog", "schemaVersion": "1.0",
               "timestamp": f"2026-06-{1 + i % 28:02d}T08:00:00Z", "accountId": "123456789012",
               "identity": {"arn": arn}, "modelId": "us.anthropic.claude-3-haiku-20240307-v1:0",
               "input": {"inputTokenCount": 100}, "output": {"outputTokenCount": 20}}
        if body:
            rec["input"]["inputBodyJson"] = {"messages": [{"content": "SECRET PROMPT TEXT"}]}
            rec["output"]["outputBodyJson"] = {"content": "SECRET ANSWER TEXT"}
        rows.append(rec)
    return rows


def test_bedrock_account_hides_account_number_and_session_name(tmp_path):
    f = tmp_path / "log.jsonl"
    rows = _bedrock_rows() + _bedrock_rows(arn="arn:aws:sts::123456789012:assumed-role/team-b/bob@example.com")
    f.write_text("\n".join(json.dumps(r) for r in rows))
    out = load_tokens(str(f))
    assert set(out["account"].dropna()) == {"team-a", "team-b"}
    text = out.to_csv()
    assert "123456789012" not in text and "alice@example.com" not in text


def test_bedrock_arn_forms():
    from llm_forecast.readers import _bedrock_account
    assert _bedrock_account("arn:aws:sts::123456789012:assumed-role/team-a/s1") == "team-a"
    assert _bedrock_account("arn:aws:iam::123456789012:user/alice") == "alice"
    assert _bedrock_account("arn:aws:iam::123456789012:role/path/to/etl") == "etl"
    assert _bedrock_account("plain-name") == "plain-name"
    assert _bedrock_account("arn:aws:iam::123456789012:root") == "root"


def test_bedrock_prompt_text_is_never_kept_in_the_table(tmp_path):
    from llm_forecast.readers import read_any
    f = tmp_path / "log.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in _bedrock_rows()))
    raw = read_any(str(f))
    assert "SECRET" not in raw.to_csv()
    assert not any("body" in c.lower() for c in raw.columns)
    g = tmp_path / "log.json"
    g.write_text(json.dumps(_bedrock_rows()))
    assert "SECRET" not in read_any(str(g)).to_csv()


def test_bedrock_runs_end_to_end(tmp_path):
    rows = _bedrock_rows(120)
    for i, r in enumerate(rows):
        r["timestamp"] = f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}T08:00:00Z"
    f = tmp_path / "log.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows))
    out = tmp_path / "o"
    main(["run", str(f), "--next", "2w", "--out", str(out)])
    assert (out / "forecast_models.csv").exists()
    assert "SECRET" not in (out / "report.md").read_text()


def test_bedrock_unreadable_dates_are_reported(tmp_path):
    import warnings
    rows = _bedrock_rows(60)
    for r in rows[:10]:
        r["timestamp"] = "not a date"
    f = tmp_path / "log.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        load_tokens(str(f))
    assert any("could not be read" in str(w.message) for w in caught)


def test_bedrock_odd_records_never_crash(tmp_path):
    import warnings
    rows = _bedrock_rows(80, body=False)
    odd = [{"modelId": None}, {"modelId": 5}, {"modelId": {"a": 1}}, {"modelId": "."}, {"identity": "x"},
           {"identity": None}, {"identity": {"arn": ["a"]}}, {"input": "oops"}, {"output": 5},
           {"timestamp": None}, {"timestamp": 1e18}, {"timestamp": 1767225600}]
    for i, change in enumerate(odd):
        rows[i].update(change)
    f = tmp_path / "odd.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = load_tokens(str(f))
    assert len(out) > 0
    assert (out["provider"].astype(str).str.len() > 0).all()


def test_mixed_numeric_timestamps_give_a_count_not_a_cryptic_error(tmp_path):
    import warnings
    f = tmp_path / "t.csv"
    df = table()
    df["date"] = [1767225600 + 86400 * (i // 2) for i in range(len(df))]
    df.loc[0, "date"] = 10**18
    df.to_csv(f, index=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        load_tokens(str(f))
    assert any("could not be read" in str(w.message) for w in caught)


def test_a_lone_placeholder_date_is_refused_not_charted(tmp_path):
    import warnings
    df = table(dates=lambda d: "0001-01-01")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pytest.raises(ValueError, match="outside the years 2000 to 2100|No usable rows"):
            load_tokens(df)
