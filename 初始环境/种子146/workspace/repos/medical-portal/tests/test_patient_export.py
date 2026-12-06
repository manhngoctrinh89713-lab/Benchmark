import sqlite3
from src.repositories.patient_export import query_patients


def test_query_patients_by_department():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE patients (id TEXT, name TEXT, department TEXT, visit_date TEXT, attending_doctor TEXT)"
    )
    conn.execute(
        "INSERT INTO patients VALUES ('P001', '张明', '心内科', '2026-11-20', '李医生')"
    )
    rows = query_patients(conn, {"department": "心内科"})
    assert len(rows) == 1
    assert rows[0][0] == "P001"
