---
title: llm-forecast
emoji: 📈
colorFrom: blue
colorTo: green
sdk: static
pinned: false
license: mit
short_description: Forecast LLM tokens and spend in your browser
---

# llm-forecast in your browser

A static page that runs the [llm-forecast](https://github.com/azc21086/llm-forecast) Python library inside your browser tab. Pick the demo or drop in a usage export, and you get the forecast with its low to high range, the method comparison on your own history, and a price check.

Your file stays in your browser. Nothing is uploaded and nothing is sent to a server. The page loads the Python runtime from a public CDN the first time, which takes 10 to 20 seconds.

## Files in this folder

| File | Purpose |
|---|---|
| `index.html` | The whole page: layout, script and the short Python glue |
| `llm_forecast-<version>-py3-none-any.whl` | The library, loaded by the page. Built from the repository, see below |

## Update the library inside the page

From the repository root:

```bash
python -m build --wheel --outdir space/
```

Then set `WHEEL` near the top of the script in `index.html` to the new file name, and upload the folder to the Space.

## Create the Space

1. On Hugging Face choose New Space, SDK Static.
2. Upload `index.html`, `README.md` and the wheel from this folder.
3. Open the Space and run the demo to confirm it loads.
