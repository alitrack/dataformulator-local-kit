"""Provider configuration for Data Formulator's environment-based model registry.

Data Formulator (py-src/data_formulator/model_registry.py) discovers every
environment variable that ends with ``_ENABLED=true`` and then reads, for each
provider prefix ``P``:

    P_ENDPOINT   call type understood by LiteLLM (default: openai)
    P_API_BASE   base URL of an OpenAI-compatible server
    P_API_KEY    credential (a placeholder is fine for local servers)
    P_MODELS     comma separated model names

This module turns a small Provider object into exactly those variables, so the
same recipe works for llama.cpp, vLLM, SGLang, LM Studio or Ollama.
"""

from __future__ import annotations

from dataclasses import dataclass, field

PLACEHOLDER_KEY = "local-placeholder"


@dataclass
class Provider:
    """A local model endpoint exposed to Data Formulator."""

    name: str
    api_base: str
    models: list[str] = field(default_factory=list)
    api_key: str | None = None
    endpoint: str = "openai"

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        self.api_base = self.api_base.strip().rstrip("/")
        self.endpoint = (self.endpoint or "openai").strip().lower()
        if not self.name:
            raise ValueError("provider name is required")
        if not self.name.replace("-", "_").isalnum():
            raise ValueError(f"provider name must be alphanumeric: {self.name!r}")
        if not self.api_base:
            raise ValueError("api_base is required")
        self.models = [m.strip() for m in self.models if m and m.strip()]
        if not self.models:
            raise ValueError("at least one model name is required")

    @property
    def prefix(self) -> str:
        return self.name.upper().replace("-", "_")

    def env(self) -> dict[str, str]:
        """Environment variables consumed by Data Formulator at startup."""
        prefix = self.prefix
        return {
            f"{prefix}_ENABLED": "true",
            f"{prefix}_ENDPOINT": self.endpoint,
            f"{prefix}_API_BASE": self.api_base,
            f"{prefix}_API_KEY": self.api_key or PLACEHOLDER_KEY,
            f"{prefix}_MODELS": ",".join(self.models),
        }

    def model_id(self, model: str | None = None) -> str:
        """Public model id returned by /api/agent/list-global-models."""
        chosen = model or self.models[0]
        return f"global-{self.prefix.lower()}-{chosen}"
