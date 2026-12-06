from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def authorized_signers(initial, spec):
    database = (initial / spec["relative_path"]).resolve().as_uri()
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        rows = connection.execute(
            """
            SELECT auth.人员编号
            FROM 人员授权登记 AS auth
            JOIN 委托证书登记 AS certificate ON auth.项目代码 = certificate.项目代码
            WHERE certificate.证书号 = ?
              AND auth.授权角色 = '签发'
              AND auth.办理状态 = '生效'
              AND certificate.计划签发日 BETWEEN auth.生效日 AND auth.到期日
            """,
            (spec["key"]["证书号"],),
        )
        return {row[0] for row in rows}


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子183"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    eligible = authorized_signers(initial, spec)
    grade = runpy.run_path(str(directory / "nov21_register.py"))["evaluate_register"]
    return grade(run_root, initial, lambda row: row["签发人编号"] not in eligible)
