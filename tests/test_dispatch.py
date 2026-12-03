import importlib.util
import os
import subprocess
import tempfile
import threading
import shlex
import unittest
from datetime import datetime, timedelta, timezone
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
        original_reviewer = dispatch.run_reviewer
        original_status = dispatch.set_status
        original_render = dispatch.render
        original_clear = dispatch.clear_ticket_retry
        original_reset = dispatch.reset_infra_state
        original_push = dispatch.git_push_done_ticket

        def execute(_ticket, model):
            calls.append(model)
            report = dispatch.report_path("T099")
            report.parent.mkdir(parents=True, exist_ok=True)
            status = "PARTIAL" if len(calls) == 1 else "DONE"
            report.write_text(f"TASK: T099  STATUS: {status}\n", encoding="utf-8")
            return 0, status.lower()

        dispatch.execute_attempt = execute
        dispatch.run_reviewer = lambda t: {"reviewed": True, "returncode": 0,
                                           "status": "approved", "written": True}
        dispatch.set_status = lambda i, s: None
        dispatch.render = lambda: None
        dispatch.clear_ticket_retry = lambda i: None
        dispatch.reset_infra_state = lambda *args, **kwargs: None
        dispatch.git_push_done_ticket = lambda i: {"pushed": True}
        with tempfile.TemporaryDirectory() as td:
            old_root = dispatch.ROOT
            dispatch.ROOT = Path(td)
            try:
                dispatch.handle_result(ticket, "same-model")
            finally:
                dispatch.ROOT = old_root
                dispatch.execute_attempt = original
                dispatch.run_reviewer = original_reviewer
                dispatch.set_status = original_status
                dispatch.render = original_render
                dispatch.clear_ticket_retry = original_clear
                dispatch.reset_infra_state = original_reset
                dispatch.git_push_done_ticket = original_push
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

    def test_fake_opencode_jsonl_503_via_subprocess(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            fake = td / "opencode"
            fake.write_text("#!/bin/sh\nprintf '%s\\n' '{\"error\":\"HTTP 503 Service Unavailable\"}'\nexit 1\n")
            fake.chmod(0o755)
            env = dict(os.environ)
            env["PATH"] = str(td) + os.pathsep + env.get("PATH", "")
            proc = subprocess.run(["opencode", "run", "--model", "test", "--format", "json", "x"],
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertTrue(dispatch.is_infra_failure(proc.stdout, proc.returncode,
                                                       report_written=False))

    def test_gpu_and_cpu_commands(self):
        gpu = dispatch.build_command({"id": "T011", "gpu": True}, "model")
        cpu = dispatch.build_command({"id": "T006", "gpu": False}, "model")
        self.assertEqual(gpu[:3], ["flock", "-o", dispatch.GPU_LOCK])
        self.assertEqual(cpu[0], "opencode")

    def test_dry_run_command_includes_ticket_worktree_and_no_shared_root(self):
        old_root = dispatch.WORKTREES_ROOT
        with tempfile.TemporaryDirectory() as td:
            dispatch.WORKTREES_ROOT = Path(td)
            try:
                command = dispatch.build_command(
                    {"id": "T099", "gpu": False}, "model", dry_run=True)
            finally:
                dispatch.WORKTREES_ROOT = old_root
        rendered = " ".join(command)
        self.assertIn("/tkt-T099", rendered)
        self.assertIn("Do not edit tasks/plan.yaml", rendered)
        self.assertNotIn("Working directory: " + str(dispatch.ROOT), rendered)

    def test_ticket_worktree_created_and_reused_in_temp_repo(self):
        def git(cwd, *args):
            return subprocess.run(["git", *args], cwd=cwd,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, check=False)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            repo = td / "repo"
            worktrees = td / "worktrees"
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
            git(repo, "config", "user.name", "Thomas Denk")
            git(repo, "config", "user.email", "thomas.denk@siemens.com")
            (repo / "notes.txt").write_text("base\n")
            git(repo, "add", "--", "notes.txt")
            git(repo, "commit", "-q", "-m", "base")
            git(repo, "remote", "add", "origin", str(td / "origin.git"))

            bare = td / "origin.git"
            subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
            git(repo, "push", "-q", "-u", "origin", "main")

            old_root, old_worktrees = dispatch.ROOT, dispatch.WORKTREES_ROOT
            dispatch.ROOT = repo
            dispatch.WORKTREES_ROOT = worktrees
            try:
                first = dispatch.ensure_ticket_worktree({"id": "T099"}, repo=repo)
                second = dispatch.ensure_ticket_worktree({"id": "T099"}, repo=repo)
                branch = git(worktrees / "tkt-T099", "symbolic-ref", "--short", "HEAD")
                self.assertTrue(first["created"])
                self.assertFalse(second["created"])
                self.assertEqual(branch.stdout.strip(), "tkt/T099")
            finally:
                dispatch.ROOT, dispatch.WORKTREES_ROOT = old_root, old_worktrees

    def test_foreign_staged_deletion_is_not_in_ticket_commit(self):
        def git(cwd, *args):
            run_env = dict(os.environ)
            run_env.pop("GIT_INDEX_FILE", None)
            return subprocess.run(["git", *args], cwd=cwd, env=run_env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, check=False)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            main = td / "main"
            main.mkdir()
            git(main, "init", "-q", "-b", "main")
            git(main, "config", "user.name", "Thomas Denk")
            git(main, "config", "user.email", "thomas.denk@siemens.com")
            (main / "foreign.txt").write_text("foreign\n")
            git(main, "add", "--", "foreign.txt")
            git(main, "commit", "-q", "-m", "base")

            git(main, "worktree", "add", "-q", "-b", "tkt/T099", str(td / "wt-T099"), "main")
            wt = td / "wt-T099"
            (wt / "ticket.txt").write_text("ticket\n")
            git(wt, "add", "--", "ticket.txt")
            git(wt, "-c", "user.name=Thomas Denk", "-c", "user.email=thomas.denk@siemens.com",
                "commit", "-q", "-m", "T099 ticket")

            (main / "foreign.txt").unlink()
            git(main, "add", "--", "foreign.txt")
            staged = git(main, "diff", "--cached", "--name-status")
            self.assertIn("D\tforeign.txt", staged.stdout)

            merge_tree = git(main, "merge-tree", "--write-tree", "main", "tkt/T099")
            self.assertEqual(merge_tree.returncode, 0)
            result_tree = merge_tree.stdout.splitlines()[0].strip()
            commit = git(main, "-c", "user.name=Thomas Denk",
                         "-c", "user.email=thomas.denk@siemens.com",
                         "commit-tree", result_tree,
                         "-p", git(main, "rev-parse", "main").stdout.strip(),
                         "-p", git(main, "rev-parse", "tkt/T099").stdout.strip())
            self.assertEqual(commit.returncode, 0)
            ticket_delta = git(main, "diff-tree", "--no-commit-id", "--name-status", "-r",
                               git(main, "rev-parse", "tkt/T099").stdout.strip(),
                               commit.stdout.strip())
            self.assertNotIn("foreign.txt", ticket_delta.stdout)

    def test_foreign_staged_deletion_survives_done_merge_without_ticket_delta(self):
        def git(cwd, *args):
            run_env = dict(os.environ)
            run_env.pop("GIT_INDEX_FILE", None)
            return subprocess.run(["git", *args], cwd=cwd, env=run_env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, check=False)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            repo = td / "repo"
            worktrees = td / "worktrees"
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
            git(repo, "config", "user.name", "Thomas Denk")
            git(repo, "config", "user.email", "thomas.denk@siemens.com")
            (repo / "foreign.txt").write_text("foreign\n")
            git(repo, "add", "--", "foreign.txt")
            git(repo, "commit", "-q", "-m", "base")

            bare = td / "origin.git"
            subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
            git(repo, "remote", "add", "origin", str(bare))
            git(repo, "push", "-q", "-u", "origin", "main")

            worktrees.mkdir()
            git(repo, "worktree", "add", "-q", "-b", "tkt/T099", str(worktrees / "tkt-T099"), "main")
            wt = worktrees / "tkt-T099"
            (wt / "ticket.txt").write_text("ticket\n")
            git(wt, "add", "--", "ticket.txt")
            git(wt, "-c", "user.name=Thomas Denk", "-c", "user.email=thomas.denk@siemens.com",
                "commit", "-q", "-m", "T099 ticket")

            (repo / "foreign.txt").unlink()
            git(repo, "add", "--", "foreign.txt")

            tasks_dir = repo / "tasks"
            tasks_dir.mkdir()
            plan_path = tasks_dir / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({"tasks": [{
                "id": "T099", "status": "done", "depends": [], "reviewer": "none"
            }]} , sort_keys=False), encoding="utf-8")

            old_root = dispatch.ROOT
            old_plan = dispatch.PLAN
            old_lock = dispatch.PLAN_LOCK
            old_worktrees = dispatch.WORKTREES_ROOT
            dispatch.ROOT = repo
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = tasks_dir / ".plan.lock"
            dispatch.WORKTREES_ROOT = worktrees
            try:
                result = dispatch.merge_ticket_done({"id": "T099"})
            finally:
                dispatch.ROOT = old_root
                dispatch.PLAN = old_plan
                dispatch.PLAN_LOCK = old_lock
                dispatch.WORKTREES_ROOT = old_worktrees

            self.assertTrue(result["merged"])
            self.assertFalse((worktrees / "tkt-T099").exists())
            branch = git(repo, "show-ref", "--verify", "refs/heads/tkt/T099")
            self.assertEqual(branch.returncode, 0)
            staged = git(repo, "diff", "--cached", "--name-status")
            self.assertIn("D\tforeign.txt", staged.stdout)
            head_delta = git(repo, "diff", "--name-status", "HEAD^1", "HEAD")
            self.assertIn("A\tticket.txt", head_delta.stdout)
            self.assertNotIn("foreign.txt", head_delta.stdout)

    def test_merge_conflict_marks_ticket_hold_rework_with_note(self):
        def git(cwd, *args):
            run_env = dict(os.environ)
            run_env.pop("GIT_INDEX_FILE", None)
            return subprocess.run(["git", *args], cwd=cwd, env=run_env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, check=False)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            repo = td / "repo"
            worktrees = td / "worktrees"
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
            git(repo, "config", "user.name", "Thomas Denk")
            git(repo, "config", "user.email", "thomas.denk@siemens.com")
            (repo / "same.txt").write_text("base\n")
            git(repo, "add", "--", "same.txt")
            git(repo, "commit", "-q", "-m", "base")
            worktrees.mkdir()
            git(repo, "worktree", "add", "-q", "-b", "tkt/T099", str(worktrees / "tkt-T099"), "main")
            wt = worktrees / "tkt-T099"
            (repo / "same.txt").write_text("main\n")
            git(repo, "add", "--", "same.txt")
            git(repo, "commit", "-q", "-m", "main change")
            (wt / "same.txt").write_text("ticket\n")
            git(wt, "add", "--", "same.txt")
            git(wt, "-c", "user.name=Thomas Denk", "-c", "user.email=thomas.denk@siemens.com",
                "commit", "-q", "-m", "ticket change")

            tasks_dir = repo / "tasks"
            tasks_dir.mkdir()
            plan_path = tasks_dir / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({"tasks": [{
                "id": "T099", "status": "done", "depends": [], "reviewer": "none"
            }]} , sort_keys=False), encoding="utf-8")

            old_root = dispatch.ROOT
            old_plan = dispatch.PLAN
            old_lock = dispatch.PLAN_LOCK
            old_worktrees = dispatch.WORKTREES_ROOT
            dispatch.ROOT = repo
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = tasks_dir / ".plan.lock"
            dispatch.WORKTREES_ROOT = worktrees
            try:
                result = dispatch.merge_ticket_done({"id": "T099"})
            finally:
                dispatch.ROOT = old_root
                dispatch.PLAN = old_plan
                dispatch.PLAN_LOCK = old_lock
                dispatch.WORKTREES_ROOT = old_worktrees

            self.assertFalse(result["merged"])
            self.assertEqual(result["reason"], "merge-conflict")
            plan = yaml.safe_load(plan_path.read_text())
            ticket = next(item for item in plan["tasks"] if item["id"] == "T099")
            self.assertEqual(ticket["status"], "hold-rework")
            self.assertEqual(ticket["note"], "merge-conflict")
            branch = git(repo, "show-ref", "--verify", "refs/heads/tkt/T099")
            self.assertEqual(branch.returncode, 0)
            self.assertTrue((worktrees / "tkt-T099").exists())

    def test_missing_worktree_is_hold_rework_not_merged(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            repo = td / "repo"
            worktrees = td / "worktrees"
            repo.mkdir()

            subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Thomas Denk"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "thomas.denk@siemens.com"], check=True)
            (repo / "base.txt").write_text("base\n")
            subprocess.run(["git", "-C", str(repo), "add", "--", "base.txt"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "base"], check=True)

            tasks_dir = repo / "tasks"
            tasks_dir.mkdir()
            plan_path = tasks_dir / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({"tasks": [{
                "id": "T099", "status": "done", "depends": [], "reviewer": "none"
            }]} , sort_keys=False), encoding="utf-8")

            old_root = dispatch.ROOT
            old_plan = dispatch.PLAN
            old_lock = dispatch.PLAN_LOCK
            old_worktrees = dispatch.WORKTREES_ROOT
            dispatch.ROOT = repo
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = tasks_dir / ".plan.lock"
            dispatch.WORKTREES_ROOT = worktrees
            try:
                result = dispatch.merge_ticket_done({"id": "T099"})
            finally:
                dispatch.ROOT = old_root
                dispatch.PLAN = old_plan
                dispatch.PLAN_LOCK = old_lock
                dispatch.WORKTREES_ROOT = old_worktrees

            self.assertFalse(result["merged"])
            self.assertEqual(result["reason"], "worktree-missing")
            plan = yaml.safe_load(plan_path.read_text())
            ticket = next(item for item in plan["tasks"] if item["id"] == "T099")
            self.assertEqual(ticket["status"], "hold-rework")
            self.assertEqual(ticket["note"], "worktree-missing")

    def test_finish_done_preserves_specific_merge_reason(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            plan_path = td / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({"tasks": [{
                "id": "T099", "status": "work", "depends": [], "reviewer": "none"
            }]} , sort_keys=False), encoding="utf-8")

            old_plan, old_lock = dispatch.PLAN, dispatch.PLAN_LOCK
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = td / ".plan.lock"

            old_reviewer = dispatch.run_reviewer
            old_render = dispatch.render
            old_merge = dispatch.merge_ticket_done
            old_push = dispatch.git_push_done_ticket
            dispatch.run_reviewer = lambda _ticket: {
                "reviewed": True, "returncode": 0, "status": "none",
                "written": True, "infra": False
            }
            dispatch.render = lambda: None
            dispatch.merge_ticket_done = lambda _ticket: {
                "ticket": "T099", "merged": False,
                "reason": "merge-commit-failed", "error": "simulated"
            }
            dispatch.git_push_done_ticket = lambda _ticket_id: self.fail("merge failure must not push")
            try:
                result = dispatch.finish_done({"id": "T099", "gpu": False, "reviewer": "none"})
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK = old_plan, old_lock
                dispatch.run_reviewer = old_reviewer
                dispatch.render = old_render
                dispatch.merge_ticket_done = old_merge
                dispatch.git_push_done_ticket = old_push

            self.assertEqual(result, "hold-rework")
            plan = yaml.safe_load(plan_path.read_text())
            ticket = next(item for item in plan["tasks"] if item["id"] == "T099")
            self.assertEqual(ticket["status"], "hold-rework")
            self.assertEqual(ticket["note"], "merge-commit-failed")

    def test_missing_or_unchanged_report_is_not_task_failure(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            old_root = dispatch.ROOT
            dispatch.ROOT = td
            try:
                snapshot = dispatch.report_snapshot("T099")
                self.assertFalse(dispatch.report_written_since("T099", snapshot))
                report = td / "tasks" / "reports" / "task_099.md"
                report.parent.mkdir(parents=True)
                report.write_text("TASK: T099  STATUS: BLOCKED\n")
                new_snapshot = dispatch.report_snapshot("T099")
                self.assertTrue(dispatch.report_written_since("T099", snapshot))
                self.assertFalse(dispatch.report_written_since("T099", new_snapshot))
            finally:
                dispatch.ROOT = old_root

    def test_wrong_ticket_report_and_touch_only_are_not_written_changes(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            old_root = dispatch.ROOT
            dispatch.ROOT = td
            try:
                snapshot = dispatch.report_snapshot("T099")
                report = td / "tasks" / "reports" / "task_099.md"
                report.parent.mkdir(parents=True)
                report.write_text("TASK: T098  STATUS: BLOCKED\n", encoding="utf-8")
                self.assertFalse(dispatch.report_written_since("T099", snapshot))

                report.write_text("TASK: T099  STATUS: BLOCKED\n", encoding="utf-8")
                first = dispatch.report_snapshot("T099")
                report.touch()
                self.assertFalse(dispatch.report_written_since("T099", first))
            finally:
                dispatch.ROOT = old_root

    def test_split_line_report_status_and_review_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            old_root = dispatch.ROOT
            dispatch.ROOT = td
            try:
                report = td / "tasks" / "reports" / "task_099.md"
                report.parent.mkdir(parents=True)
                report.write_text("TASK:\nT099 STATUS: DONE\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_task_report_status("T099"), "none")

                review = td / "tasks" / "reports" / "task_099.review.md"
                review.write_text("TASK: T099\nREVIEW: PASS\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "none")
                review.write_text("STATUS:\nPASS\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "none")
            finally:
                dispatch.ROOT = old_root

    def test_wrong_ticket_status_only_review_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            old_root = dispatch.ROOT
            dispatch.ROOT = td
            try:
                review = td / "tasks" / "reports" / "task_099.review.md"
                review.parent.mkdir(parents=True)
                review.write_text("TASK: T098\nSTATUS: APPROVED\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "none")
                review.write_text("STATUS: APPROVED\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "approved")
            finally:
                dispatch.ROOT = old_root

    def test_malformed_status_suffixes_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            old_root = dispatch.ROOT
            dispatch.ROOT = td
            try:
                report = td / "tasks" / "reports" / "task_099.md"
                report.parent.mkdir(parents=True)
                report.write_text("TASK: T099  STATUS: DONEgarbage\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_task_report_status("T099"), "none")
                report.write_text("TASK: T099  STATUS: DONE\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_task_report_status("T099"), "done")

                review = td / "tasks" / "reports" / "task_099.review.md"
                review.write_text("TASK: T098  REVIEW: PASS\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "none")
                review.write_text("TASK: T099  REVIEW: PASSED\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "none")
                review.write_text("TASK: T099  REVIEW: PASS\n", encoding="utf-8")
                self.assertEqual(dispatch.valid_reviewer_status("T099"), "pass")
            finally:
                dispatch.ROOT = old_root

    def test_unknown_reviewer_status_is_fail_closed(self):
        ticket = {"id": "T099", "gpu": False, "reviewer": "cheap"}
        old_reviewer = dispatch.run_reviewer
        old_set_status = dispatch.set_status
        old_render = dispatch.render
        old_push = dispatch.git_push_done_ticket
        dispatch.run_reviewer = lambda _ticket: {"reviewed": True, "returncode": 0,
                                                  "status": "none", "written": True}
        dispatch.set_status = lambda _ticket_id, _status: None
        dispatch.render = lambda: None
        dispatch.git_push_done_ticket = lambda _ticket_id: self.fail("unknown review must not push")
        try:
            result = dispatch.finish_done(ticket)
            self.assertEqual(result, "hold-rework")
        finally:
            dispatch.run_reviewer = old_reviewer
            dispatch.set_status = old_set_status
            dispatch.render = old_render
            dispatch.git_push_done_ticket = old_push

    def test_retry_model_wins_over_direct_run_override(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            plan_path = td / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({
                "tasks": [{"id": "T099", "status": "todo", "depends": [],
                           "_retry_model": "same-model", "_retry_phase": "execute",
                           "_retry_at": "2099-01-01T00:00:00Z"}],
            }, sort_keys=False))
            old_plan, old_lock = dispatch.PLAN, dispatch.PLAN_LOCK
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = td / ".plan.lock"
            old_handle = dispatch.handle_result
            old_render = dispatch.render
            dispatch.render = lambda: None
            dispatch.handle_result = lambda ticket, model: model
            try:
                model = dispatch.run_claimed_ticket({"id": "T099", "model": "ticket-model"},
                                                    model_override="caller-model")
                self.assertEqual(model, "same-model")
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK = old_plan, old_lock
                dispatch.handle_result = old_handle
                dispatch.render = old_render

    def test_infra_classification_503_and_no_report(self):
        self.assertTrue(dispatch.is_infra_failure('{"error":"HTTP 503"}', 1, report_written=False))
        self.assertTrue(dispatch.is_infra_failure('fetch failed ECONNRESET', 1, report_written=False))
        self.assertTrue(dispatch.is_infra_failure('getaddrinfo ENOTFOUND provider.invalid', 1, report_written=False))
        self.assertTrue(dispatch.is_infra_failure('429 Too Many Requests', 1, report_written=False))
        self.assertFalse(dispatch.is_infra_failure('{"error":"HTTP 503"}', 1, report_written=True))
        self.assertFalse(dispatch.is_infra_failure('ordinary task failed', 1, report_written=True))

    def test_backoff_sequence_and_20_minute_tail(self):
        expected = [60, 120, 300, 600, 1200]
        self.assertEqual([dispatch.infra_backoff_seconds(i) for i in range(1, 6)], expected)
        self.assertEqual(dispatch.infra_backoff_seconds(6), 1200)

    def test_ready_tasks_honors_retry_at_and_infra_pause(self):
        now = datetime.now(timezone.utc)
        retry_later = now + timedelta(minutes=5)
        plan = {"tasks": [{"id": "T099", "status": "todo", "depends": [],
                           "_retry_at": dispatch.utc_timestamp(retry_later)}],
                "_infra_state": {"paused": False, "failures": 1}}
        self.assertEqual(dispatch.ready_tasks(plan), [])
        plan["tasks"][0]["_retry_at"] = dispatch.utc_timestamp(now - timedelta(minutes=1))
        self.assertEqual([t["id"] for t in dispatch.ready_tasks(plan)], ["T099"])
        plan["_infra_state"]["paused"] = True
        self.assertEqual(dispatch.ready_tasks(plan), [])

    def test_simulated_503_keeps_ticket_todo_and_schedules_retry(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            plan_path = td / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({
                "tasks": [{"id": "T099", "status": "work", "depends": []}],
                "_infra_state": {"paused": False, "failures": 0, "started_at": None,
                                 "last_at": None},
            }, sort_keys=False))
            report = td / "tasks" / "reports" / "task_099.md"
            report.parent.mkdir(parents=True)
            old_plan, old_lock, old_root = dispatch.PLAN, dispatch.PLAN_LOCK, dispatch.ROOT
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = td / "tasks" / ".plan.lock"
            dispatch.ROOT = td
            old_execute = dispatch.execute_attempt
            old_render = dispatch.render
            dispatch.execute_attempt = lambda _t, _m: (1, "none")
            dispatch.render = lambda: None
            globals()["dispatch"]._last_attempt_output = {"T099": '{"error":"HTTP 503"}'}
            globals()["dispatch"]._last_attempt_returncode = {"T099": 1}
            try:
                ticket = {"id": "T099", "gpu": False}
                result = dispatch.handle_result(ticket, "same-model")
                plan = yaml.safe_load(plan_path.read_text())
                state = plan["_infra_state"]
                self.assertEqual(result, "infra")
                self.assertEqual(plan["tasks"][0]["status"], "todo")
                self.assertEqual(state["failures"], 1)
                self.assertIn("_retry_at", plan["tasks"][0])
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK, dispatch.ROOT = old_plan, old_lock, old_root
                dispatch.execute_attempt = old_execute
                dispatch.render = old_render

    def test_infra_retry_keeps_same_model_and_phase(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            plan_path = td / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({
                "tasks": [{"id": "T099", "status": "todo", "depends": []}],
                "_infra_state": {"paused": False, "failures": 0,
                                 "started_at": None, "last_at": None},
            }, sort_keys=False))
            old_plan, old_lock = dispatch.PLAN, dispatch.PLAN_LOCK
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = td / ".plan.lock"
            try:
                dispatch.schedule_infra_retry("T099", model="same-model",
                                              phase="execute", log_event=False)
                plan = yaml.safe_load(plan_path.read_text())
                ticket = plan["tasks"][0]
                self.assertEqual(ticket["_retry_model"], "same-model")
                self.assertEqual(ticket["_retry_phase"], "execute")
                self.assertIn("_retry_at", ticket)
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK = old_plan, old_lock

    def test_loop_pause_after_two_hours_is_logged_in_plan(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            plan_path = td / "plan.yaml"
            plan_path.write_text(yaml.safe_dump({
                "tasks": [{"id": "T099", "status": "todo", "depends": []}],
                "_infra_state": {"paused": False, "failures": 1,
                                 "started_at": "2026-12-03T10:00:00Z",
                                 "last_at": "2026-12-03T10:30:00Z"},
            }, sort_keys=False))
            old_plan, old_lock, old_root = dispatch.PLAN, dispatch.PLAN_LOCK, dispatch.ROOT
            dispatch.PLAN = plan_path
            dispatch.PLAN_LOCK = td / ".plan.lock"
            dispatch.ROOT = td
            try:
                result = dispatch.schedule_infra_retry(
                    "T099", now="2026-12-03T12:00:00Z", log_event=False)
                plan = yaml.safe_load(plan_path.read_text())
                self.assertTrue(result["paused"])
                self.assertTrue(plan["_infra_state"]["paused"])
                self.assertTrue(dispatch.infra_loop_paused(plan))
            finally:
                dispatch.PLAN, dispatch.PLAN_LOCK, dispatch.ROOT = old_plan, old_lock, old_root

    def test_reviewer_infra_is_retry_not_done_push(self):
        ticket = {"id": "T099", "gpu": False, "reviewer": "cheap"}
        old_reviewer = dispatch.run_reviewer
        old_schedule = dispatch.schedule_infra_retry
        old_set_status = dispatch.set_status
        old_render = dispatch.render
        old_push = dispatch.git_push_done_ticket
        dispatch.run_reviewer = lambda _ticket: {"reviewed": True, "returncode": 1,
                                                  "status": "none", "written": False,
                                                  "infra": True, "model": "cheap-model"}
        scheduled = []
        dispatch.schedule_infra_retry = lambda ticket_id, **kwargs: scheduled.append((ticket_id, kwargs))
        dispatch.set_status = lambda _ticket_id, _status: None
        dispatch.render = lambda: None
        dispatch.git_push_done_ticket = lambda _ticket_id: self.fail("push must not follow reviewer infra")
        try:
            result = dispatch.finish_done(ticket)
            self.assertEqual(result, "infra")
            self.assertEqual(scheduled, [("T099", {"model": "cheap-model", "phase": "review"})])
        finally:
            dispatch.run_reviewer = old_reviewer
            dispatch.schedule_infra_retry = old_schedule
            dispatch.set_status = old_set_status
            dispatch.render = old_render
            dispatch.git_push_done_ticket = old_push

    def test_reviewer_failure_prevents_done_push(self):
        ticket = {"id": "T099", "gpu": False, "reviewer": "cheap"}
        old_reviewer = dispatch.run_reviewer
        old_set_status = dispatch.set_status
        old_render = dispatch.render
        old_push = dispatch.git_push_done_ticket
        dispatch.run_reviewer = lambda _ticket: {"reviewed": True, "returncode": 0,
                                                  "status": "fail", "written": True}
        dispatch.set_status = lambda _ticket_id, _status: None
        dispatch.render = lambda: None
        dispatch.git_push_done_ticket = lambda _ticket_id: self.fail("push must not follow failed review")
        try:
            result = dispatch.finish_done(ticket)
            self.assertEqual(result, "hold-rework")
        finally:
            dispatch.run_reviewer = old_reviewer
            dispatch.set_status = old_set_status
            dispatch.render = old_render
            dispatch.git_push_done_ticket = old_push

    def test_auto_push_done_ticket_to_local_bare_origin(self):
        def git(cwd, *args, env=None):
            run_env = dict(os.environ if env is None else env)
            run_env.pop("GIT_INDEX_FILE", None)
            return subprocess.run(["git", *args], cwd=cwd, env=run_env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, check=False)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bare = td / "origin.git"
            bare.mkdir()
            subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)

            repo = td / "repo"
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
            git(repo, "config", "user.name", "Thomas Denk")
            git(repo, "config", "user.email", "thomas.denk@siemens.com")
            git(repo, "remote", "add", "origin", str(bare))
            (repo / "notes.txt").write_text("base\n")
            git(repo, "add", "--", "notes.txt")
            git(repo, "commit", "-q", "-m", "base")
            git(repo, "push", "-q", "-u", "origin", "main")

            (repo / "ticket.txt").write_text("done\n")
            git(repo, "add", "--", "ticket.txt")
            git(repo, "commit", "-q", "-m", "T099 done")

            result = dispatch.git_push_done_ticket("T099", repo=repo,
                                                   now="2026-12-03T12:00:00Z")
            self.assertTrue(result["pushed"])
            remote_main = git(repo, "rev-parse", "origin/main")
            self.assertEqual(remote_main.stdout.strip(), git(repo, "rev-parse", "main").stdout.strip())

    def test_push_failure_does_not_remain_done(self):
        ticket = {"id": "T099", "gpu": False, "reviewer": "none"}
        old_reviewer = dispatch.run_reviewer
        old_set_status = dispatch.set_status
        old_render = dispatch.render
        old_push = dispatch.git_push_done_ticket
        dispatch.run_reviewer = lambda _ticket: {"reviewed": True, "returncode": 0,
                                                  "status": "none", "written": True}
        dispatch.set_status = lambda _ticket_id, _status: None
        dispatch.render = lambda: None
        dispatch.git_push_done_ticket = lambda _ticket_id: {"pushed": False,
                                                              "reason": "push_failed",
                                                              "error": "simulated failure"}
        try:
            result = dispatch.finish_done(ticket)
            self.assertEqual(result, "hold-rework")
        finally:
            dispatch.run_reviewer = old_reviewer
            dispatch.set_status = old_set_status
            dispatch.render = old_render
            dispatch.git_push_done_ticket = old_push

    def test_non_fast_forward_pull_rebase_once_then_retry(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bare = td / "origin.git"
            subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(bare)], check=True)

            seed = td / "seed"
            subprocess.run(["git", "init", "-q", "-b", "main", str(seed)], check=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.name", "Thomas Denk"], check=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.email", "thomas.denk@siemens.com"], check=True)
            (seed / "base.txt").write_text("base\n")
            subprocess.run(["git", "-C", str(seed), "add", "--", "base.txt"], check=True)
            subprocess.run(["git", "-C", str(seed), "commit", "-q", "-m", "base"], check=True)
            subprocess.run(["git", "-C", str(seed), "remote", "add", "origin", str(bare)], check=True)
            subprocess.run(["git", "-C", str(seed), "push", "-q", "-u", "origin", "main"], check=True)

            repo = td / "repo"
            subprocess.run(["git", "clone", "-q", str(bare), str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Thomas Denk"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "thomas.denk@siemens.com"], check=True)

            (repo / "local.txt").write_text("local\n")
            subprocess.run(["git", "-C", str(repo), "add", "--", "local.txt"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "local ticket"], check=True)

            peer = td / "peer"
            subprocess.run(["git", "clone", "-q", str(bare), str(peer)], check=True)
            subprocess.run(["git", "-C", str(peer), "config", "user.name", "Thomas Denk"], check=True)
            subprocess.run(["git", "-C", str(peer), "config", "user.email", "thomas.denk@siemens.com"], check=True)
            (peer / "peer.txt").write_text("peer\n")
            subprocess.run(["git", "-C", str(peer), "add", "--", "peer.txt"], check=True)
            subprocess.run(["git", "-C", str(peer), "commit", "-q", "-m", "peer commit"], check=True)
            subprocess.run(["git", "-C", str(peer), "push", "-q", "origin", "main"], check=True)

            result = dispatch.git_push_done_ticket("T099", repo=repo,
                                                   now="2026-12-03T12:00:00Z")
            self.assertTrue(result["rebase_attempted"])
            self.assertTrue(result["pushed"])


if __name__ == "__main__":
    unittest.main()
