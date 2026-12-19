"""Tests that do not need a running Data Formulator or model endpoint."""

from __future__ import annotations

import unittest

from dflocal.providers import PLACEHOLDER_KEY, Provider


class ProviderTest(unittest.TestCase):
    def test_env_shape(self) -> None:
        p = Provider(name="loyal", api_base="http://127.0.0.1:8034/v1", models=["loyal"])
        self.assertEqual(
            p.env(),
            {
                "LOYAL_ENABLED": "true",
                "LOYAL_ENDPOINT": "openai",
                "LOYAL_API_BASE": "http://127.0.0.1:8034/v1",
                "LOYAL_API_KEY": PLACEHOLDER_KEY,
                "LOYAL_MODELS": "loyal",
            },
        )

    def test_trailing_slash_and_multiple_models(self) -> None:
        p = Provider(name="vllm", api_base="http://localhost:8000/v1/", models=["a", " b "])
        self.assertEqual(p.env()["VLLM_API_BASE"], "http://localhost:8000/v1")
        self.assertEqual(p.env()["VLLM_MODELS"], "a,b")

    def test_model_id(self) -> None:
        p = Provider(name="loyal", api_base="http://x/v1", models=["loyal"])
        self.assertEqual(p.model_id(), "global-loyal-loyal")
        self.assertEqual(p.model_id("other"), "global-loyal-other")

    def test_rejects_empty(self) -> None:
        with self.assertRaises(ValueError):
            Provider(name="", api_base="http://x/v1", models=["m"])
        with self.assertRaises(ValueError):
            Provider(name="a b", api_base="http://x/v1", models=["m"])
        with self.assertRaises(ValueError):
            Provider(name="p", api_base="http://x/v1", models=[])


if __name__ == "__main__":
    unittest.main()
