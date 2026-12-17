# Sample exports

Small synthetic usage files, one for each export format the tool reads. They contain made-up
numbers, so you can try the tool on a file that looks like yours before using your own data.

| File | Format |
|---|---|
| `openai_sample.csv` | OpenAI usage export |
| `anthropic_sample.csv` | Anthropic usage report |
| `openrouter_sample.csv` | OpenRouter activity export |
| `litellm_sample.csv` | LiteLLM spend logs |
| `langfuse_sample.csv` | Langfuse observations (two days only, to try `check`) |
| `bedrock_sample.jsonl` | AWS Bedrock model invocation log (one JSON record per request) |
| `focus_sample.csv` | FOCUS billing export (AWS, Azure, Google Cloud and others) |

```bash
llm-forecast check examples/samples/openai_sample.csv
llm-forecast run examples/samples/openai_sample.csv --next 4w
```
