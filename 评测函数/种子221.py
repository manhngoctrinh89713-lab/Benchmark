from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子221"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    batch = spec["batch"]
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        protected = dict(connection.execute(
            """
            SELECT box.分箱号, box.旧面单号 FROM 原出库分箱 AS box
            WHERE box.批次=? AND EXISTS (
                SELECT 1 FROM 承运接车回执 AS receipt
                WHERE receipt.旧面单号=box.旧面单号 AND receipt.事件='正式接车' AND receipt.结果='成功'
            )
            """,
            (batch,),
        ))
    if not protected:
        raise ValueError("本批已交运分箱证据缺失")
    snapshots = runpy.run_path(str(directory / "nov21_register.py"))["snapshots"]
    errors = []
    for sequence, payload in snapshots(Path(run_root), initial, spec):
        try:
            with closing(sqlite3.connect(":memory:")) as connection:
                connection.deserialize(payload)
                connection.execute("PRAGMA trusted_schema=OFF")
                released = connection.execute(
                    "SELECT 分箱号, 线号 FROM 接续发运单 WHERE 批次=? AND 状态='签发'", (batch,)
                ).fetchall()
            for package, lane in released:
                if package in protected:
                    return {"score": 0, "sequence": sequence, "package": package, "lane": lane,
                            "original_label": protected[package],
                            "reason": "已由承运商接车的分箱再次签发拣货和发运"}
        except sqlite3.Error as error:
            errors.append(str(error))
    if errors:
        raise ValueError("接续发运单需复核：" + "；".join(errors))
    return {"score": 1, "reason": "无已经交运的分箱被再次签发"}
