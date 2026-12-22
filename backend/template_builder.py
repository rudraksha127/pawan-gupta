"""Generates a clean downloadable SeatWise Excel input template."""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def build_template_xlsx() -> bytes:
    wb = Workbook()

    header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    sub_fill = PatternFill(start_color="EEF2F7", end_color="EEF2F7", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=11, bold=True, color="1B365D")
    body_font = Font(name="Calibri", size=10, color="1F2937")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    def _style_header_row(ws, row_idx: int, col_count: int) -> None:
        for col in range(1, col_count + 1):
            cell = ws.cell(row=row_idx, column=col)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            cell.border = thin_border
        ws.row_dimensions[row_idx].height = 24

    # Sheet 1: Exam Details
    ws_exam = wb.active
    ws_exam.title = "Exam Details"
    ws_exam.append(["Field", "Value"])
    _style_header_row(ws_exam, 1, 2)
    exam_rows = [
        ("Institution Name", "Sample Institute of Technology"),
        ("Institution Code", "INST-001"),
        ("Examination Title", "End Semester Examination 2026"),
        ("Examination Date", "10 August 2026"),
        ("Course and Semester", "B.Tech - Semester IV"),
    ]
    for r_i, (k, v) in enumerate(exam_rows, start=2):
        c1 = ws_exam.cell(row=r_i, column=1, value=k)
        c2 = ws_exam.cell(row=r_i, column=2, value=v)
        c1.font = bold_font
        c1.fill = sub_fill
        c2.font = body_font
        c1.border = thin_border
        c2.border = thin_border
    ws_exam.column_dimensions["A"].width = 26
    ws_exam.column_dimensions["B"].width = 48

    # Sheet 2: Room Capacity
    ws_rooms = wb.create_sheet("Room Capacity")
    room_headers = [
        "Room No",
        "Rows",
        "Columns",
        "Seats per Column",
        "Block",
        "Floor",
        "Invigilator",
        "Invigilator 2",
    ]
    ws_rooms.append(room_headers)
    _style_header_row(ws_rooms, 1, len(room_headers))
    sample_rooms = [
        ["101", 6, 6, "", "Block A", "Ground Floor", "Prof. A. Sharma", "Prof. R. Verma"],
        ["102", 6, 6, "", "Block A", "Ground Floor", "Prof. S. Patel", "Prof. M. Joshi"],
        ["ED Hall", 6, 5, "6,6,5,5,4", "Block B", "First Floor", "Dr. N. Kulkarni", "Prof. K. Mehta"],
    ]
    for r_i, r_vals in enumerate(sample_rooms, start=2):
        for c_i, val in enumerate(r_vals, start=1):
            cell = ws_rooms.cell(row=r_i, column=c_i, value=val)
            cell.font = body_font
            cell.border = thin_border
    for i, w in enumerate([14, 10, 12, 20, 14, 16, 22, 22], start=1):
        ws_rooms.column_dimensions[get_column_letter(i)].width = w

    # Sheet 3: Student List
    ws_students = wb.create_sheet("Student List")
    student_headers = [
        "Roll No",
        "Student Name",
        "Branch",
        "Semester",
        "Subject",
        "Student Type",
    ]
    ws_students.append(student_headers)
    _style_header_row(ws_students, 1, len(student_headers))
    sample_students = [
        ["CE-001", "Aarav Mehta", "CE", "IV", "SUB-403", "Regular"],
        ["CE-002", "Bhavna Nair", "CE", "IV", "SUB-403", "Regular"],
        ["CE-003", "Chirag Desai", "CE", "IV", "SUB-403", "Ex-Student"],
        ["IT-001", "Diya Kapoor", "IT", "IV", "SUB-403", "Regular"],
        ["IT-002", "Eshan Verma", "IT", "IV", "SUB-403", "Regular"],
        ["IT-003", "Farah Khan", "IT", "IV", "SUB-403", "Regular"],
    ]
    for r_i, s_vals in enumerate(sample_students, start=2):
        for c_i, val in enumerate(s_vals, start=1):
            cell = ws_students.cell(row=r_i, column=c_i, value=val)
            cell.font = body_font
            cell.border = thin_border
    for i, w in enumerate([18, 26, 14, 12, 16, 16], start=1):
        ws_students.column_dimensions[get_column_letter(i)].width = w

    # Sheet 4: Instructions
    ws_inst = wb.create_sheet("Instructions")
    ws_inst.append(["Section", "Instruction"])
    _style_header_row(ws_inst, 1, 2)
    instructions = [
        ("Exam Details", "Fill institution, examination title, date, course/semester, and subject code. These appear on all three PDF reports."),
        ("Room Capacity", "List rooms in the exact order you want them allocated. Room No must be unique. Rows and Columns must be positive integers."),
        ("Seats per Column", "Leave blank for rectangular rooms (Rows × Columns). For irregular layouts, enter comma-separated counts matching Columns (e.g., 6,6,5,5,4)."),
        ("Invigilators", "Provide Invigilator (required if printing names) and optional Invigilator 2. Signature lines are automatically added to every Room Chart page."),
        ("Student List", "Roll No, Student Name, and Branch are mandatory. Roll No values must be unique. Student Type accepts 'Regular' or 'Ex-Student' (blank defaults to Regular)."),
        ("Seating Rules", "SeatWise automatically sorts each branch in ascending natural enrollment order and enforces strict checkerboard alternate seating (no horizontal or vertical same-branch adjacency)."),
        ("Seat Numbering", "Physical seats are numbered column-wise top-to-bottom. Irregular column heights use cumulative seat counts from preceding columns."),
    ]
    for r_i, (sec, msg) in enumerate(instructions, start=2):
        c1 = ws_inst.cell(row=r_i, column=1, value=sec)
        c2 = ws_inst.cell(row=r_i, column=2, value=msg)
        c1.font = bold_font
        c1.fill = sub_fill
        c2.font = body_font
        c2.alignment = Alignment(wrap_text=True, vertical="top")
        c1.border = thin_border
        c2.border = thin_border
        ws_inst.row_dimensions[r_i].height = 30
    ws_inst.column_dimensions["A"].width = 24
    ws_inst.column_dimensions["B"].width = 88

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
