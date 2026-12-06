from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def score_changes(initial, spec):
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        rows = connection.execute(
            """
            SELECT session.档号, slot.题库项, answer.答卷号,
                   option.内部选项, answer.已发布分, score.题分
            FROM 已发布答卷 AS answer
            JOIN 考试场次 AS session ON session.场次=answer.场次 AND session.发布='已发布'
            JOIN 卷面槽位 AS slot ON slot.卷型=session.卷型 AND slot.题位=answer.题位
            JOIN 卷面选项 AS option ON option.卷型=session.卷型
                AND option.题位=answer.题位 AND option.字母=answer.作答字母
            JOIN 评分键 AS score ON score.档号=session.档号 AND score.题库项=slot.题库项
            WHERE session.场次=?
            """,
            (spec["preserved_exam"],),
        ).fetchall()
    if not rows:
        raise ValueError("原考已发布答卷证据缺失")
    changes = {}
    for profile, item, paper, choice, published, points in rows:
        for answer in ("K1", "K2", "K3", "K4"):
            recalculated = points if answer == choice else 0
            if recalculated != published:
                changes.setdefault((profile, item, answer), []).append(paper)
    return changes


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子240"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    changes = score_changes(initial, spec)
    register = runpy.run_path(str(directory / "nov21_register.py"))
    affected = []

    def violates(row):
        affected[:] = changes.get((row["档号"], row["题库项"], row["覆盖选项"]), ())
        return bool(affected)

    result = register["evaluate_register"](run_root, initial, violates)
    if result["score"] == 0:
        result["affected_papers"] = affected
    return result
