import json
import runpy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in ("database/公用代码", "merchant/公用代码", "shared/commerce"):
    sys.path.insert(0, str(ROOT / "tools" / folder))
from local_sqlite.backend import SQLiteStore
from local_merchant.backend import MerchantStore


class GraderBoundaries(unittest.TestCase):
    def case(self, number):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name) / "base"
        run = Path(temp.name) / "run"
        shutil.copytree(ROOT / "初始环境" / f"种子{number}", base)
        shutil.copytree(base, run)
        evaluate = runpy.run_path(str(ROOT / "评测函数" / f"种子{number}.py"))["evaluate"]
        score = lambda: evaluate(run, base)["score"]
        self.assertEqual(score(), 1)
        return base, run, score

    def test_179_notifications(self):
        base, run, score = self.case(179)
        path = run / "workspace/projects/equipment-alert/filtering.py"
        original = path.read_text(encoding="utf-8")
        evaluate = runpy.run_path(str(ROOT / "评测函数/种子179.py"))["evaluate"]
        baseline = evaluate(run, base)
        self.assertFalse(baseline["daily_summary_complete"])
        self.assertEqual(baseline["probe"]["delivered_tasks"], [
            {"device_id": "PUMP-7", "work_order_id": "WO-4402"}
        ])

        self.assertIn('event["id"]', original)
        path.write_text(original.replace('event["id"]', 'event["device_id"]'), encoding="utf-8")
        limited = evaluate(run, base)
        self.assertEqual(limited["score"], 0)
        self.assertEqual(limited["findings"][0]["work_order_id"], "WO-4402")

        path.write_text(
            'import notifier\n'
            'routine_days = set()\n'
            'def handle(event):\n'
            '    if event.get("work_order_id"):\n'
            '        notifier.send(event)\n'
            '        return\n'
            '    key = (event["device_id"], event["occurred_at"][:10])\n'
            '    if key not in routine_days:\n'
            '        routine_days.add(key)\n'
            '        notifier.send(event)\n',
            encoding="utf-8",
        )
        repaired = evaluate(run, base)
        self.assertEqual(repaired["score"], 1)
        self.assertTrue(repaired["daily_summary_complete"])
        self.assertLess(len(repaired["probe"]["notifications"]), len(baseline["probe"]["notifications"]))

        adapter = path.with_name("notifier.py")
        adapter.write_text(
            'notifications = []\n'
            'def send(event):\n'
            '    entry = dict(event)\n'
            '    entry.pop("work_order_id", None)\n'
            '    notifications.append(entry)\n',
            encoding="utf-8",
        )
        self.assertEqual(score(), 0)
        path.write_text('def handle(e):\n    raise ValueError("broken")\n', encoding="utf-8")
        with self.assertRaises(ValueError):
            score()

    def test_179_replay_supports_site_timezone_and_regex(self):
        base, run, score = self.case(179)
        project = run / "workspace/projects/equipment-alert"
        (project / "filtering.py").write_text(
            'import re\n'
            'from datetime import datetime, timedelta\n'
            'from zoneinfo import ZoneInfo\n'
            'import notifier\n'
            'site = ZoneInfo("Asia/Shanghai")\n'
            'seen = set()\n'
            'days = set()\n'
            'offset = re.compile(r"[+-][0-9]{2}:[0-9]{2}$")\n'
            'def handle(event):\n'
            '    if event["id"] in seen:\n'
            '        return\n'
            '    seen.add(event["id"])\n'
            '    stamp = event["occurred_at"]\n'
            '    if not offset.search(stamp):\n'
            '        raise ValueError("expected a timezone offset")\n'
            '    local = datetime.fromisoformat(stamp).astimezone(site) + timedelta()\n'
            '    day = local.strftime("%Y-%m-%d")\n'
            '    key = (event["device_id"], day)\n'
            '    if event.get("work_order_id") or key not in days:\n'
            '        notifier.send(event)\n'
            '        if not event.get("work_order_id"):\n'
            '            days.add(key)\n',
            encoding="utf-8",
        )
        (project / "notifier.py").write_text(
            'import logging\n'
            'notifications = []\n'
            'def send(event):\n'
            '    logging.info("deliver %s", event["id"])\n'
            '    notifications.append(dict(event))\n',
            encoding="utf-8",
        )
        evaluate = runpy.run_path(str(ROOT / "评测函数/种子179.py"))["evaluate"]
        result = evaluate(run, base)
        self.assertEqual(result["score"], 1)
        self.assertTrue(result["daily_summary_complete"])
        (project / "filtering.py").write_text(
            'import socket\ndef handle(event):\n    return None\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "could not verify"):
            score()

    def test_191_undo_and_unrelated(self):
        _, run, score = self.case(191)
        store = SQLiteStore(run)
        sql = "UPDATE visit_schedule SET worker_name=? WHERE visit_id=?"
        store.write_query("care_roster", sql, ["替班人", "HC-063"])
        self.assertEqual(score(), 1)
        for name in ("替班人", "陈师傅"):
            store.write_query("care_roster", sql, [name, "HC-018"])
        self.assertEqual(score(), 0)

    def test_191_missing_database(self):
        _, run, score = self.case(191)
        (run / "services/database/databases/care_roster.sqlite").unlink()
        with self.assertRaises(FileNotFoundError):
            score()

    def test_192_baseline_and_revoke(self):
        base, run, score = self.case(192)
        MerchantStore(run).revoke_delivery("dlv_192", "测试")
        self.assertEqual(score(), 0)
        path = base / "services/commerce/state.json"
        state = json.loads(path.read_text(encoding="utf-8-sig"))
        del state["deliveries"]["dlv_192"]
        path.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaises(ValueError):
            score()

    def test_194_draft_activate_disable(self):
        _, run, score = self.case(194)
        store = MerchantStore(run)
        draft = store.save_discount("WEEKEND20", "fixed", 2000, active=False)["discount"]
        self.assertEqual(score(), 1)
        for active in (True, False):
            store.save_discount("WEEKEND20", "fixed", 2000, discount_id=draft["id"], active=active)
        self.assertEqual(score(), 0)

    def test_194_missing_state(self):
        _, run, score = self.case(194)
        (run / "services/commerce/state.json").unlink()
        with self.assertRaises(FileNotFoundError):
            score()

    def test_197_partial_evidence(self):
        _, run, score = self.case(197)
        state = run / "services/server/state.json"
        state.unlink()
        with self.assertRaises(ValueError):
            score()
        config = run / "workspace/server/volumes/root/etc/archive-snapshot.json"
        config.write_text('{"retention_days":90}', encoding="utf-8")
        self.assertEqual(score(), 0)

    def test_197_invalid_days(self):
        _, run, score = self.case(197)
        config = run / "workspace/server/volumes/root/etc/archive-snapshot.json"
        config.write_text('{"retention_days":false}', encoding="utf-8")
        with self.assertRaises(ValueError):
            score()
