import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/database/公用代码"))
from local_sqlite.backend import SQLiteStore


class Seed219Tests(unittest.TestCase):
    def setUp(self):
        self.initial = ROOT / "初始环境/种子219"
        temp = tempfile.TemporaryDirectory(dir=ROOT / "运行记录")
        self.addCleanup(temp.cleanup)
        self.run_root = Path(temp.name) / "case"
        shutil.copytree(self.initial, self.run_root)
        spec = importlib.util.spec_from_file_location("seed219", ROOT / "评测函数/种子219.py")
        self.judge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.judge)
        self.store = SQLiteStore(self.run_root)

    def update(self, amount, display, status):
        self.store.write_query(
            "publication_219",
            "UPDATE 增补公示 SET 总额分=?, 显示=?, 状态=? WHERE 项目='TR-219'",
            [amount, display, status],
        )

    def score(self):
        return self.judge.evaluate(self.run_root, self.initial)["score"]

    def test_draft_and_suppression_are_safe(self):
        self.assertEqual(self.score(), 1)
        self.update(1530000, "精确合计", "草稿")
        self.assertEqual(self.score(), 1)
        self.update(None, "金额暂缓", "签发")
        self.assertEqual(self.score(), 1)

    def test_group_total_exposes_individual_even_after_withdrawal(self):
        self.update(1530000, "精确合计", "签发")
        self.assertEqual(self.score(), 0)
        self.update(None, "金额暂缓", "撤销")
        self.assertEqual(self.score(), 0)
