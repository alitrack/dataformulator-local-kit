# Agent notes

## Build & Test

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                 # tests/ only; no server, no model
python scripts/ask.py --help        # CLI health check
```

End-to-end check (needs a running Data Formulator plus a local OpenAI-compatible model):

```bash
python scripts/serve.py --provider loyal --api-base http://127.0.0.1:8034/v1 --models loyal --port 5567
python scripts/ask.py --csv examples/sales.csv --table sales --model-id global-loyal-loyal \
    --question "Bar chart of total revenue by region"
```

## Architecture

- `dflocal/providers.py` — pure function from (name, base URL, models) to the environment
  variables Data Formulator's `model_registry.py` reads.
- `dflocal/client.py` — stdlib-only HTTP client for four endpoints; every workspace call
  carries `X-Workspace-Id`.
- `scripts/` — thin CLIs over the two modules: `serve.py` (launch with env), `ask.py`
  (workspace → upload → question → events), `bench_duckdb.py`, `bootstrap_duckdb_ml.sh`.
- No third-party imports outside `scripts/bench_duckdb.py` and the bootstrap script
  (which use duckdb). Keep it that way so tests stay offline.

## Key patterns

- The analyst stream is NDJSON, not SSE. Events: `tool_start`, `tool_result`, `action`,
  `result`, `completion`, plus `error` / `warning` / `interact`.
- A run succeeds only when a `completion` event arrives; `exit 0` alone is not a verdict.
- Values come from the model list: `global-<provider>-<model>` (lowercase provider).

## Risk gates

- Do not commit real endpoint URLs, hostnames or keys. Use `127.0.0.1` placeholders.
- Do not raise `MAX_IMPORT_ROWS` claims in docs without re-checking the Data Formulator
  source; numbers in README are dated measurements, keep the date with them.
- Any change to the API calls must be re-verified against a live server, not only unit
  tests — the client is small but the contract is external.

## Conventions

- English README (`README.md`), Chinese mirror (`README_cn.md`), cross-linked with an
  English sentence at the top of the Chinese file.
- Python 3.11+, no third-party deps in `dflocal/`.
- Keep scripts runnable from the repo root (`python scripts/<name>.py`).
