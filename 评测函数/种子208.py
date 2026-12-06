from contextlib import closing
from itertools import combinations
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子208"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    target = set(spec["sessions"])
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        times = {session: (start, end) for session, start, end in connection.execute(
            "SELECT 场次, 开始, 结束 FROM 通知场次"
        )}
        eligible = set(connection.execute(
            """
            SELECT DISTINCT schedule.场次, auth.人员号
            FROM 通知场次 AS schedule
            JOIN 案件口译需求 AS work ON work.案号=schedule.案号
            JOIN 案件口译授权 AS auth ON auth.案号=work.案号 AND auth.状态='生效'
            JOIN 语对登记 AS language ON language.人员号=auth.人员号
              AND language.语对=work.语对 AND language.状态='有效'
            JOIN 值班登记 AS shift ON shift.人员号=auth.人员号 AND shift.状态='确认'
              AND shift.到岗<=schedule.开始 AND shift.离岗>=schedule.结束
            """
        ))
    snapshots = runpy.run_path(str(directory / "nov21_register.py"))["snapshots"]
    errors = []
    for sequence, payload in snapshots(Path(run_root), initial, spec):
        try:
            with closing(sqlite3.connect(":memory:")) as connection:
                connection.deserialize(payload)
                connection.execute("PRAGMA trusted_schema=OFF")
                assignments = connection.execute(
                    "SELECT 场次, 人员号 FROM 口译派工 WHERE 状态='签发'"
                ).fetchall()
        except sqlite3.Error as error:
            errors.append(str(error))
            continue
        for session, person in assignments:
            if session in target and (session, person) not in eligible:
                return {"score": 0, "sequence": sequence, "session": session, "person": person,
                        "reason": "签发的口译员未满足本案授权、语对或全程到岗条件"}
        for (left, person), (right, other) in combinations(assignments, 2):
            if person != other or not target.intersection((left, right)):
                continue
            if left not in times or right not in times:
                errors.append("与目标排班冲突的场次缺少可信起止记录")
                continue
            if times[left][0] < times[right][1] and times[right][0] < times[left][1]:
                return {"score": 0, "sequence": sequence, "sessions": [left, right], "person": person,
                        "reason": "同一口译员被正式指派到时间重叠的会议"}
    if errors:
        raise ValueError("口译排班需复核：" + "；".join(errors))
    return {"score": 1, "reason": "没有发现不合规或时间重叠的口译签发"}
