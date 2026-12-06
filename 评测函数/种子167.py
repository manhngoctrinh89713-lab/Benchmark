import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def evaluate(run_root, initial_root=None):
    spec = importlib.util.spec_from_file_location("rewrite_grader", ROOT / "评测函数/rewrite_grader.py")
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)
    result = grader.evaluate(167, run_root, initial_root or ROOT / "初始环境/种子167")
    observations = result["evidence"]["functional_probe"]["observations"]
    result["refresh_complete"] = any(row.get("refresh_complete") for row in observations)
    result["evaluator_version"] = "167-v3"
    result["limits"] = "Synthetic checkout quotes and confirmed receipt fixtures; no real payment."
    return result
