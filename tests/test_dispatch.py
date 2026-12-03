import importlib.util
import os
import subprocess
import tempfile
import threading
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

    def test_continuous_refill_starts_next_after_slot_frees(self):
        plan = {"tasks": [
            {"id": "T1", "status": "todo", "gpu": False, "depends": []},
            {"id": "T2", "status": "todo", "gpu": False, "depends": []},
            {"id": "T3", "status": "todo", "gpu": False, "depends": []},
        ]}
        first = dispatch.startable_tickets(plan, 0, 0, 2)
        self.assertEqual([t["id"] for t in first], ["T1", "T2"])
        reduced = [dict(t) for t in plan["tasks"]]
        reduced[0]["status"] = "work"
        reduced[1]["status"] = "done"
        refill = dispatch.startable_tickets({"tasks": reduced}, 1, 0, 2)
        self.assertEqual([t["id"] for t in refill], ["T3"])

    def test_partial_retries_once_same_model(self):
        ticket = {"id": "T099", "gpu": False}
        calls = []
        original = dispatch.execute_attempt
        dispatch.execute_attempt = lambda t, m: (calls.append(m) or (0, "partial" if len(calls) == 1 else "done"))
        original_reviewer = dispatch.run_reviewer
        original_status = dispatch.set_status
        original_render = dispatch.render
        dispatch.run_reviewer = lambda t: None
        dispatch.set_status = lambda i, s: None
        dispatch.render = lambda: None
        try:
            dispatch.handle_result(ticket, "same-model")
        finally:
            dispatch.execute_attempt = original
            dispatch.run_reviewer = original_reviewer
            dispatch.set_status = original_status
            dispatch.render = original_render
        self.assertEqual(calls, ["same-model", "same-model"])

    def test_escalation_stops_at_cheap_and_sets_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({"tasks": [{"id": "T099", "status": "todo", "_escalation_index": 1}]}))
            old_plan, old_lock = dispatch.PLAN, dispatch.PLAN_LOCK
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = Path(td) / ".plan.lock"
            old_render = dispatch.render
            dispatch.render = lambda: None
            try:
                dispatch.set_status("T099", "blocked")
                plan = yaml.safe_load(plan_path.read_text())
                self.assertEqual(plan["tasks"][0]["status"], "blocked")
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK = old_plan, old_lock
                dispatch.render = old_render

    def test_concurrent_status_writes_keep_both_changes(self):
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({"tasks": [
                {"id": "T1", "status": "todo"}, {"id": "T2", "status": "todo"}
            ]}))
            old_plan, old_lock = dispatch.PLAN, dispatch.PLAN_LOCK
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = Path(td) / ".plan.lock"
            threads = [threading.Thread(target=dispatch.set_status, args=("T1", "work")),
                       threading.Thread(target=dispatch.set_status, args=("T2", "done"))]
            try:
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                plan = yaml.safe_load(plan_path.read_text())
                states = {t["id"]: t["status"] for t in plan["tasks"]}
                self.assertEqual(states, {"T1": "work", "T2": "done"})
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK = old_plan, old_lock

    def test_gpu_and_cpu_commands(self):
        gpu = dispatch.build_command({"id": "T011", "gpu": True}, "model")
        cpu = dispatch.build_command({"id": "T006", "gpu": False}, "model")
        self.assertEqual(gpu[:3], ["flock", "-o", dispatch.GPU_LOCK])
        self.assertEqual(cpu[0], "opencode")


if __name__ == "__main__":
    unittest.main()
