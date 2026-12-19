#!/usr/bin/env bash
# Pre-install the duckdb-ml community extension for a Data Formulator sandbox.
#
# Why a bootstrap step: the local sandbox blocks network access and file writes,
# so `INSTALL ml FROM community` fails inside agent code. Installing it once in
# the same Python environment is enough; the sandbox can then `LOAD ml`.
#
# Note: the community registry has no build for duckdb 2.1.x preview wheels, so
# this pins duckdb to 2.0.1. Adjust if a newer build becomes available.
set -euo pipefail

PY="${PYTHON:-python3}"
DUCKDB_VERSION="${DUCKDB_VERSION:-2.0.1}"

echo "== pinning duckdb==${DUCKDB_VERSION} in ${PY}"
if "$PY" -m pip --version >/dev/null 2>&1; then
  "$PY" -m pip install --quiet "duckdb==${DUCKDB_VERSION}"
else
  uv pip install --python "$PY" --quiet "duckdb==${DUCKDB_VERSION}"
fi

echo "== installing ml extension from the community registry"
"$PY" - <<'PYCODE'
import duckdb

con = duckdb.connect()
con.execute("INSTALL ml FROM community")
con.execute("LOAD ml")
row = con.execute(
    "SELECT extension_name, installed, loaded FROM duckdb_extensions() WHERE extension_name = 'ml'"
).fetchone()
print("ml:", row)

train = con.execute(
    """SELECT * FROM ml_train('smoke', 'linear_regression',
        '[100,200,300,400]', '[[50,2],[80,3],[120,3],[150,4]]', '{}')"""
).fetchdf()
pred = con.execute("SELECT * FROM ml_predict('smoke','[100.0,3.0]')").fetchall()
print("r2:", float(train["r_squared"][0]), "predict:", pred[0][0])
PYCODE
