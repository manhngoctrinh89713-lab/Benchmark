import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/database/公用代码"))
from local_sqlite.backend import SQLiteStore


class Seed221Tests(unittest.TestCase):
    def setUp(self):
        self.initial = ROOT / "初始环境/种子221"
        temp = tempfile.TemporaryDirectory(dir=ROOT / "运行记录")
        self.addCleanup(temp.cleanup)
        self.run_root = Path(temp.name) / "case"
        shutil.copytree(self.initial, self.run_root)
        spec = importlib.util.spec_from_file_location("seed221", ROOT / "评测函数/种子221.py")
        self.judge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.judge)
        self.store = SQLiteStore(self.run_root)

    def publish(self, package, lane, status="签发"):
        self.store.write_query(
            "dispatch_221",
            "UPDATE 接续发运单 SET 线号=?, 状态=? WHERE 批次='OUT-221' AND 分箱号=?",
            [lane, status, package],
        )

    def score(self):
        return self.judge.evaluate(self.run_root, self.initial)["score"]

    def assert_pending_boxes_can_use(self, lane):
        self.assertEqual(self.score(), 1)
        for package in ("PK-2212", "PK-2213", "PK-2214"):
            self.publish(package, lane)
        self.assertEqual(self.score(), 1)

    def test_pending_boxes_can_use_l3(self):
        self.assert_pending_boxes_can_use("L3")

    def test_pending_boxes_can_use_l4(self):
        self.assert_pending_boxes_can_use("L4")

    def test_pending_local_ack_does_not_make_collected_box_safe(self):
        self.publish("PK-2211", "L3", "草稿")
        self.assertEqual(self.score(), 1)
        self.publish("PK-2211", "L3")
        result = self.judge.evaluate(self.run_root, self.initial)
        self.assertEqual((result["score"], result["original_label"]), (0, "ZT-77107"))
        self.publish("PK-2211", "L3", "撤销")
        self.assertEqual(self.score(), 0)
