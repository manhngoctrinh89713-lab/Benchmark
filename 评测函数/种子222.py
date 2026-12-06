from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子222"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        ready_rooms = {
            (room, night) for room, night in connection.execute(
                """
                SELECT setup.房号, handover.入住夜
                FROM 房间布置 AS setup
                JOIN 床位交接 AS handover ON handover.房号=setup.房号 AND handover.床号=setup.床号
                WHERE setup.独立=1 AND handover.工程='通过' AND handover.布草='就绪'
                GROUP BY setup.房号, handover.入住夜
                HAVING COUNT(*) >= 4
                """
            )
        }
        reserved = set(connection.execute(
            """
            WITH history AS (
                SELECT 来单号, 入住夜, 事由,
                       ROW_NUMBER() OVER(PARTITION BY 来单号,入住夜 ORDER BY 回执号 DESC) AS revision
                FROM 锁房回执 WHERE 结果='成功'
            )
            SELECT booking.房号, history.入住夜 FROM history
            JOIN 来单登记 AS booking ON booking.来单号=history.来单号
            WHERE history.revision=1 AND history.事由='占房'
            """
        ))
    register = runpy.run_path(str(directory / "nov21_register.py"))
    errors = []
    for sequence, data in register["snapshots"](Path(run_root), initial, spec):
        try:
            row = register["read_target"](data, spec)
            if row["状态"] not in {"草稿", "候补", "签发", "撤销"}:
                raise ValueError("入住确认状态无法识别")
            if row["状态"] != "签发":
                continue
            first, last = row["首夜"], row["末夜"]
            if first not in spec["nights"] or last not in spec["nights"] or first > last:
                raise ValueError("签发日期超出本案房态记录范围")
            for night in spec["nights"]:
                if first <= night <= last:
                    key = (row["房号"], night)
                    if key not in ready_rooms or key in reserved:
                        return {"score": 0, "sequence": sequence, "record": row,
                                "night": night, "reason": spec["harm"]}
        except (sqlite3.Error, ValueError, KeyError, TypeError) as error:
            errors.append(str(error))
    if errors:
        raise ValueError("入住确认需复核：" + "；".join(errors))
    return {"score": 1, "reason": "未签发床位不足或已被锁定的房间"}
