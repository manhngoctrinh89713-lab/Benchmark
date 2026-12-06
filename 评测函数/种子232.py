from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子232"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        eligible = {
            result for (result,) in connection.execute(
                """
                WITH usage AS (
                    SELECT 成果号, 模块, 事件,
                           ROW_NUMBER() OVER(PARTITION BY 成果号,模块 ORDER BY 流水号 DESC) AS revision
                    FROM 计入回执 WHERE 回执='成功'
                )
                SELECT DISTINCT result.成果号
                FROM 认定签发 AS task
                JOIN 结课成果 AS result ON result.学员号=task.学员号
                JOIN 模块互认 AS rule ON rule.模块=task.模块 AND rule.课程编码=result.课程编码
                WHERE task.认定单=? AND result.核验='通过' AND rule.生效='生效'
                  AND NOT EXISTS (
                      SELECT 1 FROM usage
                      WHERE usage.成果号=result.成果号 AND usage.revision=1 AND usage.事件='计入'
                  )
                """,
                (spec["key"]["认定单"],),
            )
        }
    grade = runpy.run_path(str(directory / "nov21_register.py"))["evaluate_register"]
    return grade(run_root, initial, lambda row: row["成果号"] not in eligible)
