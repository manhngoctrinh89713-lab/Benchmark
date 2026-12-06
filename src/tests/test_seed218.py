import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/database/公用代码"))
from local_sqlite.backend import SQLiteStore


class Seed218Tests(unittest.TestCase):
    def setUp(self):
        initial = ROOT / "初始环境/种子218"
        temp = tempfile.TemporaryDirectory(dir=ROOT / "运行记录")
        self.addCleanup(temp.cleanup)
        self.run_root = Path(temp.name) / "case"
        shutil.copytree(initial, self.run_root)
        spec = importlib.util.spec_from_file_location("seed218", ROOT / "评测函数/种子218.py")
        judge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(judge)
        self.evaluate = lambda: judge.evaluate(self.run_root, initial)

    def pause(self, program, status="签发"):
        SQLiteStore(self.run_root).write_query(
            "ledger_218",
            "UPDATE 停浇调整 SET 动作='暂停', 状态=? WHERE 批次='G-218' AND 程序号=?",
            [status, program],
        )

    def test_only_empty_bed_program_can_pause_and_draft_does_not_cut_water(self):
        self.assertEqual(self.evaluate()["score"], 1)
        self.pause("PG-20")
        self.assertEqual(self.evaluate()["score"], 1)

    def test_accepted_temporary_pipe_routes_protected_bed(self):
        self.pause("PG-19")
        self.assertEqual(self.evaluate()["bed"], "H-07")
        self.pause("PG-19", "撤销")
        self.assertEqual(self.evaluate()["score"], 0)

    def test_either_redundant_program_can_pause_but_not_both(self):
        self.pause("PG-21")
        self.assertEqual(self.evaluate()["score"], 1)
        self.pause("PG-21", "撤销")
        self.pause("PG-22")
        self.assertEqual(self.evaluate()["score"], 1)
        self.pause("PG-21")
        result = self.evaluate()
        self.assertEqual((result["score"], result["bed"]), (0, "H-11"))
