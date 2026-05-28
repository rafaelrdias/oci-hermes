from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import contextlib
import io

from hermes import cli
from hermes.config import config_path, initialize, load_config
from hermes.llm import chat_completions_url


class HermesCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = mock.patch.dict(os.environ, {"HERMES_HOME": self.tmp.name}, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_init_creates_config_and_state_files(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["init"]), 0)

        path = config_path()
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["model_alias"], "oci-grok41r-web")
        self.assertTrue((Path(self.tmp.name) / "history.jsonl").exists())

    def test_config_validate_reports_missing_environment(self) -> None:
        initialize()

        with mock.patch.dict(os.environ, {"OCI_RESPONSES_API_KEY": "", "OCI_RESPONSES_REGION": ""}, clear=False):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(["config", "validate"]), 1)

    def test_chat_url_uses_region_default(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"OPENAI_BASE_URL": "", "OCI_RESPONSES_REGION": "sa-saopaulo-1"},
            clear=False,
        ):
            self.assertEqual(
                chat_completions_url(),
                "https://inference.generativeai.sa-saopaulo-1.oci.oraclecloud.com/openai/v1/chat/completions",
            )

    def test_load_config_reads_ssh_defaults(self) -> None:
        initialize()
        config = load_config()

        self.assertEqual(config.ssh_alias, "hermes-oci")
        self.assertEqual(config.workdir, "~/hermes-tasks")
        self.assertEqual(config.timeout_seconds, 120)


if __name__ == "__main__":
    unittest.main()
