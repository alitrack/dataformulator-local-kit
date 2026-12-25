"""Minimal client for Data Formulator's HTTP API (stdlib only).

The web UI is one way to drive the analyst agent; this client is the other. It
covers the four calls a scripted session needs:

    POST /api/sessions/create           create a workspace
    POST /api/tables/create-table       upload a CSV into the workspace
    GET  /api/tables/list-tables        read table metadata
    POST /api/agent/analyst-streaming   ask a question (NDJSON stream)

Every workspace-scoped request must carry the ``X-Workspace-Id`` header; Data
Formulator rejects the call with "No active workspace" otherwise.
"""

from __future__ import annotations

import json
import mimetypes
import os
import uuid
from dataclasses import dataclass
from typing import Iterator
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError


class DataFormulatorError(RuntimeError):
    pass


@dataclass
class Event:
    """One NDJSON event from the analyst stream."""

    type: str
    payload: dict

    def __getitem__(self, key: str):
        return self.payload[key]

    def get(self, key: str, default=None):
        return self.payload.get(key, default)


class DataFormulatorClient:
    def __init__(self, base_url: str, workspace: str | None = None, timeout: int = 900):
        self.base_url = base_url.rstrip("/")
        self.workspace = workspace
        self.timeout = timeout

    # ---------------------------------------------------------------- helpers
    def _headers(self, json_body: bool = True) -> dict[str, str]:
        headers = {}
        if json_body:
            headers["Content-Type"] = "application/json"
        if self.workspace:
            headers["X-Workspace-Id"] = self.workspace
        return headers

    def _post_json(self, path: str, payload: dict) -> dict:
        data = json.dumps(payload).encode("utf-8")
        req = urlrequest.Request(self.base_url + path, data=data, headers=self._headers(), method="POST")
        return self._read_json(req)

    def _get(self, path: str) -> dict:
        req = urlrequest.Request(self.base_url + path, headers=self._headers(json_body=False), method="GET")
        return self._read_json(req)

    def _read_json(self, req: urlrequest.Request) -> dict:
        try:
            with urlrequest.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8", "replace"))
        except HTTPError as exc:  # pragma: no cover - network path
            raise DataFormulatorError(f"{req.full_url}: HTTP {exc.code}") from exc
        except URLError as exc:  # pragma: no cover - network path
            raise DataFormulatorError(f"{req.full_url}: {exc.reason}") from exc
        if isinstance(body, dict) and body.get("status") == "error":
            raise DataFormulatorError(json.dumps(body.get("error", body))[:500])
        return body.get("data", body) if isinstance(body, dict) else body

    # ------------------------------------------------------------- operations
    def create_workspace(self, name: str | None = None) -> str:
        name = name or f"dflocal-{uuid.uuid4().hex[:8]}"
        data = self._post_json("/api/sessions/create", {"name": name})
        self.workspace = data.get("id", name)
        return self.workspace

    def upload_csv(self, path: str, table_name: str | None = None) -> dict:
        if not self.workspace:
            raise DataFormulatorError("call create_workspace() first")
        table_name = table_name or os.path.splitext(os.path.basename(path))[0]
        filename = os.path.basename(path)
        boundary = f"----dflocal{uuid.uuid4().hex}"
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        with open(path, "rb") as handle:
            file_bytes = handle.read()
        parts: list[bytes] = []
        for field, value in (("table_name", table_name),):
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"\r\n\r\n{value}\r\n".encode()
            )
        parts.append(
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
                f"Content-Type: {ctype}\r\n\r\n"
            ).encode()
        )
        parts.append(file_bytes)
        parts.append(f"\r\n--{boundary}--\r\n".encode())
        body = b"".join(parts)
        req = urlrequest.Request(
            self.base_url + "/api/tables/create-table",
            data=body,
            headers=self._headers(json_body=False)
            | {"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        return self._read_json(req)

    def list_tables(self) -> list[dict]:
        data = self._get("/api/tables/list-tables")
        return data.get("tables", [])

    def ask(
        self,
        question: str,
        table: str,
        model_id: str,
        max_iterations: int = 10,
        conversation_id: str | None = None,
        tables: list[str] | None = None,
    ) -> Iterator[Event]:
        """Stream one analyst run as Events."""
        if not self.workspace:
            raise DataFormulatorError("call create_workspace() first")
        available = {t["name"]: t for t in self.list_tables()}
        names = list(dict.fromkeys(tables or [table]))
        for n in names:
            if n not in available:
                raise DataFormulatorError(f"table {n!r} not in workspace {self.workspace!r}")
        metas = [available[n] for n in names]
        payload = {
            "conversation_id": conversation_id or f"dflocal-{uuid.uuid4().hex[:8]}",
            "input_tables": [
                {
                    "name": meta["name"],
                    "display_name": meta["name"],
                    "columns": [{"name": c["name"], "type": c["type"]} for c in meta.get("columns", [])],
                    "row_count": meta.get("row_count"),
                }
                for meta in metas
            ],
            "primary_tables": names,
            "model": {"id": model_id, "is_global": True},
            "max_iterations": max_iterations,
            "user_question": question,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urlrequest.Request(
            self.base_url + "/api/agent/analyst-streaming",
            data=data,
            headers=self._headers(),
            method="POST",
        )
        try:
            with urlrequest.urlopen(req, timeout=self.timeout) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line:
                        continue
                    try:
                        body = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    yield Event(type=body.get("type", "?"), payload=body)
        except HTTPError as exc:  # pragma: no cover - network path
            raise DataFormulatorError(f"analyst-streaming: HTTP {exc.code}") from exc
