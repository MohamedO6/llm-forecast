# llm-forecast

**Forecast your LLM tokens and spend for the weeks ahead, even as models keep changing. See how the forecast compares with standard methods on your own history, which models and teams are rising or fading, and whether your pricing still makes money at that usage.**

[![PyPI version](https://img.shields.io/pypi/v/llm-forecast)](https://pypi.org/project/llm-forecast/)
[![Total downloads](https://static.pepy.tech/badge/llm-forecast)](https://pepy.tech/project/llm-forecast)
[![Monthly downloads](https://img.shields.io/pypi/dm/llm-forecast)](https://pypistats.org/packages/llm-forecast)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24765489.svg)](https://doi.org/10.5281/zenodo.24765489)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/azc21086/llm-forecast/blob/main/notebooks/quickstart.ipynb)
[![Open in Kaggle](https://kaggle.com/static/images/open-in-kaggle.svg)](https://www.kaggle.com/code/ankitchopra86/forecast-llm-tokens)
[![Try it on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Try%20it%20in%20your%20browser-Hugging%20Face-yellow)](https://huggingface.co/spaces/Azc21086/llm-forecast)

![llm-forecast: forecast LLM tokens and spend, read your usage exports, track models that fade and ramp, then test your pricing](https://raw.githubusercontent.com/azc21086/llm-forecast/main/docs/banner.png)

## Try it in 30 seconds

```bash
pip install llm-forecast
llm-forecast demo
```

The demo runs on a bundled synthetic usage log (no real company data) and writes reports, tables, a chart and shareable cards to `results/`.

Other ways to try it, with nothing to set up first:

- **No install:** `uvx llm-forecast demo` (with [uv](https://docs.astral.sh/uv/)) or `pipx run llm-forecast demo`.
- **In a browser:** the Colab and Kaggle buttons above, or the [Hugging Face Space](https://huggingface.co/spaces/Azc21086/llm-forecast), which runs entirely in your browser tab (its source is in `space/`).
- **With your own file, from a template:** `llm-forecast init` writes a small usage file and a price file to start from.
- **With a sample export from your vendor:** download one from the [`examples/samples`](https://github.com/azc21086/llm-forecast/tree/main/examples/samples) folder (OpenAI, Anthropic, OpenRouter, LiteLLM, Langfuse and FOCUS).

## Commands

| Command | What it does |
|---|---|
| `llm-forecast demo` | See everything work on sample data |
| `llm-forecast init` | Write a small template usage file and price file to start from |
| `llm-forecast check my_usage.csv` | Show how your file was read: format, dates, models, accounts, totals |
| `llm-forecast run my_usage.csv --next 8w` | Forecast tokens and spend, compare methods, show model stages and account segments |
| `llm-forecast price-check` | Test whether your pricing keeps its margin at the usage you are forecasting |
| `llm-forecast export` | Save a run as an Excel workbook, PDF, HTML page or Parquet files |
| `llm-forecast cite` | Print the citation (plain text and BibTeX) |

`--next` takes any horizon: `30d`, `8w`, `3m`.

## Your data, as you already have it

The format is detected automatically:

| Where your data comes from | What to export |
|---|---|
| OpenAI | Usage API response (JSON) or a CSV of it |
| Anthropic | Usage report from the Admin API (JSON) or a CSV of it |
| OpenRouter | Activity export (CSV) or the activity API |
| LiteLLM | Spend logs (CSV or JSON) |
| Langfuse | Observations table export (CSV or JSON), using generation and embedding rows |
| AWS Bedrock | Model invocation logs (JSON lines from S3 or CloudWatch Logs). Prompt and response text in the log is dropped as the file is read. The caller is shown as the role or user name, without the account number or session name. Cache reads and writes are added to the input count, which matches how Anthropic reports them; AWS does not state this explicitly, so compare a month against your bill. |
| AWS, Azure, Google Cloud and other FOCUS billing exports | The FOCUS cost and usage file; token rows are picked out automatically |
| Anything else | Any CSV, Excel, Parquet or JSON file with a date, a model and a token count |

If a column is not recognised, name it in one line:

```bash
llm-forecast run usage.csv --map date=usage_day,model=engine,tokens=units,account=team
```

To get a dollar forecast, add a small file of prices (`model,price_per_million`) with `--prices prices.csv`. The price check then takes your cost per token from the forecast.

Request-level logs are rolled up to days, input and output tokens are added, and several files or a whole folder can be read at once. If your data has a team, project, workspace, API key or user column, account segments are added automatically.

## Use it from Python

```python
from llm_forecast import load_tokens, forecast_tokens

usage = load_tokens("my_usage.csv")     # a file, a folder, or a table (see below)
result = forecast_tokens(usage, "8w")
result.total                            # expected tokens with low to high range (spend too, when costs or prices are known)
result.tables()                         # models, providers, comparison, stages as pandas DataFrames
```

`load_tokens` accepts a pandas DataFrame directly, and anything that can hand over a pandas DataFrame: Polars, PyArrow, Spark, Dask and DuckDB results. Lazy tables are pulled into memory when passed in, so group them to one row per day, model and account first. That keeps even very large usage tables small:

```python
import duckdb
from llm_forecast import load_tokens, forecast_tokens

# Replace llm_calls and the column names with your own table.
daily = duckdb.sql("""
    select date_trunc('day', created_at) as date, model, team as account, sum(total_tokens) as tokens
    from llm_calls group by all""")
result = forecast_tokens(load_tokens(daily), "8w")
```

Any SQL result works the same way, with the query run by your own connection, so llm-forecast never asks for or stores a login. Tested with pandas, Polars and DuckDB. Other table libraries that offer `to_pandas()` or `toPandas()` (VerticaPy's `vDataFrame`, for one) should work the same way but are untested here.

## Share the results

```bash
llm-forecast run my_usage.csv --next 8w --export excel pdf html
llm-forecast export --price-check results/price_check --to excel pdf html   # add parquet if you installed that extra
```

| Format | What you get | Needs |
|---|---|---|
| Excel | One workbook: summary, models, providers, methods, stages, segments and the price check, one tab each | `pip install "llm-forecast[excel]"` |
| PDF | Result card, chart, tables and the price check | nothing extra |
| HTML | One self-contained page with the chart and tables, nothing loaded from the web | nothing extra |
| Parquet | The result tables as Parquet files | `pip install "llm-forecast[parquet]"` |

`pip install "llm-forecast[all]"` adds all the optional parts. From Python: `from llm_forecast import export_results`. Exports are built from the files a run wrote, so the numbers match the run exactly. A tab or file is left out when there is nothing to put in it, for example the Methods tab when the history is too short for a backtest. If an optional package is missing, the forecast is still saved and the message says which extra to install.

## What `run` shows you

**1. The forecast.** Expected tokens (and spend, when costs or prices are known) with a low to high range, by model and provider, split into recent level, replacement and expansion.

**2. How it compares with other methods, on your own history.** Every method forecasts from past dates using only the data available then, and is scored against what actually happened:

| Method | Error per model | Error per provider | Error on total | MASE | Bias | p-value vs recent level |
|---|---|---|---|---|---|---|
| Replacement and Expansion (this tool) | | | | | | |
| Recent level (last full week) | | | | | | |
| 28-day average | | | | | | |
| Holt-Winters with weekly seasonality | | | | | | |
| Linear trend | | | | | | |
| Gradient boosting (`--with-ml`, needs scikit-learn) | | | | | | |

Error is WAPE (absolute error divided by actual volume). MASE compares against repeating the previous window. The p-value is a Diebold-Mariano test with the small-sample correction, as in the paper. The table ranks honestly: if another method wins on your data, it says so. On the bundled sample, Holt-Winters is best per model and this method is best per provider and on the total.

**3. Model lifecycle stages** (paper, Table 4): new, young, ramping, fading, sibling launched and mature, with what actually happened next to models in each stage on your history.

**4. Account segments** (paper, Table 3): steady heavy, steady mid-size, intermittent, declining and ramping, built from 28-day scale, activity, volatility, trend and peak-day share. The paper fitted clusters on these features; this tool uses fixed rules with the same five labels so results are stable on any data. It also tests the paper's finding that switching declining accounts to the recent level cuts their error.

## Price check

```bash
llm-forecast price-check
```

![Price check card](https://raw.githubusercontent.com/azc21086/llm-forecast/main/docs/card_price_check.png)

It asks a few questions (how you charge, price, allowance, overage, seats, target margin), takes usage from the forecast, and runs the alignment test. Your cost per million tokens is taken from the forecast when you ran it with `--prices`; otherwise enter it, or pass `--cost 1.5` (for example) when scripting.

- **Level test:** at expected usage, does price cover cost?
- **Metric test:** as usage rises to heavy, does revenue grow at least as fast as cost? If not, the price metric is not aligned with the cost driver, and margin leaks as customers use more.

The result is a decision, not just numbers: **ALIGNED**, **WATCH**, **AT RISK**, **LEAK** or **UNDERPRICED**. Options are worked out for your plan: bound the gap with an allowance and overage, redesign the metric, reprice, or hold and recheck when metered usage arrives. Everything can also be passed as options for scripts, e.g. `--plan seat --price 30 --units 20000 --target-margin 0.3 --yes`.

The test checks the price metric against the cost driver. It does not set value-based prices or measure customer value.

## How the forecast works

LLM demand behaves like a product market with short generations: new models arrive every few weeks, take volume from their siblings and add demand of their own. The forecast is built in layers:

1. **Recent level.** The last full week, scaled to the horizon.
2. **Provider level.** The median of three simple rules on weekly totals.
3. **Replacement.** Lifecycle stage multipliers learned from your history and rescaled inside each provider, so volume a fading model loses passes to its siblings.
4. **Expansion.** Growth factor g times 1 + ρ(u − 1), where u is the net lift from a launch and ρ is the chance of one in the window. All three are estimated from your history when it is long enough; set them yourself with `--growth`, `--launch-lift` and `--launch-prob` (for example `--launch-prob 1` when a release is announced).

Every learned quantity uses only forecast windows that had already closed. Under 14 days the recent level is used alone. The paper evaluated 7 to 56 days. Longer horizons run the same way, and the comparison table shows how each method does on your history at that horizon.

## Outputs

| File | Contents |
|---|---|
| `forecast_models.csv`, `forecast_providers.csv` | Expected, low and high tokens (and spend) by model and provider, with the recent level, replacement and expansion parts |
| `method_comparison.csv` | Error measures for every method |
| `model_stages.csv`, `account_segments.csv`, `accounts_now.csv` | Stage and segment tables, and each account's current segment |
| `report.md`, `chart.png`, `card.png` | A readable report, a chart and a shareable card |
| `llm_forecast.xlsx`, `llm_forecast_report.pdf`, `llm_forecast_report.html`, `parquet/` | Optional exports, written by `--export` or `llm-forecast export` |
| `summary.json`, `price_check.json` | Everything above in a fixed, machine-readable form for agents and scripts |

## Use with AI agents

`summary.json` gives agents auditable numbers to explain rather than numbers to compute. `skills/llm-forecast/SKILL.md` is a ready-made Agent Skill, and `llms.txt` summarises the project for coding assistants.

## Limits

- This is a simplified open version of the method. The paper's full evaluation is in its companion code (below).
- Gains over the recent level are modest and depend on how fast models turn over in your data. On stable usage, simpler methods can do as well; the comparison table will show it.
- Input guards: dates must fall between 2000 and 2100 and span under 20 years, a file may hold up to 5,000 different models, and prices must be zero or more. Anything outside that stops with a message that says what to fix.
- The price check assumes usage per billed unit is spread around the expected level by the light and heavy multiples you choose (defaults 0.5x and 2x).

## Cite

Please cite the method if you use this tool. Run `llm-forecast cite` for ready-to-paste text and BibTeX, or see `CITATION.cff`:

- Chopra, A. (2026). *Replacement and Expansion: Forecasting LLM Token Demand Under Rapid Model Turnover.* IEEE Access (under review). Companion code: [10.5281/zenodo.24575344](https://doi.org/10.5281/zenodo.24575344).
- Chopra, A. (2026). *llm-forecast* (version 0.1.1) [Software]. Zenodo. [10.5281/zenodo.24765489](https://doi.org/10.5281/zenodo.24765489)
- Chopra, A. (2026, February 17). *Financial Planning for Agentic AI Systems: Managing Volatility in the Age of Autonomy.* California Management Review Insights.

## Privacy

The tool runs entirely on your machine. It sends nothing anywhere: no usage data, no telemetry, no run counts.

## Contributing

Readers for more export formats are the most useful contribution: see the issues labelled `adapter wanted` and [CONTRIBUTING.md](CONTRIBUTING.md). Results on public data are welcome too, including results where this method does not win.

## License

MIT. Copyright (c) 2026 Ankit Chopra.
