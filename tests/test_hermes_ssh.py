from __future__ import annotations

import unittest

from hermes.ssh import remote_script, ssh_command, validate_alias


class HermesSshTests(unittest.TestCase):
    def test_validate_alias_accepts_local_alias(self) -> None:
        self.assertEqual(validate_alias("hermes-oci"), "hermes-oci")

    def test_validate_alias_rejects_shell_content(self) -> None:
        with self.assertRaises(ValueError):
            validate_alias("hermes-oci; uname")

    def test_remote_script_sets_workdir_and_command(self) -> None:
        script = remote_script("uname -a", "~/hermes-tasks")

        self.assertIn("mkdir -p", script)
        self.assertIn("$HOME/hermes-tasks", script)
        self.assertIn("exec bash -lc", script)

    def test_ssh_command_uses_batch_options(self) -> None:
        argv = ssh_command("hermes-oci", "uname -a", "~/hermes-tasks", 30)

        self.assertEqual(argv[0], "ssh")
        self.assertIn("BatchMode=yes", argv)
        self.assertIn("IdentitiesOnly=yes", argv)
        self.assertIn("StrictHostKeyChecking=accept-new", argv)
        self.assertIn("ConnectTimeout=30", argv)


if __name__ == "__main__":
    unittest.main()
