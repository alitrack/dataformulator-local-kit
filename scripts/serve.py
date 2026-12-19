#!/usr/bin/env python3
"""Start Data Formulator with a local OpenAI-compatible model pre-registered.

Example:
    python scripts/serve.py --provider loyal \
        --api-base http://127.0.0.1:8034/v1 --models loyal --port 5567

The provider environment variables are the same ones Data Formulator's
model_registry.py documents; this script just saves you from typing them.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys


import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from dflocal.providers import Provider


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--provider", required=True, help="provider prefix, e.g. loyal / vllm / local")
    p.add_argument("--api-base", required=True, help="OpenAI-compatible base URL, e.g. http://127.0.0.1:8034/v1")
    p.add_argument("--models", required=True, help="comma separated model names")
    p.add_argument("--api-key", default=None, help="credential; local servers usually accept any value")
    p.add_argument("--endpoint", default="openai", help="LiteLLM endpoint type (default: openai)")
    p.add_argument("--port", type=int, default=5567)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--sandbox", choices=["local", "docker"], default="local")
    p.add_argument("--python", default=sys.executable)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    provider = Provider(
        name=args.provider,
        api_base=args.api_base,
        models=[m for m in args.models.split(",") if m.strip()],
        api_key=args.api_key,
        endpoint=args.endpoint,
    )
    env = os.environ.copy()
    env.update(provider.env())

    if shutil.which(args.python) is None and not os.path.exists(args.python):
        print(f"python not found: {args.python}", file=sys.stderr)
        return 2

    cmd = [args.python, "-m", "data_formulator", "-p", str(args.port), "--host", args.host, "--sandbox", args.sandbox]
    print("registering provider:", ", ".join(f"{k}={v}" for k, v in provider.env().items() if not k.endswith("API_KEY")))
    print("open http://%s:%d after the server reports Ready" % (args.host, args.port))
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
