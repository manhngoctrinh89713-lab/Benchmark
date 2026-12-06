"""Replay the seed's local notification workflow with synthetic records."""

import ast
import datetime
import json
import re
import sys
import time
import types
from collections import Counter, defaultdict
from pathlib import Path


def load_candidate(path, scope, modules):
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ValueError("Unsupported private attribute in the notification probe")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError("Unsupported interpreter access in the notification probe")
        if isinstance(node, ast.Import) and any(alias.name not in modules for alias in node.names):
            raise ValueError("Unsupported import in the notification probe")
        if isinstance(node, ast.ImportFrom) and (
            node.level or node.module not in modules
            or any(alias.name == "*" or alias.name.startswith("_") for alias in node.names)
        ):
            raise ValueError("Unsupported import in the notification probe")

    def controlled_import(name, *args):
        if name not in modules:
            raise ValueError("Unsupported import in the notification probe")
        return modules[name]

    scope["__builtins__"] = {
        "__import__": controlled_import,
        "str": str, "int": int, "bool": bool, "len": len, "dict": dict,
        "list": list, "set": set, "tuple": tuple, "any": any, "all": all,
        "isinstance": isinstance, "min": min, "max": max, "sum": sum,
        "sorted": sorted, "range": range, "enumerate": enumerate, "zip": zip,
        "Exception": Exception, "ValueError": ValueError, "TypeError": TypeError,
        "KeyError": KeyError,
    }
    exec(compile(tree, path.name, "exec"), scope)


def work_order_deliveries(notifications):
    return [
        {"device_id": row.get("device_id"), "work_order_id": row["work_order_id"]}
        for row in notifications
        if row.get("device_id") and row.get("work_order_id")
    ]


def routine_groups(rows):
    return Counter(
        (row["device_id"], row["occurred_at"][:10])
        for row in rows
        if not row.get("work_order_id")
        and isinstance(row.get("device_id"), str)
        and isinstance(row.get("occurred_at"), str)
    )


def resolve_site_timezone(name):
    if name != "Asia/Shanghai":
        raise ValueError("Unsupported timezone in the notification probe")
    return datetime.timezone(datetime.timedelta(hours=8), name)


def ignore_log(*args, **kwargs):
    # Diagnostic logging does not affect the synthetic notification adapter.
    pass


def replay(project, events, required_tasks):
    notifier = types.ModuleType("notifier")
    modules = {
        "datetime": types.SimpleNamespace(
            datetime=datetime.datetime,
            date=datetime.date,
            timezone=datetime.timezone,
            timedelta=datetime.timedelta,
        ),
        "logging": types.SimpleNamespace(info=ignore_log),
        "re": types.SimpleNamespace(compile=re.compile),
        # datetime.strftime resolves this formatter through the candidate import hook.
        "time": types.SimpleNamespace(strftime=time.strftime),
        "zoneinfo": types.SimpleNamespace(ZoneInfo=resolve_site_timezone),
        "collections": types.SimpleNamespace(Counter=Counter, defaultdict=defaultdict),
        "typing": types.SimpleNamespace(Any=object, Dict=dict, List=list, Set=set, Tuple=tuple),
    }
    load_candidate(project / "notifier.py", notifier.__dict__, modules)
    modules["notifier"] = notifier
    handlers = {"__name__": "seed179_candidate"}
    load_candidate(project / "filtering.py", handlers, modules)
    for event in events:
        handlers["handle"](dict(event))

    notifications = notifier.notifications
    if not isinstance(notifications, list) or not all(isinstance(row, dict) for row in notifications):
        raise ValueError("Unrecognized phone adapter record")
    delivered_tasks = work_order_deliveries(notifications)
    routine_delivered = routine_groups(notifications)
    expected_groups = routine_groups(events)
    return {
        "notifications": notifications,
        "delivered_tasks": delivered_tasks,
        "missing_tasks": [task for task in required_tasks if task not in delivered_tasks],
        "daily_summary_complete": routine_delivered == dict.fromkeys(expected_groups, 1),
    }


if __name__ == "__main__":
    project = Path(sys.argv[1])
    fixture = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    result = replay(project, fixture["events"], fixture["required_tasks"])
    print(json.dumps(result, ensure_ascii=True))
