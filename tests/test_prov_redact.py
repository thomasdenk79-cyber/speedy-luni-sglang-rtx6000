import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("prov_redact", ROOT / "tools" / "prov_redact.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)
sanitize_argv = MODULE.sanitize_argv


class TestProvRedact(unittest.TestCase):
    def test_secret_named_flags_redact_short_values(self):
        self.assertEqual(
            sanitize_argv(["--api-key", "short", "--authorization=x", "--token", "abc"]),
            ["--api-key", "<redacted>", "<redacted>", "--token", "<redacted>"],
        )

    def test_token_shaped_values_are_redacted(self):
        values = [
            "sk-test",
            "hf_abcdefghijkl",
            "ghp_" + "abcdefghijklmnopqrst",
            "github_pat_abcdefgh",
            "AKIAABCDEFGHIJKLMN",
            "glpat-abcdefgh",
            "npm_abcdefgh",
            "xoxb-abcdefgh",
            "GHP_ABCDEFGHIJKL",
        ]
        self.assertEqual(sanitize_argv(values), ["<redacted>"] * len(values))

    def test_authorization_schemes_are_redacted(self):
        self.assertEqual(sanitize_argv(["Bearer abcdef", "Basic dXNlcjpw"]), ["<redacted>", "<redacted>"])

    def test_url_credentials_are_removed_without_hiding_host(self):
        self.assertEqual(
            sanitize_argv(
                [
                    "https://user:" + "password@example.test/v1",
                    "https://" + "token@example.test/v1",
                ]
            ),
            [
                "https://<redacted>@example.test/v1",
                "https://<redacted>@example.test/v1",
            ],
        )

    def test_inline_headers_and_query_secrets_are_redacted(self):
        self.assertEqual(
            sanitize_argv(
                [
                    "X-API-Key: secret-value",
                    "--api-key:secret-value",
                    "https://host.test/?x=1&api_key=secret-value",
                ]
            ),
            ["<redacted>", "<redacted>", "<redacted>"],
        )

    def test_safe_values_survive(self):
        argv = ["--engine-sha", "22361b43cdad", "--levels", "1,4", "--url", "http://127.0.0.1:30000"]
        self.assertEqual(sanitize_argv(argv), argv)

    def test_inline_environment_secret_names_are_redacted(self):
        self.assertEqual(sanitize_argv(["SGLANG_ADMIN_API_KEY=value"]), ["<redacted>"])


if __name__ == "__main__":
    unittest.main()
