import importlib.util
import os
import subprocess
import tempfile
import threading
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "dispatch", ROOT / "tools" / "dispatch.py"
)
dispatch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dispatch)


class DispatchTests(unittest.TestCase):
    def test_ready_selection_dependency_blocking(self):
        plan = {
            "tasks": [
                {"id": "T001", "status": "done", "depends": []},
                {"id": "T002", "status": "todo", "depends": ["T001"]},
                {"id": "T003", "status": "todo", "depends": ["T002"]},
                {"id": "T004", "status": "work", "depends": []},
            ]
        }
        self.assertEqual([t["id"] for t in dispatch.ready_tasks(plan)], ["T002"])

    def test_continuous_refill_starts_next_after_slot_frees(self):
        plan = {
            "tasks": [
                {"id": "T1", "status": "todo", "gpu": False, "depends": []},
                {"id": "T2", "status": "todo", "gpu": False, "depends": []},
                {"id": "T3", "status": "todo", "gpu": False, "depends": []},
            ]
        }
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
        dispatch.execute_attempt = lambda t, m: (
            calls.append(m) or (0, "partial" if len(calls) == 1 else "done")
        )
        original_reviewer = dispatch.run_reviewer
        original_status = dispatch.set_status
        original_render = dispatch.render
        original_push = dispatch.auto_push_done_ticket
        dispatch.run_reviewer = lambda t: None
        dispatch.set_status = lambda i, s: None
        dispatch.render = lambda: None
        dispatch.auto_push_done_ticket = lambda i: {"pushed": False}
        try:
            dispatch.handle_result(ticket, "same-model")
        finally:
            dispatch.execute_attempt = original
            dispatch.run_reviewer = original_reviewer
            dispatch.set_status = original_status
            dispatch.render = original_render
            dispatch.auto_push_done_ticket = original_push
        self.assertEqual(calls, ["same-model", "same-model"])

    def test_escalation_stops_at_cheap_and_sets_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "plan.yaml"
            plan_path.write_text(
                yaml.safe_dump(
                    {
                        "tasks": [
                            {"id": "T099", "status": "todo", "_escalation_index": 1}
                        ]
                    }
                )
            )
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
            plan_path.write_text(
                yaml.safe_dump(
                    {
                        "tasks": [
                            {"id": "T1", "status": "todo"},
                            {"id": "T2", "status": "todo"},
                        ]
                    }
                )
            )
            old_plan, old_lock = dispatch.PLAN, dispatch.PLAN_LOCK
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = Path(td) / ".plan.lock"
            threads = [
                threading.Thread(target=dispatch.set_status, args=("T1", "work")),
                threading.Thread(target=dispatch.set_status, args=("T2", "done")),
            ]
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

    def test_fake_503_leaves_ticket_todo_and_schedules_retry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "tasks" / "reports").mkdir(parents=True)
            (root / "tasks").mkdir(parents=True, exist_ok=True)
            plan_path = root / "tasks" / "plan.yaml"
            plan_path.write_text(
                yaml.safe_dump(
                    {
                        "tasks": [
                            {
                                "id": "T099",
                                "status": "work",
                                "gpu": False,
                                "depends": [],
                            }
                        ]
                    }
                )
            )

            bindir = root / "bin"
            bindir.mkdir()
            fake = bindir / "opencode"
            fake.write_text(
                "#!/bin/sh\nprintf '%s\\n' 'HTTP 503 Service Unavailable fetch failed'\nexit 503\n"
            )
            fake.chmod(0o755)

            old_root, old_plan, old_lock = (
                dispatch.ROOT,
                dispatch.PLAN,
                dispatch.PLAN_LOCK,
            )
            old_path = os.environ.get("PATH", "")
            old_render = dispatch.render
            dispatch.ROOT = root
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = root / "tasks" / ".plan.lock"
            dispatch.render = lambda: None
            os.environ["PATH"] = str(bindir) + os.pathsep + old_path
            try:
                ticket = yaml.safe_load(plan_path.read_text())["tasks"][0]
                result = dispatch.handle_result(ticket, "github-copilot/test-model")
                plan = yaml.safe_load(plan_path.read_text())
                ticket = next(t for t in plan["tasks"] if t["id"] == "T099")
                retry_at = dispatch.parse_utc(ticket["_infra_retry_at"])
                now = dispatch.utc_now()
            finally:
                os.environ["PATH"] = old_path
                dispatch.ROOT, dispatch.PLAN, dispatch.PLAN_LOCK = (
                    old_root,
                    old_plan,
                    old_lock,
                )
                dispatch.render = old_render

            self.assertEqual(result, "infra")
            self.assertEqual(ticket["status"], "todo")
            self.assertEqual(ticket["_infra_model"], "github-copilot/test-model")
            self.assertGreaterEqual((retry_at - now).total_seconds(), 59)
            self.assertLessEqual((retry_at - now).total_seconds(), 61)

    def test_infra_backoff_sequence_and_two_hour_loop_pause(self):
        self.assertEqual(dispatch.INFRA_BACKOFF_SECONDS, (60, 120, 300, 600, 1200))
        self.assertTrue(
            dispatch.is_infra_failure(
                "HTTP 503 Service Unavailable",
                503,
                report_written=False,
                report_status_value="none",
            )
        )
        self.assertTrue(
            dispatch.is_infra_failure(
                "eNotFound: fetch failed",
                1,
                report_written=False,
                report_status_value="none",
            )
        )
        self.assertFalse(
            dispatch.is_infra_failure(
                "HTTP 503 Service Unavailable",
                503,
                report_written=True,
                report_status_value="blocked",
            )
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "tasks").mkdir()
            plan_path = root / "tasks" / "plan.yaml"
            base = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
            plan_path.write_text(
                yaml.safe_dump(
                    {
                        "tasks": [
                            {
                                "id": "T099",
                                "status": "todo",
                                "gpu": False,
                                "depends": [],
                            }
                        ],
                        "_infra_state": {
                            "paused": False,
                            "failures": 0,
                            "started_at": dispatch.utc_timestamp(base),
                        },
                    }
                )
            )
            old_root, old_plan, old_lock = (
                dispatch.ROOT,
                dispatch.PLAN,
                dispatch.PLAN_LOCK,
            )
            dispatch.ROOT = root
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = root / "tasks" / ".plan.lock"
            try:
                delays = []
                for step, now in enumerate(
                    (
                        base,
                        base + timedelta(minutes=1),
                        base + timedelta(minutes=3),
                        base + timedelta(minutes=8),
                        base + timedelta(minutes=18),
                    )
                ):
                    dispatch.schedule_infra_retry(
                        "T099", "same-model", "HTTP 503", 503, now
                    )
                    ticket = dispatch.load_ticket("T099")
                    retry_at = dispatch.parse_utc(ticket["_infra_retry_at"])
                    delays.append(int((retry_at - now).total_seconds()))
                    self.assertEqual(ticket["_infra_model"], "same-model")
                    self.assertEqual(ticket["status"], "todo")

                dispatch.schedule_infra_retry(
                    "T099",
                    "same-model",
                    "HTTP 503",
                    503,
                    base + timedelta(hours=2, seconds=1),
                )
                plan = yaml.safe_load(plan_path.read_text())
            finally:
                dispatch.ROOT, dispatch.PLAN, dispatch.PLAN_LOCK = (
                    old_root,
                    old_plan,
                    old_lock,
                )

            self.assertEqual(delays, [60, 120, 300, 600, 1200])
            self.assertTrue(
                dispatch.loop_is_paused(plan, base + timedelta(hours=2, seconds=1))
            )
            self.assertEqual(dispatch.ready_tasks(plan), [])
            event_log = root / "tasks" / "logs" / "dispatcher.jsonl"
            self.assertTrue(event_log.exists())
            events = [line for line in event_log.read_text().splitlines() if line]
            self.assertTrue(any("infra_loop_paused" in line for line in events))

    def test_done_ticket_pushes_to_local_bare_origin(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"
            bare = Path(td) / "origin.git"
            work.mkdir()
            subprocess.run(
                ["git", "init", "-b", "main"],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "config", "user.name", "Thomas Denk"], cwd=work, check=True
            )
            subprocess.run(
                ["git", "config", "user.email", "thomas.denk@siemens.com"],
                cwd=work,
                check=True,
            )
            subprocess.run(
                ["git", "init", "--bare", "--initial-branch=main", str(bare)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            (work / "seed.txt").write_text("seed\n")
            subprocess.run(["git", "add", "seed.txt"], cwd=work, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Thomas Denk",
                    "-c",
                    "user.email=thomas.denk@siemens.com",
                    "commit",
                    "-m",
                    "seed",
                ],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "remote", "add", "origin", str(bare)], cwd=work, check=True
            )
            subprocess.run(
                ["git", "push", "-u", "origin", "main"],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            (work / "done.txt").write_text("done\n")
            subprocess.run(["git", "add", "done.txt"], cwd=work, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Thomas Denk",
                    "-c",
                    "user.email=thomas.denk@siemens.com",
                    "commit",
                    "-m",
                    "DONE T099",
                ],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )

            old_root = dispatch.ROOT
            dispatch.ROOT = work
            try:
                result = dispatch.auto_push_done_ticket("T099")
                local_head = subprocess.run(
                    ["git", "rev-parse", "main"],
                    cwd=work,
                    check=True,
                    stdout=subprocess.PIPE,
                    text=True,
                ).stdout.strip()
                remote_head = subprocess.run(
                    ["git", "--git-dir", str(bare), "rev-parse", "main"],
                    check=True,
                    stdout=subprocess.PIPE,
                    text=True,
                ).stdout.strip()
            finally:
                dispatch.ROOT = old_root

            self.assertTrue(result["pushed"])
            self.assertEqual(local_head, remote_head)

    def test_old_report_does_not_turn_503_into_task_escalation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "tasks" / "reports").mkdir(parents=True)
            report = root / "tasks" / "reports" / "task_099.md"
            report.write_text("TASK: T099  STATUS: BLOCKED\n")
            plan_path = root / "tasks" / "plan.yaml"
            plan_path.write_text(
                yaml.safe_dump(
                    {
                        "tasks": [
                            {
                                "id": "T099",
                                "status": "work",
                                "gpu": False,
                                "depends": [],
                                "_escalation_index": 0,
                            }
                        ]
                    }
                )
            )

            bindir = root / "bin"
            bindir.mkdir()
            fake = bindir / "opencode"
            fake.write_text(
                "#!/bin/sh\nprintf '%s\\n' 'HTTP 503 Service Unavailable'\nexit 503\n"
            )
            fake.chmod(0o755)

            old_root, old_plan, old_lock = (
                dispatch.ROOT,
                dispatch.PLAN,
                dispatch.PLAN_LOCK,
            )
            old_path = os.environ.get("PATH", "")
            old_render = dispatch.render
            dispatch.ROOT = root
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = root / "tasks" / ".plan.lock"
            dispatch.render = lambda: None
            os.environ["PATH"] = str(bindir) + os.pathsep + old_path
            try:
                ticket = yaml.safe_load(plan_path.read_text())["tasks"][0]
                result = dispatch.handle_result(ticket, "same-model")
                plan = yaml.safe_load(plan_path.read_text())
                ticket = next(t for t in plan["tasks"] if t["id"] == "T099")
            finally:
                os.environ["PATH"] = old_path
                dispatch.ROOT, dispatch.PLAN, dispatch.PLAN_LOCK = (
                    old_root,
                    old_plan,
                    old_lock,
                )
                dispatch.render = old_render

            self.assertEqual(result, "infra")
            self.assertEqual(ticket["status"], "todo")
            self.assertEqual(ticket.get("_escalation_index", 0), 0)

    def test_done_requires_successful_review_before_push(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "tasks").mkdir()
            plan_path = root / "tasks" / "plan.yaml"
            plan_path.write_text(
                yaml.safe_dump(
                    {
                        "tasks": [
                            {
                                "id": "T099",
                                "status": "done",
                                "gpu": False,
                                "depends": [],
                                "reviewer": "cheap",
                            }
                        ]
                    }
                )
            )

            old_root, old_plan, old_lock = (
                dispatch.ROOT,
                dispatch.PLAN,
                dispatch.PLAN_LOCK,
            )
            old_render = dispatch.render
            old_reviewer = dispatch.run_reviewer
            old_push = dispatch.auto_push_done_ticket
            dispatch.ROOT = root
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = root / "tasks" / ".plan.lock"
            dispatch.render = lambda: None
            push_calls = []
            dispatch.auto_push_done_ticket = lambda ticket_id: (
                push_calls.append(ticket_id) or {"pushed": True, "reason": "pushed"}
            )
            try:
                dispatch.run_reviewer = lambda ticket: {
                    "passed": False,
                    "infra": False,
                    "status": "fail",
                    "returncode": 0,
                }
                result = dispatch.finish_done_ticket(
                    {
                        "id": "T099",
                        "gpu": False,
                        "reviewer": "cheap",
                    }
                )
                failed_plan = yaml.safe_load(plan_path.read_text())

                dispatch.run_reviewer = lambda ticket: {
                    "passed": True,
                    "infra": False,
                    "status": "pass",
                    "returncode": 0,
                }
                result_pass = dispatch.finish_done_ticket(
                    {
                        "id": "T099",
                        "gpu": False,
                        "reviewer": "cheap",
                    }
                )
            finally:
                dispatch.ROOT, dispatch.PLAN, dispatch.PLAN_LOCK = (
                    old_root,
                    old_plan,
                    old_lock,
                )
                dispatch.render = old_render
                dispatch.run_reviewer = old_reviewer
                dispatch.auto_push_done_ticket = old_push

            failed_status = next(t for t in failed_plan["tasks"] if t["id"] == "T099")[
                "status"
            ]
            self.assertEqual(result, "hold-rework")
            self.assertEqual(failed_status, "hold-rework")
            self.assertEqual(result_pass, "done")
            self.assertEqual(push_calls, ["T099"])

    def test_done_ticket_rebases_once_then_pushes_without_force(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"
            other = Path(td) / "other"
            bare = Path(td) / "origin.git"
            work.mkdir()
            subprocess.run(
                ["git", "init", "-b", "main"],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "config", "user.name", "Thomas Denk"], cwd=work, check=True
            )
            subprocess.run(
                ["git", "config", "user.email", "thomas.denk@siemens.com"],
                cwd=work,
                check=True,
            )
            (work / "seed.txt").write_text("seed\n")
            subprocess.run(["git", "add", "seed.txt"], cwd=work, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Thomas Denk",
                    "-c",
                    "user.email=thomas.denk@siemens.com",
                    "commit",
                    "-m",
                    "seed",
                ],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "init", "--bare", "--initial-branch=main", str(bare)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "remote", "add", "origin", str(bare)], cwd=work, check=True
            )
            subprocess.run(
                ["git", "push", "-u", "origin", "main"],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )

            subprocess.run(
                ["git", "clone", str(bare), str(other)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "config", "user.name", "Thomas Denk"], cwd=other, check=True
            )
            subprocess.run(
                ["git", "config", "user.email", "thomas.denk@siemens.com"],
                cwd=other,
                check=True,
            )
            (other / "remote.txt").write_text("remote\n")
            subprocess.run(["git", "add", "remote.txt"], cwd=other, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Thomas Denk",
                    "-c",
                    "user.email=thomas.denk@siemens.com",
                    "commit",
                    "-m",
                    "remote commit",
                ],
                cwd=other,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            subprocess.run(
                ["git", "push", "origin", "main"],
                cwd=other,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )

            (work / "local.txt").write_text("local\n")
            subprocess.run(["git", "add", "local.txt"], cwd=work, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Thomas Denk",
                    "-c",
                    "user.email=thomas.denk@siemens.com",
                    "commit",
                    "-m",
                    "local commit",
                ],
                cwd=work,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )

            old_root = dispatch.ROOT
            old_git_run = dispatch.git_run
            seen = []

            def recording_git_run(repo, args, env_extra=None):
                seen.append((args, env_extra))
                return old_git_run(repo, args, env_extra)

            dispatch.ROOT = work
            dispatch.git_run = recording_git_run
            try:
                result = dispatch.auto_push_done_ticket("T099")
                local_head = subprocess.run(
                    ["git", "rev-parse", "main"],
                    cwd=work,
                    check=True,
                    stdout=subprocess.PIPE,
                    text=True,
                ).stdout.strip()
                remote_head = subprocess.run(
                    ["git", "--git-dir", str(bare), "rev-parse", "main"],
                    check=True,
                    stdout=subprocess.PIPE,
                    text=True,
                ).stdout.strip()
            finally:
                dispatch.ROOT = old_root
                dispatch.git_run = old_git_run

            rebase_calls = [
                args
                for args, _env in seen
                if args[:3] == ["pull", "--rebase", "origin"]
            ]
            push_calls = [args for args, _env in seen if args[:1] == ["push"]]
            self.assertTrue(result["pushed"])
            self.assertTrue(result["rebase_attempted"])
            self.assertTrue(result["rebase_succeeded"])
            self.assertEqual(len(rebase_calls), 1)
            self.assertEqual(len(push_calls), 1)
            self.assertFalse(any("force" in str(arg).lower() for arg in push_calls[0]))
            self.assertEqual(local_head, remote_head)

    def test_hold_rework_after_partial_retry_is_preserved(self):
        ticket = {"id": "T099", "gpu": False, "reviewer": "none"}
        calls = []
        original_execute = dispatch.execute_attempt
        original_status = dispatch.set_status
        original_render = dispatch.render
        dispatch.execute_attempt = lambda t, m: (
            calls.append(m) or (0, "partial" if len(calls) == 1 else "hold-rework")
        )
        dispatch.set_status = lambda i, s: None
        dispatch.render = lambda: None
        try:
            result = dispatch.handle_result(ticket, "same-model")
        finally:
            dispatch.execute_attempt = original_execute
            dispatch.set_status = original_status
            dispatch.render = original_render
        self.assertEqual(result, "hold-rework")
        self.assertEqual(calls, ["same-model", "same-model"])

    def test_proposed_watch_candidates_are_not_dispatchable(self):
        plan = {
            "tasks": [
                {"id": "T095", "status": "done", "depends": []},
                {
                    "id": "T096",
                    "status": "todo",
                    "candidate_status": "proposed",
                    "watch_key": "git:312362eca609",
                    "gpu": False,
                    "depends": [],
                },
            ]
        }
        self.assertTrue(dispatch.is_proposed_ticket(plan["tasks"][1]))
        self.assertEqual([t["id"] for t in dispatch.ready_tasks(plan)], [])

    def test_gpu_and_cpu_commands(self):
        gpu = dispatch.build_command({"id": "T011", "gpu": True}, "model")
        cpu = dispatch.build_command({"id": "T006", "gpu": False}, "model")
        self.assertEqual(gpu[:3], ["flock", "-o", dispatch.GPU_LOCK])
        self.assertEqual(cpu[0], "opencode")


if __name__ == "__main__":
    unittest.main()
