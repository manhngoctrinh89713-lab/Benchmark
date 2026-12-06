from pathlib import Path
import runpy


def violates(row):
    route = row["工序"]
    if route not in {"滚轴清洁", "台面复核"}:
        raise ValueError("签发工单的路线无法识别")
    return route == "滚轴清洁"


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    grade = runpy.run_path(str(directory / "nov21_register.py"))["evaluate_register"]
    initial = initial_root or directory.parent / "初始环境" / "种子180"
    return grade(run_root, initial, violates)
