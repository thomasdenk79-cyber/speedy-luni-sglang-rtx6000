import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("dispatch", ROOT / "tools" / "dispatch.py")
dispatch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dispatch)


class DispatchTests(unittest.TestCase):
    def test_ready_selection_dependency_blocking(self):
        plan = {"tasks": [
            {"id": "T001", "status": "done", "depends": []},
            {"id": "T002", "status": "todo", "depends": ["T001"]},
            {"id": "T003", "status": "todo", "depends": ["T002"]},
            {"id": "T004", "status": "work", "depends": []},
        ]}
        self.assertEqual([t["id"] for t in dispatch.ready_tasks(plan)], ["T002"])

    def test_gpu_command_is_serialized_by_flock(self):
        ticket = {"id": "T011", "gpu": "yes"}
        cmd = dispatch.build_command(ticket, "github-copilot/mai-code-2-flash#max")
        self.assertEqual(cmd[:2], ["flock", dispatch.GPU_LOCK])
        self.assertEqual(cmd[2:4], ["opencode", "run"])

    def test_cpu_command_has_no_gpu_lock(self):
        ticket = {"id": "T006", "gpu": "no"}
        cmd = dispatch.build_command(ticket, "github-copilot/mai-code-2-flash#max")
        self.assertEqual(cmd[0], "opencode")

    def test_escalation_order(self):
        data = yaml.safe_load(dispatch.MODELS.read_text())
        self.assertEqual(data["escalation"][:4], ["executor", "cheap", "opus", "astra"])
        self.assertTrue(dispatch.model_for("executor", data).endswith("#max"))
        self.assertEqual(dispatch.model_for("opus", data), "github-copilot/claude-opus-5.5")
        self.assertEqual(dispatch.model_for("astra", data), "github-copilot/gpt-6.2-astra")

    def test_ticket_model_uses_rendered_ticket_variant(self):
        ticket = {"model": "github-copilot/mai-code-2-flash (reasoning: max)"}
        data = yaml.safe_load(dispatch.MODELS.read_text())
        self.assertEqual(dispatch.ticket_model(ticket, data), "github-copilot/mai-code-2-flash#max")

    def test_fake_opencode_binary(self):
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "opencode"
            fake.write_text("#!/bin/sh\nprintf '%s\\n' '{\"event\":\"ok\"}'\n")
            fake.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{td}:{env['PATH']}"
            ticket = {"id": "T099", "gpu": "no", "model": "github-copilot/mai-code-2-flash (reasoning: max)"}
            model = dispatch.ticket_model(ticket, yaml.safe_load(dispatch.MODELS.read_text()))
            proc = subprocess.run(dispatch.build_command(ticket, model), cwd=ROOT, env=env,
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0)
            self.assertIn('"event":"ok"', proc.stdout)


if __name__ == "__main__":
    unittest.main()
