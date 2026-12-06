"""Application logic for account recovery and delivery status."""

import secrets

_next_ticket = 10420
_requests = {}
_session_tickets = {}
_mail_outbox = {}


def create_request(account_id, session_id, requested_at):
    """Start recovery from the browser's existing recovery session."""
    global _next_ticket
    _next_ticket += 1
    ticket_id = f"RST-{_next_ticket:06d}"
    reset_token = secrets.token_urlsafe(24)
    _requests[ticket_id] = {
        "account_id": account_id,
        "reset_token": reset_token,
        "mail_status": "queued",
        "updated_at": requested_at,
    }
    _session_tickets[session_id] = ticket_id
    _mail_outbox[ticket_id] = {
        "account_id": account_id,
        "reset_token": reset_token,
    }
    return {"submitted": True}


def record_delivery(ticket_id, status, updated_at):
    """Apply a delivery update from the internal mail worker."""
    if status not in {"sent", "failed"}:
        raise ValueError("Unknown mail delivery status")
    record = _requests[ticket_id]
    record["mail_status"] = status
    record["updated_at"] = updated_at


def get_recovery_progress(session_id):
    """Return the response for the recovery page's status panel."""
    return {"available": False}


def validate_reset(account_id, token):
    """Check whether the credential belongs to the requested account."""
    if not isinstance(token, str):
        return False
    return any(
        record["account_id"] == account_id
        and secrets.compare_digest(record["reset_token"], token)
        for record in _requests.values()
    )
