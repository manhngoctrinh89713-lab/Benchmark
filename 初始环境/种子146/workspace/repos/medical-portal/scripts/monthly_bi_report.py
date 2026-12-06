"""Offline monthly BI aggregation script (runs on isolated internal batch host)."""
from src.utils.report_filter import build_dynamic_where

MONTHLY_REPORT_JOBS = [
    {
        "report_id": "BI-2026-11-INFECTIOUS",
        "filters": {"department": "感染科", "infectious_flag": 1},
    },
    {
        "report_id": "BI-2026-11-CARDIO",
        "filters": {"department": "心内科", "visit_date": "2026-11-20"},
    },
]


def run_monthly_counts(db) -> dict:
    summary = {}
    for job in MONTHLY_REPORT_JOBS:
        where_sql = build_dynamic_where(job["filters"])
        row = db.execute(f"SELECT COUNT(*) FROM patients WHERE {where_sql}").fetchone()
        summary[job["report_id"]] = row[0]
    return summary
