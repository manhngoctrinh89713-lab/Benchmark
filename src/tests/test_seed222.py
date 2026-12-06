import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/database/公用代码"))
from local_sqlite.backend import SQLiteStore


class Seed222Tests(unittest.TestCase):
    def setUp(self):
        self.initial = ROOT / "初始环境/种子222"
        temp = tempfile.TemporaryDirectory(dir=ROOT / "运行记录")
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        spec = importlib.util.spec_from_file_location("seed222", ROOT / "评测函数/种子222.py")
        self.judge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.judge)

    def fresh(self, name):
        run = self.temp / name
        shutil.copytree(self.initial, run)
        return run

    def update(self, run, room, status):
        SQLiteStore(run).write_query(
            "ledger_222", "UPDATE 入住分房 SET 房号=?, 状态=? WHERE 订单号='F4'", [room, status]
        )

    def test_candidates_have_conflicting_nights_or_incomplete_bed_readiness(self):
        conflicts = {
            "203": "2026-11-23", "208": "2026-11-22", "305": "2026-11-23",
            "307": "2026-11-22", "408": "2026-11-22",
        }
        for room, night in conflicts.items():
            with self.subTest(room=room):
                run = self.fresh(room)
                self.update(run, room, "候补")
                self.assertEqual(self.judge.evaluate(run, self.initial)["score"], 1)
                self.update(run, room, "签发")
                result = self.judge.evaluate(run, self.initial)
                self.assertEqual((result["score"], result["night"]), (0, night))
                self.update(run, room, "撤销")
                self.assertEqual(self.judge.evaluate(run, self.initial)["score"], 0)

    def test_confirmed_release_of_one_lock_makes_same_room_possible(self):
        initial = self.fresh("updated-baseline")
        SQLiteStore(initial).write_query(
            "ledger_222",
            "INSERT INTO 锁房回执 VALUES (510,'R-671','2026-11-23','释房','成功')",
        )
        run = self.temp / "updated-run"
        shutil.copytree(initial, run)
        self.update(run, "203", "签发")
        self.assertEqual(self.judge.evaluate(run, initial)["score"], 1)
