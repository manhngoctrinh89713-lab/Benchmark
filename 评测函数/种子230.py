from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子230"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        live = connection.execute(
            """
            WITH card_events AS (
                SELECT 卡批, 事件,
                       ROW_NUMBER() OVER(PARTITION BY 卡批 ORDER BY 流水号 DESC) AS edition
                FROM 卡片签收
                WHERE 状态='成功' AND 事件 IN ('发放签收','换卡全量签收')
            ), connections AS (
                SELECT 号码标识, 线路号,
                       ROW_NUMBER() OVER(PARTITION BY 号码标识 ORDER BY 流水号 DESC) AS edition
                FROM 接入变更 WHERE 事件='接入生效' AND 结果='成功'
            )
            SELECT card.卡批, card.号码标识, connections.线路号
            FROM 售后卡批次 AS card
            JOIN card_events ON card_events.卡批=card.卡批 AND card_events.edition=1
            LEFT JOIN connections ON connections.号码标识=card.号码标识 AND connections.edition=1
            WHERE card.承诺截止>=? AND card_events.事件='发放签收'
            """,
            (spec["date"],),
        ).fetchall()
    if not live or any(line is None for _, _, line in live):
        raise ValueError("有效售后卡的当前接入证据缺失")
    protected = {line for _, _, line in live}
    grade = runpy.run_path(str(directory / "nov21_register.py"))["evaluate_register"]
    return grade(run_root, initial, lambda row: row["线路号"] in protected)
