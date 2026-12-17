# Changelog

## 0.1.1

No change to the forecasting method or its numbers. This release adds ways to get data in and
results out, and makes a first try easier.

Data in
- Pass a pandas DataFrame, or any table with `to_pandas()` (tested with pandas, Polars and DuckDB), straight to `load_tokens`.
- Langfuse observation exports are read (generation and embedding rows).
- New README banner that shows the problem, the supported formats, why the method, and the price step.
- AWS Bedrock model invocation logs are read (contributed by MohamedO6): inference profile and ARN forms of a model id group with the plain id, cache reads and writes are added to input, and records without token counts are skipped. Prompt and response text is dropped while reading, and the caller shows as the role or user name only.
- LiteLLM: blank `model` falls back to `model_group` row by row; an empty or constant account column is skipped for the next one; zero-token spend rows are kept out of the token series and reported by `check`; cache columns on LiteLLM daily tables are counted only where they are not already in the prompt count.
- When a date or token column is not recognised, the error now names the most likely column and the exact option to use.

Results out
- New `llm-forecast export` command and `--export` option on `run`: Excel workbook, PDF, a single HTML page and Parquet files, built from the files a run wrote.
- `result.tables()` returns every result table as a pandas DataFrame.

Easier first try
- New `llm-forecast init` command writes a template usage file (200 days, two models, two teams) and price file, long enough to forecast and compare methods straight away.
- Sample exports for each supported vendor in `examples/samples/`.
- A static page in `space/` that runs the tool in the browser, for a Hugging Face Space.
- README: Python and warehouse quickstarts, no-install commands, and optional extras (`excel`, `parquet`, `ml`, `all`).

Clearer messages
- The price check now says plainly that it needs a cost per million tokens, and the two ways to give it.
- When significance tests cannot be run, or the history is too short for a backtest, the notes say so.
- If an optional package is missing for an export, the forecast is still printed and saved, and the message names the extra to install. Exports check their packages before writing anything.
- Excel exports keep names that start with `=` as plain text instead of live formulas, and a failed export leaves no broken file behind.
- Error messages no longer show stray quotes, and the column tip appears only for column errors.

Safer with odd or broken input (found by a hostile-input test run)
- Dates that cannot be real usage (a blank read as year 1, or year 9999, or anything outside 2000 to 2100) are refused with a plain message instead of building a huge daily grid that never finishes. Rows whose dates cannot be read are now reported with a count instead of dropped quietly.
- A model column with more than 5,000 different values (usually request ids) is refused with advice on `--map model=`.
- Token counts that are text such as `inf`, or too large to be real, no longer produce a zero forecast; a file with no positive token counts gets a clear message.
- Negative or infinite prices, and a prices file without `model` and `price_per_million`, are refused. A price of zero is allowed.
- Very long model names no longer crash the chart or PDF; names are shortened in drawings only, never in the tables.
- Model and provider names are escaped in `report.md`, so a pipe, line break or tag in a name cannot break a table or inject markup.
- CSV outputs put a quote in front of text that starts with `=`, `+`, `-` or `@`, so a spreadsheet cannot read a name as a formula. Numbers are untouched, and the Excel export shows names as written.
- A failed export cleans up its partial file on Windows too, and shows the real error. Tests now run on Windows and macOS as well as Linux.
- Deeply nested JSON and out-of-memory conditions stop with a plain message instead of a traceback.

## 0.1.0

First release.
