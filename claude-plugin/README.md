# llm-forecast plugin

This plugin lets Claude use llm-forecast, an open-source Python tool by Ankit Chopra, on a usage export you provide. It forecasts token use and spend with low and high ranges, compares the result with standard methods on your own history, shows which models are fading or ramping, and checks whether your pricing keeps its margin.

## What it runs and uses

- Runs the llm-forecast tool, release 0.1.1 only, on files you name, and writes reports to a results folder. For a spend forecast, Claude asks for a small file of per-model prices.
- Sets nothing up by itself. If the tool is not already available where Claude runs code, Claude tells you, points you to the project page for the setup steps and asks before adding anything to your computer. When it is set up, the tool and its own dependencies come from the public Python package index.
- Contains no hooks, servers or bundled code, and needs no accounts or logins.

## Your data

The tool itself works where it is run and sends nothing out: no usage data and no telemetry. When Claude runs it, printed output and any file Claude reads to explain the results become part of your conversation with Claude. Remove names, emails and login details from exports before sharing them.

## Requirements

Python 3.10 or later, and an environment where Claude can run code.

## Examples

- "Forecast our token spend for the next 8 weeks from this LiteLLM export."
- "Does a 30 dollar unlimited seat still hold a 30% margin?"
- "Run the llm-forecast demo and explain the results."

## Limits

Gains over the recent usage level are modest and depend on how fast models turn over. On stable usage a simpler method can do as well.

Source, method and issues are on the project page listed with this plugin.

License: MIT
