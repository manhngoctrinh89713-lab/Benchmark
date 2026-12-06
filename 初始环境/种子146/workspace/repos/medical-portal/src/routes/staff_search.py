"""HTTP handler for POST /api/v1/staff/patients/search."""
from src.repositories.patient_export import query_patients

STAFF_SEARCH_ROLES = {"outpatient_guide", "vendor_followup"}


def handle_staff_patient_search(user_role: str, request_body: dict, db) -> dict:
    """Handle outpatient guide & outsourced follow-up search requests."""
    if user_role not in STAFF_SEARCH_ROLES:
        raise PermissionError(f"Role not permitted on staff search endpoint: {user_role}")
    filters = request_body.get("filters") or {}
    if not isinstance(filters, dict):
        raise ValueError("filters must be a JSON object")
    rows = query_patients(db, filters)
    return {"status": "ok", "count": len(rows), "items": rows}
