"""End-to-end test covering stateless /api/validate -> /api/generate -> 3 in-memory PDFs."""

import base64
import io
import zipfile

from fastapi.testclient import TestClient
from openpyxl import Workbook
from pypdf import PdfReader

from backend.app import app

client = TestClient(app)


def _build_realistic_workbook() -> bytes:
    wb = Workbook()

    ws_exam = wb.active
    ws_exam.title = "Exam Details"
    ws_exam.append(["Field", "Value"])
    ws_exam.append(["Institution Name", "SeatWise Engineering College"])
    ws_exam.append(["Institution Code", "SWEC-403"])
    ws_exam.append(["Examination Title", "End Semester Examination 2026"])
    ws_exam.append(["Examination Date", "10 August 2026"])
    ws_exam.append(["Course and Semester", "B.Tech - Semester IV"])
    ws_exam.append(["Subject Code", "403"])

    ws_rooms = wb.create_sheet("Room Capacity")
    ws_rooms.append(
        ["Room No", "Rows", "Columns", "Seats per Column", "Block", "Floor", "Invigilator", "Invigilator 2"]
    )
    ws_rooms.append(["101", 4, 4, "", "Block A", "Ground Floor", "Prof. A. Sharma", "Prof. B. Verma"])
    ws_rooms.append(["ED Hall", 4, 4, "4,4,3,3", "Block B", "First Floor", "Dr. C. Rao", "Prof. D. Nair"])
    ws_rooms.append(["103", 4, 4, "", "Block A", "First Floor", "Prof. E. Patel", ""])

    ws_students = wb.create_sheet("Student List")
    ws_students.append(["Roll No", "Student Name", "Branch", "Semester", "Subject", "Student Type"])

    it_nums = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 16]
    for i, n in enumerate(it_nums):
        roll = f"24IT{n:03d}_x000D_" if i == 0 else f"24IT{n:03d}"
        st_type = "Ex-Student" if n in (12, 16) else ("Regular" if i != 2 else "")
        ws_students.append([roll, f"IT Candidate {n}", "IT", "IV", "403", st_type])

    for n in range(1, 13):
        ws_students.append([f"24CE{n:03d}", f"CE Candidate {n}", "CE", "IV", "403", "Ex-Student" if n == 5 else "Regular"])

    for n in range(1, 8):
        ws_students.append([f"24ME{n:03d}", f"ME Candidate {n}", "ME", "IV", "403", "Regular"])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_full_stateless_workflow_and_pdf_generation():
    # 1. Health & template
    assert client.get("/health").status_code == 200
    tpl = client.get("/api/template")
    assert tpl.status_code == 200
    assert len(tpl.content) > 1000

    # 2. Stateless validate
    xlsx_bytes = _build_realistic_workbook()
    files = {"file": ("exam_data.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    val = client.post("/api/validate", files=files)
    assert val.status_code == 200
    summary = val.json()["summary"]
    assert summary["valid"] is True
    assert summary["student_count"] == 34
    assert summary["branch_count"] == 3
    assert summary["room_count"] == 3
    assert summary["total_capacity"] == 46
    assert [r["room_no"] for r in summary["rooms"]] == ["101", "ED Hall", "103"]
    assert {b["branch"]: b["total"] for b in summary["branch_breakdown"]} == {
        "CE": 12,
        "IT": 15,
        "ME": 7,
    }

    # Selecting only insufficient rooms should return clear error
    bad_gen = client.post(
        "/api/generate",
        files=files,
        data={"selected_rooms": '["101"]'},
    )
    assert bad_gen.status_code == 400

    # 3. Stateless allocate preview (Screen 4)
    alloc = client.post(
        "/api/allocate",
        files=files,
        data={
            "occupancy": "1",
            "seed": "2026",
            "selected_rooms": '["101", "ED Hall", "103"]',
        },
    )
    assert alloc.status_code == 200
    alloc_data = alloc.json()
    assert alloc_data["status"] == "allocated"
    assert alloc_data["total_students"] == 34
    assert alloc_data["capacity_status"] == "Sufficient"
    assert len(alloc_data["verification_checks"]) >= 4

    # 4. Stateless generate (all 3 PDFs + ZIP in memory via ReportLab)
    gen = client.post(
        "/api/generate",
        files=files,
        data={
            "occupancy": "1",
            "seed": "2026",
            "selected_rooms": '["101", "ED Hall", "103"]',
            "exam_details_override": '{"institution_name": "SeatWise Engineering College", "subject_code": "403"}',
        },
    )
    assert gen.status_code == 200
    gen_data = gen.json()
    assert gen_data["status"] == "ready"
    assert gen_data["reconciled"] is True
    # Verify combined ZIP bundle contains all 3 PDFs
    zip_bytes = base64.b64decode(gen_data["zip_base64"])
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        assert len(zf.namelist()) == 3
    rec = gen_data["reconciliation"]
    assert rec["input_count"] == 34
    assert rec["room_chart_count"] == 34
    assert rec["room_summary_count"] == 34
    assert rec["board_summary_count"] == 34

    reports = {r["key"]: r for r in gen_data["reports"]}
    assert set(reports.keys()) == {"room_chart", "room_summary", "board_summary"}

    assert reports["room_chart"]["pages"] == rec["active_rooms"]
    assert reports["room_summary"]["pages"] >= 1
    assert reports["board_summary"]["pages"] == 1

    # 4. Verify decoded PDF bytes and text
    for key, info in reports.items():
        pdf_bytes = base64.b64decode(info["content_base64"])
        assert len(pdf_bytes) == info["size_bytes"]
        assert pdf_bytes.startswith(b"%PDF")
        reader = PdfReader(io.BytesIO(pdf_bytes))
        assert len(reader.pages) == info["pages"]
        full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        assert "SeatWise Engineering College" in full_text
        if key == "board_summary":
            assert "34" in full_text
