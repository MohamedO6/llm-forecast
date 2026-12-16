# Changelog

## 0.1.1

No change to the forecasting method or its numbers. This release adds ways to get data in and
results out, and makes a first try easier.

Data in
- Pass a pandas DataFrame, or any table with `to_pandas()` (tested with pandas, Polars and DuckDB), straight to `load_tokens`.
- Langfuse observation exports are read (generation and embedding rows).
- LiteLLM: blank `model` falls back to `model_group` row by row; an empty or constant account column is skipped for the next one; zero-token spend rows are kept out of the token series and reported by `check`; cache columns on LiteLLM daily tables are counted only where they are not already in the prompt count.
- When a date or token column is not recognised, the error now names the most likely column and the exact option to use.

Results out
- New `llm-forecast export` command and `--export` option on `run`: Excel workbook, PDF, a single HTML page and Parquet files, built from the files a run wrote.
- `result.tables()` returns every result table as a pandas DataFrame.

Easier first try
- New `llm-forecast init` command writes a template usage file and price file.
- Sample exports for each supported vendor in `examples/samples/`.
- A static page in `space/` that runs the tool in the browser, for a Hugging Face Space.
- README: Python and warehouse quickstarts, no-install commands, and optional extras (`excel`, `parquet`, `ml`, `all`).

Clearer messages
- The price check now says plainly that it needs a cost per million tokens, and the two ways to give it.
- When significance tests cannot be run because the backtest is short, the notes say so.

## 0.1.0

First release.
