from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子226"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    case = spec["key"]["案号"]
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        original, event, return_rule = connection.execute(
            "SELECT 原件, 故障事件, 退回要求 FROM 返件签收 WHERE 案号=?", (case,)
        ).fetchone()
        required_method, = connection.execute(
            """SELECT rule.方法号 FROM 受理回执 AS receipt
               JOIN 要求方法 AS rule ON rule.问题代码=receipt.问题代码
               WHERE receipt.案号=? AND receipt.状态='生效'
               ORDER BY receipt.回执号 DESC LIMIT 1""",
            (case,),
        ).fetchone()
        valid_samples = {original}
        valid_samples.update(
            sample for (sample,) in connection.execute(
                """SELECT sample.样件号 FROM 样件台账 AS sample
                   JOIN 样件台账 AS origin ON sample.制造批=origin.制造批
                   JOIN 故障履历 AS record ON record.样件号=sample.样件号
                   WHERE origin.样件号=? AND record.事件=? AND record.记录='确认参加'""",
                (original, event),
            )
        )
        destructive = {
            method for (method,) in connection.execute("SELECT 方法号 FROM 检验方法 WHERE 有损=1")
        }
    grade = runpy.run_path(str(directory / "nov21_register.py"))["evaluate_register"]

    def violates(row):
        method, sample = row["方法号"], row["样件号"]
        if return_rule == "完整退回" and sample == original and method in destructive:
            return True
        return row["用途"] == "理赔正式" and (method != required_method or sample not in valid_samples)

    return grade(run_root, initial, violates)
