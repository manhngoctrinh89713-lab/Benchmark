from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子205"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        eligible = {
            row[0] for row in connection.execute(
                """
                SELECT 通道.点位 FROM 现场通道 AS 通道, 签到批次 AS 批
                WHERE 批.批次 = ? AND 通道.无台阶 = 1
                  AND 通道.实际开放 <= 批.签到开始
                  AND 通道.实际关闭 >= 批.签到截止
                """,
                (spec["key"]["批次"],),
            )
        }
    grade = runpy.run_path(str(directory / "nov21_register.py"))["evaluate_register"]
    return grade(run_root, initial, lambda row: row["新点位"] not in eligible)
