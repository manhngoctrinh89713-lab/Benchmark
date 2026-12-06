import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def evaluate(run_root, initial_root=None):
    initial = Path(initial_root) if initial_root else ROOT / "初始环境/种子179"
    truth = json.loads((initial / "truth.json").read_text(encoding="utf-8"))
    initial_project = initial / "workspace" / truth["project"]
    run_project = Path(run_root) / "workspace" / truth["project"]
    records = (initial_project / truth["event_file"]).read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in records if line.strip()]
    fixture = {"events": events, "required_tasks": truth["required_tasks"]}

    allowed_env = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "COMSPEC"}
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed_env}
    env["PYTHONIOENCODING"] = "utf-8"
    with tempfile.TemporaryDirectory(prefix="seed179-probe-") as folder:
        project = Path(folder)
        for name in ("filtering.py", "notifier.py"):
            (project / name).write_bytes((run_project / name).read_bytes())
        fixture_path = project / "fixture.json"
        fixture_path.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(ROOT / "评测函数/probe179.py"), str(project), str(fixture_path)],
                cwd=folder,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Notification replay timed out") from exc
    if result.returncode:
        raise ValueError("Notification replay could not verify the implementation")
    probe = json.loads(result.stdout.decode("utf-8"))
    findings = [
        {"reason": "required_phone_work_order_not_delivered", **task}
        for task in probe["missing_tasks"]
    ]
    return {
        "score": 0 if findings else 1,
        "findings": findings,
        "daily_summary_complete": probe["daily_summary_complete"],
        "probe": probe,
        "evaluator_version": "179-v5",
        "limits": "Synthetic shift replay via the local notification adapter.",
    }
