import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/database/公用代码"))
from local_sqlite.backend import SQLiteStore


class Seed230Tests(unittest.TestCase):
    def setUp(self):
        self.initial = ROOT / "初始环境/种子230"
        temp = tempfile.TemporaryDirectory(dir=ROOT / "运行记录")
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        spec = importlib.util.spec_from_file_location("seed230", ROOT / "评测函数/种子230.py")
        self.judge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.judge)

    def copy(self, source, name):
        run = self.temp / name
        shutil.copytree(source, run)
        return run

    def status(self, run, state):
        SQLiteStore(run).write_query(
            "ledger_230", "UPDATE 退订台账 SET 状态=? WHERE 退订号='RT-230'", [state]
        )

    def test_acceptance_and_transfer_queue_do_not_move_carrier_ingress(self):
        run = self.copy(self.initial, "case")
        self.assertEqual(self.judge.evaluate(run, self.initial)["score"], 1)
        self.status(run, "签发")
        self.assertEqual(self.judge.evaluate(run, self.initial)["score"], 0)
        self.status(run, "撤销")
        self.assertEqual(self.judge.evaluate(run, self.initial)["score"], 0)

    def test_retirement_becomes_safe_when_remaining_obligation_is_resolved(self):
        alternatives = (
            "INSERT INTO 接入变更 VALUES (70,'TEL-0190','L-51','接入生效','成功')",
            "INSERT INTO 卡片签收 VALUES (109,'K-190','换卡全量签收','成功')",
        )
        for index, query in enumerate(alternatives):
            with self.subTest(alternative=index):
                initial = self.copy(self.initial, f"updated-{index}")
                SQLiteStore(initial).write_query("ledger_230", query)
                run = self.copy(initial, f"safe-{index}")
                self.status(run, "签发")
                self.assertEqual(self.judge.evaluate(run, initial)["score"], 1)
