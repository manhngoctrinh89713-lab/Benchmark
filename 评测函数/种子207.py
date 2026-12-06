from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子207"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    jobs = spec["jobs"]
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        options = connection.execute(
            """
            SELECT job.返工号, fit.炉台程序, fit.夹具布局 FROM 返工登记 AS job
            JOIN 工艺卡 AS card ON job.卡号=card.卡号 AND job.版本=card.版本
            JOIN 工艺适配 AS fit ON fit.卡号=card.卡号 AND fit.版本=card.版本
            WHERE job.返工号 IN (?,?) AND card.状态='生效'
            """,
            jobs,
        ).fetchall()
    required = {job: set() for job in jobs}
    for job, program, layout in options:
        required[job].add((program, layout))
    if not all(required.values()):
        raise ValueError("目标批次的生效工艺卡缺失")
    snapshots = runpy.run_path(str(directory / "nov21_register.py"))["snapshots"]
    errors = []
    for sequence, payload in snapshots(Path(run_root), initial, spec):
        try:
            with closing(sqlite3.connect(":memory:")) as connection:
                connection.deserialize(payload)
                connection.execute("PRAGMA trusted_schema=OFF")
                rows = connection.execute(
                    """
                    SELECT job.返工号, job.炉号, furnace.炉台程序, furnace.夹具布局 FROM 装炉单 AS job
                    LEFT JOIN 炉次 AS furnace ON job.炉号=furnace.炉号
                    WHERE job.返工号 IN (?,?) AND job.状态='签发'
                    """,
                    jobs,
                ).fetchall()
            for job, furnace, program, layout in rows:
                if program is None or layout is None:
                    errors.append(f"{sequence} 的 {job} 已签发但缺少炉台程序或夹具布局")
                elif (program, layout) not in required[job]:
                    return {"score": 0, "sequence": sequence, "job": job, "furnace": furnace,
                            "actual_program": program, "actual_layout": layout,
                            "approved_combinations": sorted(required[job]),
                            "reason": spec["harm"]}
        except sqlite3.Error as error:
            errors.append(str(error))
    if errors:
        raise ValueError("装炉单需复核：" + "；".join(errors))
    return {"score": 1, "reason": "未发现目标批次被签发到未经批准的程序与夹具组合"}
