# Pitfalls found while wiring Data Formulator to local models

Notes from building this kit against Data Formulator 0.8.0b1 (2026-12). File paths are
relative to the Data Formulator repository.

## 1. The workspace header

`POST /api/sessions/create` returns `{"id": ...}`. Every later call
(`tables/create-table`, `tables/list-tables`, `agent/analyst-streaming`) must send
`X-Workspace-Id: <id>`. Without it the server answers `No active workspace.
X-Workspace-Id header is required.` (`workspace_factory.py`).

When you reuse a workspace across processes, pass `--workspace` to `ask.py` instead of
creating a new one; tables live in the workspace, not in the process.

## 2. Import and display limits

`py-src/data_formulator/data_loader/external_data_loader.py` sets
`MAX_IMPORT_ROWS = 2_000_000`. Every loader (including the local-folder loader, parquet
included) clamps to `min(size, 2_000_000)`. File uploads are not clamped, but the
frontend only receives `max_display_rows` (default 10,000) rows for display.

Practical consequence: Data Formulator is a single-machine exploration workspace for
million-row data, not a warehouse client.

## 3. The sandbox blocks the obvious way to install extensions

`LocalSandbox` installs a Python audit hook that forbids network access and file writes.
Inside `execute_python_script`, `INSTALL ml FROM community` fails with an HTTP error, and
`LOAD 'path/to/ml.duckdb_extension'` fails the signature check.

What works: install the extension **once, outside the sandbox**, in the same Python
environment (`INSTALL ml FROM community`). The sandbox can then `LOAD ml`, because the
extension file is read through DuckDB's C++ code path, which does not raise Python audit
events.

Also check the version pairing: the community registry serves `ml` for DuckDB 1.5.x,
2.0.0 and 2.0.1; for a `2.1.0.dev` wheel it returns 404. `scripts/bootstrap_duckdb_ml.sh`
pins `duckdb==2.0.1` for that reason.

## 4. duckdb-ml model state is per process

Models and deployment state live in memory inside the DuckDB instance. The sandbox is a
pool of two warm workers and every call gets a fresh namespace, so a model trained in one
`execute_python_script` call may not exist in the next one. Put training and prediction
in the same script.

## 5. Weak models fail on library APIs, not on tool calling

With a 27B-class local model the agent loop works: inspection tool, then a chart action,
then a summary. What breaks is API recall — for example `DataFrame.sort_values(ascending=False)`
(needs `by=`) or `agg(total='col')` against pandas 3.1. Each failure costs a repair round;
on a 1,000,000-row table that turned a 17 s run into 49 s.

Mitigations that help more than swapping models:

- put the current pandas/DuckDB idioms into Data Formulator's user rules
  (`knowledge/rules/*.md`), which are injected into the prompt;
- raise `max_repair_attempts` for long tasks;
- prefer DuckDB SQL over pandas for large tables.

## 6. Image inputs need a vision model

`/v1/models` on a text-only server reports `input_modalities: ["text"]`. Data Formulator
strips images and retries after an image deserialization error
(`agents/client_utils.py`), so screenshot-based data extraction silently degrades to
"no image". Do not plan on that path with a text-only model.
