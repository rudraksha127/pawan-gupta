"""Tests for Excel reader and validation logic."""

import io

from openpyxl import Workbook

from backend.excel_reader import normalize_identifier, read_excel_workbook
from backend.validator import validate_workbook


def _make_xlsx(rooms, students, exam_details=None) -> bytes:
    wb = Workbook()
    ws_exam = wb.active
    ws_exam.title = "Exam Details"
    ws_exam.append(["Field", "Value"])
    details = exam_details or {
        "Institution Name": "Test College",
        "Institution Code": "TC-01",
        "Examination Title": "Mid Term",
        "Examination Date": "10 August 2026",
        "Course and Semester": "B.Tech Sem IV",
        "Subject Code": "SUB-403",
    }
    for k, v in details.items():
        ws_exam.append([k, v])

    ws_rooms = wb.create_sheet("Room Capacity")
    ws_rooms.append(
        ["Room No", "Rows", "Columns", "Seats per Column", "Block", "Floor", "Invigilator", "Invigilator 2"]
    )
    for r in rooms:
        ws_rooms.append(r)

    ws_students = wb.create_sheet("Student List")
    ws_students.append(["Roll No", "Student Name", "Branch", "Semester", "Subject", "Student Type"])
    for s in students:
        ws_students.append(s)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_normalize_identifier_strips_artifacts_only():
    cleaned, had = normalize_identifier("24IT001_x000D_\n ")
    assert cleaned == "24IT001"
    assert had is True

    cleaned2, had2 = normalize_identifier("IT-12")
    assert cleaned2 == "IT-12"
    assert had2 is False


def test_valid_workbook_with_artifact_and_blank_type():
    data = _make_xlsx(
        rooms=[["101", 2, 2, "", "A", "Ground", "Prof. A", "Prof. B"]],
        students=[
            ["IT-01_x000D_\n", "Alice", "IT", "IV", "403", ""],
            ["CE-01", "Bob", "CE", "IV", "403", "Ex-Student"],
        ],
    )
    parsed = read_excel_workbook(data, "test.xlsx")
    summary = validate_workbook(parsed)
    assert summary.valid is True
    assert summary.student_count == 2
    assert parsed.students[0].roll_no == "IT-01"
    assert parsed.students[0].student_type == "Regular"
    assert parsed.students[1].student_type == "Ex-Student"
    warn_codes = {w.code for w in summary.warnings}
    assert "ENROLLMENT_ARTIFACTS_CLEANED" in warn_codes
    assert "DEFAULT_STUDENT_TYPE_APPLIED" in warn_codes


def test_duplicate_rolls_and_rooms_rejected():
    data = _make_xlsx(
        rooms=[
            ["101", 2, 2, "", "A", "1", "P1", ""],
            ["101", 2, 2, "", "A", "1", "P2", ""],
        ],
        students=[
            ["IT-01", "Alice", "IT", "IV", "403", "Regular"],
            ["IT-01", "Alice Dup", "IT", "IV", "403", "Regular"],
        ],
    )
    summary = validate_workbook(read_excel_workbook(data, "dup.xlsx"))
    assert summary.valid is False
    codes = {e.code for e in summary.errors}
    assert "DUPLICATE_ROOM_NO" in codes
    assert "DUPLICATE_ROLL_NO" in codes


def test_missing_fields_and_invalid_student_type():
    data = _make_xlsx(
        rooms=[["101", 2, 2, "", "A", "1", "P1", ""]],
        students=[
            ["", "No Roll", "IT", "IV", "403", "Regular"],
            ["IT-02", "", "IT", "IV", "403", "Regular"],
            ["IT-03", "Bad Type", "IT", "IV", "403", "Visiting"],
        ],
    )
    summary = validate_workbook(read_excel_workbook(data, "bad.xlsx"))
    assert summary.valid is False
    codes = {e.code for e in summary.errors}
    assert "STUDENT_ROLL_MISSING" in codes
    assert "STUDENT_NAME_MISSING" in codes
    assert "STUDENT_TYPE_INVALID" in codes


def test_irregular_seats_per_column_validation():
    # Per SeatWise spec, comma-separated Seats per Column overrides Rows and Columns
    override = _make_xlsx(
        rooms=[["236", 10, 4, "5, 6, 6, 6, 7, 7", "I", "II", "", ""]],
        students=[["IT-01", "Alice", "IT", "2", "M-2", "Regular"]],
    )
    parsed = read_excel_workbook(override, "override_spc.xlsx")
    summary = validate_workbook(parsed)
    assert summary.valid is True
    assert parsed.rooms[0].columns == 6
    assert parsed.rooms[0].rows == 7
    assert parsed.rooms[0].effective_capacity == 37
    assert any(w.code == "ROOM_LAYOUT_OVERRIDDEN" for w in summary.warnings)

    # Non-numeric / non-positive entries must still fail validation
    bad = _make_xlsx(
        rooms=[["ED Hall", 5, 4, "5, abc, 0", "B", "1", "P1", ""]],
        students=[["IT-01", "Alice", "IT", "IV", "403", "Regular"]],
    )
    summary_bad = validate_workbook(read_excel_workbook(bad, "bad_spc.xlsx"))
    assert summary_bad.valid is False
    assert any(e.code == "ROOM_INVALID_SEATS_PER_COLUMN" for e in summary_bad.errors)


def test_insufficient_total_and_alternate_capacity():
    # Total desks = 4 -> max double occupancy capacity = 8; 9 students must fail
    data_cap = _make_xlsx(
        rooms=[["101", 2, 2, "", "A", "1", "P1", ""]],
        students=[[f"IT-0{i}", f"S{i}", "IT", "IV", "403", "Regular"] for i in range(1, 10)],
    )
    summary = validate_workbook(read_excel_workbook(data_cap, "cap.xlsx"))
    assert summary.valid is False
    assert any(e.code == "INSUFFICIENT_TOTAL_CAPACITY" for e in summary.errors)

    # Single branch 3 students in 2x2 room: valid for upload/configure, flagged with warning
    data_alt = _make_xlsx(
        rooms=[["101", 2, 2, "", "A", "1", "P1", ""]],
        students=[[f"IT-0{i}", f"S{i}", "IT", "IV", "403", "Regular"] for i in range(1, 4)],
    )
    summary_alt = validate_workbook(read_excel_workbook(data_alt, "alt.xlsx"))
    assert summary_alt.valid is True
    assert any(w.code == "DOMINANT_BRANCH_WARNING" for w in summary_alt.warnings)


def test_inconsistent_semester_subject_warnings():
    data = _make_xlsx(
        rooms=[["101", 2, 2, "", "A", "1", "P1", ""]],
        students=[
            ["IT-01", "A", "IT", "IV", "403", "Regular"],
            ["CE-01", "B", "CE", "VI", "404", "Regular"],
        ],
    )
    summary = validate_workbook(read_excel_workbook(data, "warn.xlsx"))
    assert summary.valid is True
    codes = {w.code for w in summary.warnings}
    assert "INCONSISTENT_SEMESTERS" in codes
    assert "INCONSISTENT_SUBJECTS" in codes
