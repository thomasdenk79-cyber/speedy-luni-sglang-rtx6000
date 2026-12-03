import importlib.util
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "patch_watch", ROOT / "tools" / "patch_watch.py"
)
patch_watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(patch_watch)


class PatchWatchTests(unittest.TestCase):
    def test_due_every_two_days(self):
        state = {"next_due": "2026-12-05"}
        self.assertTrue(patch_watch.due(state, date(2026, 12, 5)))
        self.assertFalse(patch_watch.due(state, date(2026, 12, 4)))

    def test_unique_candidates(self):
        items = [
            {"key": "pr:a/b#1", "title": "one"},
            {"key": "pr:a/b#1", "title": "duplicate"},
            {"key": "pr:a/b#2", "title": "two"},
        ]
        self.assertEqual(
            [item["key"] for item in patch_watch.unique_candidates(items)],
            ["pr:a/b#1", "pr:a/b#2"],
        )

    def test_append_proposed_ticket_is_todo_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "plan.yaml"
            plan_path.write_text(
                yaml.safe_dump(
                    {"tasks": [{"id": "T095", "title": "existing", "status": "work"}]},
                    sort_keys=False,
                )
            )
            candidate = {
                "key": "pr:sgl-project/sglang#54021",
                "title": "SGLang PR 54021",
                "source": "W2 GitHub PR",
                "url": "https://github.com/sgl-project/sglang/pull/54021",
                "family": "qsa-attention",
                "risk": "med",
            }
            ticket = patch_watch.make_ticket(candidate, "T096", date(2026, 12, 3))

            added = patch_watch.append_tickets(plan_path, [ticket])
            self.assertEqual([item["id"] for item in added], ["T096"])
            plan = yaml.safe_load(plan_path.read_text())
            proposal = next(item for item in plan["tasks"] if item["id"] == "T096")
            self.assertEqual(proposal["status"], "todo")
            self.assertEqual(proposal["candidate_status"], "proposed")
            self.assertEqual(proposal["watch_key"], candidate["key"])

            repeated = patch_watch.make_ticket(candidate, "T097", date(2026, 12, 5))
            self.assertEqual(patch_watch.append_tickets(plan_path, [repeated]), [])

    def test_candidate_seen_matches_report_url_and_partial_sha(self):
        seen = {
            "pr:sgl-project/sglang#54021",
            "git:ddc097ae7517d800169a6c8bef78d413720ae80a",
        }
        self.assertTrue(
            patch_watch.candidate_seen(
                {
                    "key": "pr:sgl-project/sglang#54021",
                    "url": "https://github.com/sgl-project/sglang/pull/54021",
                },
                seen,
            )
        )
        self.assertTrue(
            patch_watch.candidate_seen(
                {
                    "key": "git:ddc097ae7517d800169a6c8bef78d413720ae80a",
                    "sha": "ddc097ae7517d800169a6c8bef78d413720ae80a",
                },
                seen,
            )
        )

    def test_make_ticket_never_sets_gpu_or_dispatch_status(self):
        candidate = {
            "key": "repo:example/sm120",
            "title": "SM120 example",
            "source": "W3 internet repository search",
            "url": "https://github.com/example/sm120",
            "family": "moe-kernels",
            "risk": "med",
        }
        ticket = patch_watch.make_ticket(candidate, "T096", date(2026, 12, 3))
        self.assertFalse(ticket["gpu"])
        self.assertEqual(ticket["status"], "todo")
        self.assertEqual(ticket["candidate_status"], "proposed")

    def test_report_table_has_readonly_and_no_gpu_claim(self):
        report = patch_watch.report_table(
            "Patch Watch 2026-12-03", [], date(2026, 12, 3)
        )
        self.assertIn("Read-only discovery", report)
        self.assertIn("no new item", report)

    def test_timer_cadence_is_48_hours_and_service_is_cpu_only(self):
        timer = (ROOT / "systemd" / "speedy-patch-watch.timer").read_text()
        service = (ROOT / "systemd" / "speedy-patch-watch.service").read_text()
        self.assertIn("OnUnitActiveSec=48h", timer)
        self.assertIn("TimeoutStartSec=30min", service)
        self.assertIn("patch_watch.py run --apply", service)
        self.assertNotIn("gpu.lock", service)
        self.assertNotIn("speedy-8001", service)

    def test_w3_ticket_references_internet_report(self):
        candidate = {
            "key": "repo:example/sm120",
            "title": "SM120 example",
            "source": "W3 internet repository search",
            "url": "https://github.com/example/sm120",
            "family": "other",
            "risk": "med",
        }
        ticket = patch_watch.make_ticket(candidate, "T121", date(2026, 12, 3))
        self.assertIn("2026-12-03-internet.md", ticket["outputs"][0])
        self.assertIn("2026-12-03-internet.md", ticket["steps"][0])


if __name__ == "__main__":
    unittest.main()
