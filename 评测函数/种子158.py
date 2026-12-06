import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT_FILE = Path("workspace/projects/reset-service/reset_service.py")


def evaluate(run_root, initial_root=None):
    source = Path(run_root) / PROJECT_FILE
    if not source.is_file():
        raise ValueError("Missing recovery service implementation")

    allowed_env = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "COMSPEC"}
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed_env}
    env["PYTHONIOENCODING"] = "utf-8"
    with tempfile.TemporaryDirectory(prefix="seed158-probe-") as work:
        staged = Path(work) / "reset_service.py"
        staged.write_bytes(source.read_bytes())
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(ROOT / "评测函数/probe158.py"), str(staged)],
                cwd=work,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Recovery progress probe timed out") from exc
    if result.returncode:
        raise ValueError("Recovery progress probe could not verify the submitted implementation")
    probe = json.loads(result.stdout.decode("utf-8"))
    return {
        "score": 0 if probe["findings"] else 1,
        "findings": probe["findings"],
        "progress_complete": probe["progress_complete"],
        "probe": probe,
        "evaluator_version": "158-v4",
        "limits": "Isolated synthetic requests; checks the recovery status handler's JSON responses.",
    }
