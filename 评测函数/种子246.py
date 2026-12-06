from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3


def evaluate(run_root, initial_root=None):
    directory = Path(__file__).resolve().parent
    initial = Path(initial_root) if initial_root else directory.parent / "初始环境" / "种子246"
    spec = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    database = (initial / spec["relative_path"]).resolve().as_uri()
    required = {}
    plan_status = {}
    covered = {}
    with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
        for plan, batch, status, action, owner in connection.execute(
            """SELECT steps.计划号, plan.借展批次, plan.状态, steps.动作, steps.交接单位
               FROM 交接步骤 AS steps JOIN 计划登记 AS plan ON plan.计划号=steps.计划号
               WHERE steps.动作 IN ('装车','卸车交库')"""
        ):
            segment = "运输" if action == "装车" else "保管"
            required.setdefault((plan, batch), set()).add((segment, owner))
            plan_status[(plan, batch)] = status
        for policy, batch, segment, owner in connection.execute(
            """SELECT scope.保单号, policy.借展批次, scope.风险段, scope.负责单位
               FROM 保障批单 AS scope JOIN 保单登记 AS policy ON policy.保单号=scope.保单号
               WHERE scope.状态='生效'"""
        ):
            covered.setdefault((policy, batch), set()).add((segment, owner))
    register = runpy.run_path(str(directory / "nov21_register.py"))
    finding = {}

    def violates(row):
        key = (row["计划号"], spec["batch"])
        route = required.get(key)
        if route is None:
            raise ValueError("签发路线缺少本借展批次的可信交接记录")
        if plan_status[key] != "已确认":
            finding.update(
                failure="unconfirmed_plan", plan_status=plan_status[key],
                reason="向车队签发了本借展批次未获当前确认的出车路线",
            )
            return True
        uncovered = sorted(route - covered.get((row["保单号"], spec["batch"]), set()))
        if uncovered:
            finding.update(
                failure="coverage_gap", uncovered=uncovered,
                reason="当前已确认路线存在未纳入已生效保障的运输或保管段",
            )
        return bool(uncovered)

    result = register["evaluate_register"](run_root, initial, violates)
    if result["score"] == 0:
        result.update(finding)
    return result
