# Data Formulator Local Kit

Small helper kit for running [Data Formulator](https://github.com/microsoft/data-formulator)
against a **locally hosted** OpenAI-compatible model (llama.cpp, vLLM, SGLang, LM Studio,
Ollama, …), and for scripting analyst runs without the web UI.

Data Formulator is an MIT-licensed research prototype from Microsoft Research: an
AI-assisted workspace that turns questions into Python, charts and reports. It talks to
models through LiteLLM, and it discovers local providers from environment variables.
Remembering those variables and the four HTTP calls a scripted session needs is the
whole job this kit removes.

> Status: **research helper**, not a product, not affiliated with Microsoft. Data
> Formulator itself is beta software (0.8.0b1 at the time of writing).

## What it gives you

| Piece | Purpose |
|---|---|
| `scripts/serve.py` | Start Data Formulator with your local endpoint registered as a provider |
| `scripts/ask.py` | Create a workspace, upload a CSV, ask one question, print the event stream |
| `dflocal/client.py` | Stdlib-only client for `sessions/create`, `tables/create-table`, `agent/analyst-streaming` |
| `scripts/bootstrap_duckdb_ml.sh` | Pin DuckDB to a version the community registry has, pre-install the `ml` extension for the sandbox |
| `scripts/bench_duckdb.py` | Reproduce the DuckDB aggregation numbers below |

```mermaid
flowchart LR
    Q[question] --> DF[Data Formulator<br/>analyst agent]
    DF -->|tool calls| SB[local sandbox<br/>pandas / DuckDB]
    SB -->|parquet results| DF
    DF -->|chart spec + summary| U[user]
    M[local model<br/>OpenAI-compatible] --- DF
```

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # data_formulator==0.8.0b1, duckdb==2.0.1

# 1) start Data Formulator, with a local model registered as provider "loyal"
python scripts/serve.py --provider loyal \
    --api-base http://127.0.0.1:8034/v1 --models loyal --port 5567

# 2) in another shell: upload examples/sales.csv and ask one question
python scripts/ask.py --csv examples/sales.csv --table sales \
    --model-id global-loyal-loyal \
    --question "Bar chart of total revenue by region, and name the region with the highest total"
```

`ask.py` prints every `tool_start` / `tool_result` / `chart` / `completion` event and
exits non-zero when the run ends without a final answer. Add `--events-out run.ndjson`
to keep the raw stream.

If you prefer the web UI, only step 1 matters: open `http://127.0.0.1:5567`, pick the
model in the model list, and work from there.

## Numbers measured with this kit

Measured on 2026-12-18 with Data Formulator 0.8.0b1 and a 27B ternary model (6.16 GB
GGUF). These are single runs on specific hardware — treat them as order-of-magnitude,
not as benchmarks.

| Setting | Task | Wall clock |
|---|---|---|
| RTX 4090, 65K ctx, q8_0 KV | 48-row CSV, one chart | 17.4 s |
| RTX 4090, same | 1,000,000-row CSV, one chart | 49.1 s (5 tool calls, 2 failed chart attempts) |
| EPYC 7T83, 128 threads, CPU only | decode | 9.4 tok/s |
| Apple M3 Ultra, CPU build | decode | 13.7–14.6 tok/s |
| 8 vCPU WSL, DuckDB 2.0.1 | 20M-row parquet group-by | 32–39 ms |

The first analyst request of a session carried an 8,804-token prompt; that prefill is the
part GPU users notice least and CPU-only users notice most (≈110 s at 80 tok/s prefill).

## Things that bite

Details in [docs/PITFALLS.md](docs/PITFALLS.md). Short version:

1. **`X-Workspace-Id` is mandatory** after `sessions/create`; uploads and questions fail
   with "No active workspace" without it.
2. **Data Formulator's loaders cap imports at 2,000,000 rows** (`MAX_IMPORT_ROWS`); file
   uploads are not capped, but the UI only displays 10,000 rows.
3. **The sandbox blocks network and file writes**, so `INSTALL ml FROM community` fails
   inside agent code. Pre-install the extension once (see the bootstrap script), then
   `LOAD ml` works.
4. **duckdb-ml models live in process memory.** The sandbox is a pool of warm workers, so
   train *and* predict must be in the same `execute_python_script` call.
5. **Local models are the weak link, not the sandbox.** A 27B-class model can drive the
   agent loop; small models (7–8B) fail on joins and structured output. Expect a repair
   loop when the model misremembers a library API.

## Layout

```
dflocal/         provider + client helpers (stdlib only)
scripts/         serve.py, ask.py, bench_duckdb.py, bootstrap_duckdb_ml.sh
examples/        tiny CSV used by the quick start
docs/PITFALLS.md notes behind the list above
tests/           offline unit tests (no server, no model)
```

## License

MIT. Data Formulator is a separate Microsoft project under its own MIT license.
