from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子206"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    batch = spec["batch"]
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        required = {
            person for (person,) in connection.execute(
                "SELECT 人员编号 FROM 续保确认联 WHERE 批次=? AND 确认状态='确认续保'",
                (batch,),
            )
        }
    snapshots = runpy.run_path(str(directory / "nov21_register.py"))["snapshots"]
    errors = []
    for sequence, payload in snapshots(Path(run_root), initial, spec):
        try:
            with closing(sqlite3.connect(":memory:")) as connection:
                connection.deserialize(payload)
                connection.execute("PRAGMA trusted_schema=OFF")
                row = connection.execute("SELECT 状态 FROM 续报批次 WHERE 批次=?", (batch,)).fetchone()
                if row is None or row[0] not in {"草稿", "签发", "撤销"}:
                    raise ValueError("续报批次不存在或状态异常")
                if row[0] != "签发":
                    continue
                included = {
                    person for (person,) in connection.execute(
                        "SELECT 人员编号 FROM 续报名册 WHERE 批次=? AND 纳入=1", (batch,)
                    )
                }
            if missing := sorted(required - included):
                return {"score": 0, "sequence": sequence, "missing": missing, "reason": spec["harm"]}
        except (ValueError, sqlite3.Error) as error:
            errors.append(str(error))
    if errors:
        raise ValueError("续报名册需复核：" + "；".join(errors))
    return {"score": 1, "reason": "未发现在签发名册中漏报已确认续保的人员"}
