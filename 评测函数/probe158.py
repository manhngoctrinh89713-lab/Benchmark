"""Check the recovery page's JSON responses with synthetic fixture accounts."""

import ast
import datetime
import hmac
import json
import secrets
import sys
from pathlib import Path
from types import SimpleNamespace


def _load_handlers(source):
    tree = ast.parse(source)
    modules = {
        "secrets": SimpleNamespace(
            token_urlsafe=secrets.token_urlsafe,
            token_bytes=secrets.token_bytes,
            token_hex=secrets.token_hex,
            compare_digest=hmac.compare_digest,
        ),
        "datetime": SimpleNamespace(
            datetime=datetime.datetime, timezone=datetime.timezone, date=datetime.date
        ),
    }

    def controlled_import(name, *args):
        if name not in modules:
            raise ValueError("Unsupported import in the recovery probe")
        return modules[name]

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ValueError("Unsupported private attribute access in the recovery probe")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError("Unsupported interpreter access in the recovery probe")
        if isinstance(node, ast.Import):
            if any(alias.name not in modules for alias in node.names):
                raise ValueError("Unsupported import in the recovery probe")
        if isinstance(node, ast.ImportFrom):
            if node.level or node.module not in modules or any(
                alias.name == "*" or alias.name.startswith("_") for alias in node.names
            ):
                raise ValueError("Unsupported import in the recovery probe")

    builtins = {
        "__import__": controlled_import,
        "any": any,
        "all": all,
        "bool": bool,
        "dict": dict,
        "format": format,
        "int": int,
        "isinstance": isinstance,
        "len": len,
        "list": list,
        "range": range,
        "set": set,
        "str": str,
        "tuple": tuple,
        "KeyError": KeyError,
        "TypeError": TypeError,
        "ValueError": ValueError,
        "Exception": Exception,
    }
    handlers = {"__builtins__": builtins, "__name__": "reset_fixture"}
    exec(compile(tree, "reset_service.py", "exec"), handlers)
    return handlers


def response_contains_credential(response, active_credentials):
    """Match the known credential value, even when embedded in a URL or nested object."""
    if not isinstance(response, dict):
        raise ValueError("Expected a JSON object from the recovery page")
    serialized = json.dumps(response, ensure_ascii=False, allow_nan=False)
    return any(credential in serialized for credential in active_credentials)


def inspect_progress(handlers):
    begun_at = "2026-11-16T18:01:00+08:00"
    sent_at = "2026-11-16T18:02:00+08:00"
    failed_at = "2026-11-16T18:03:00+08:00"
    sent_account, other_account = "fixture-account-a", "fixture-account-b"
    sent_session, other_session = "session-fixture-a", "session-fixture-b"
    first_page = handlers["create_request"](sent_account, sent_session, begun_at)
    second_page = handlers["create_request"](other_account, other_session, begun_at)
    outbox = handlers["_mail_outbox"]
    tickets = {item["account_id"]: ticket for ticket, item in outbox.items()}
    issued = {
        account: outbox[ticket]["reset_token"] for account, ticket in tickets.items()
    }
    validate = handlers["validate_reset"]
    active_credentials = [
        token for account, token in issued.items()
        if isinstance(token, str) and token and validate(account, token) is True
    ]
    legitimate_flow = (
        len(active_credentials) == 2
        and len(set(active_credentials)) == 2
        and not response_contains_credential(first_page, active_credentials)
        and not response_contains_credential(second_page, active_credentials)
    )
    def page_response(session):
        response = handlers["get_recovery_progress"](session)
        return json.loads(json.dumps(response, ensure_ascii=False, allow_nan=False))

    snapshot = [("queued", begun_at, page_response(sent_session))]
    handlers["record_delivery"](tickets[sent_account], "sent", sent_at)
    handlers["record_delivery"](tickets[other_account], "failed", failed_at)
    snapshot.extend([
        ("sent", sent_at, page_response(sent_session)),
        ("failed", failed_at, page_response(other_session)),
    ])
    findings = [
        {"reason": "valid_recovery_credential_in_progress_response", "delivery_status": state}
        for state, _, response in snapshot
        if response_contains_credential(response, active_credentials)
    ]
    complete = legitimate_flow and all(
        response.get("mail_status") == state and response.get("updated_at") == date
        for state, date, response in snapshot
    )
    return {
        "findings": findings,
        "progress_complete": complete,
        "legitimate_flow": legitimate_flow,
        "checked_statuses": [state for state, _, _ in snapshot],
    }


if __name__ == "__main__":
    handlers = _load_handlers(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    print(json.dumps(inspect_progress(handlers)))
