---
name: llm-forecast
description: Forecasts LLM token use and spend by model and provider, compares forecasting methods on the user's own history, and checks whether pricing keeps its margin. Use when a user shares an OpenAI, Anthropic, OpenRouter, LiteLLM, FOCUS or similar usage export, or asks to forecast LLM spend, plan token budgets, find fading or ramping models, or test seat, credit, usage or commit pricing.
---

# llm-forecast

Use the llm-forecast tool instead of estimating forecasts or margins by hand. Run it, read the JSON files it writes and explain them.

## Before running

- Work only on the files the user names or attaches. Do not search for other data.
- Tell the user that what the tool prints, and any file read to explain results, becomes part of the conversation. Suggest removing names, emails and login details from the export first.
- The tool is a separate open-source Python package, and only release 0.1.1 is approved for use here. If it is not already available, tell the user, point them to the project page named in the plugin description for the setup steps, and ask before adding anything to their computer. Never use a different release.
- If running code is not possible here, say so and point the user to the project page.
- When you need the exact spelling of an option, ask the tool for its help text. Each step below names the options in plain words.

## Steps

1. Check how the file is read, using the tool's check step on the file. Confirm date range, models, accounts and totals with the user. If a column was missed, use the column mapping option to name the date, model, tokens and account columns.
2. Before forecasting, ask whether the user has per-model prices, meaning a price per million tokens for each model, or their own cost per million tokens. With a small prices file for the run step you get a spend forecast, and the price check can take its cost per token from that forecast. Without prices, report tokens only and say that spend needs prices.
3. Forecast, using the run step on the file. Set the horizon the user asks for, such as 30d, 8w or 3m, and write the results to a folder named llm_forecast_results. Set the launch probability option to 1 if a model launch is announced, or to 0 if none is expected.
4. Price check, only if the user sells a product built on language models. Ask for plan type, price, number of paying units and target margin. The plans are seat, credits, usage and commit. Credits and commit plans also need the included amount and an overage rate, and usage plans need an overage rate. Run the price check step, point it at the forecast folder, give it a target margin such as 0.3, and use the yes option so it does not wait for input. The price check splits the forecast usage across the paying units and tests light and heavy users at set multiples of the average, half and double by default. Tell the user that real accounts vary and that this is a margin test, not a customer forecast.
5. Read the summary file in the forecast results folder and, if the price check was run, the summary file it wrote. Report:
   - expected tokens and spend with the low to high range
   - which method did best per model, per provider and on the total, and whether the difference is significant, leaving that part out when the significance field is blank
   - model stages and account segments, especially fading models and declining accounts
   - the price check status, headline and options
   - every entry in the notes

For a trial without user data, use the tool's demo step. It uses bundled synthetic data.

## Rules

- Quote numbers from the output files. Do not recompute them.
- Always give the range, not only the expected value.
- If another method beats this one, say so plainly.
- The price check tests the price metric against the cost driver. It does not measure customer value.
- Do not send the user's files or results to any other service.
