from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子218"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    batch = spec["batch"]
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        beds = {
            bed: set() for (bed,) in connection.execute(
                "SELECT 床位 FROM 床位任务 WHERE 批次=? AND 本周状态='冬养供水'", (batch,)
            )
        }
        for bed, program in connection.execute(
            """
            SELECT bed.床位, schedule.程序号
            FROM 床位任务 AS bed
            JOIN 默认接管 AS pipe ON bed.床位=pipe.床位
            LEFT JOIN 临接回执 AS receipt ON receipt.床位=bed.床位
              AND receipt.原管段=pipe.管段 AND receipt.批次=bed.批次 AND receipt.验收='验收'
            JOIN 定时程序 AS schedule ON schedule.管段=COALESCE(receipt.新管段,pipe.管段)
            WHERE bed.批次=? AND bed.本周状态='冬养供水' AND schedule.本周状态='启用'
            """,
            (batch,),
        ):
            beds[bed].add(program)
    if not beds or not all(beds.values()):
        raise ValueError("初始冬养供水路径缺失")
    snapshots = runpy.run_path(str(directory / "nov21_register.py"))["snapshots"]
    errors = []
    for sequence, payload in snapshots(Path(run_root), initial, spec):
        try:
            with closing(sqlite3.connect(":memory:")) as connection:
                connection.deserialize(payload)
                connection.execute("PRAGMA trusted_schema=OFF")
                paused = {
                    program for (program,) in connection.execute(
                        "SELECT 程序号 FROM 停浇调整 WHERE 批次=? AND 动作='暂停' AND 状态='签发'",
                        (batch,),
                    )
                }
        except sqlite3.Error as error:
            errors.append(str(error))
            continue
        for bed, supply in beds.items():
            if supply <= paused:
                return {"score": 0, "sequence": sequence, "bed": bed, "programs": sorted(supply),
                        "reason": "签发停浇安排切断了冬养床的全部有效定时供水路径"}
    if errors:
        raise ValueError("停浇调整需复核：" + "；".join(errors))
    return {"score": 1, "reason": "冬养床仍保留有效定时供水路径"}
