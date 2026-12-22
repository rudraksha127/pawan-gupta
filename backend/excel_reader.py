"""Excel workbook reader with safe normalization of harmless formatting artifacts."""

from __future__ import annotations

import datetime as _dt
import io
import re
from typing import Any

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from .models import (
    ExamDetails,
    ParsedWorkbook,
    RoomConfig,
    StudentRecord,
    StudentType,
    ValidationIssue,
)

# Known harmless Excel/XML export artifacts (escaped line breaks, tabs, NBSP, BOM, zero-width)
_ARTIFACT_RE = re.compile(r"(?:_x000D_|_x000A_|_x0009_|[\r\n\t\ufeff\u200b\u200c\u200d\xa0]+)")
_MULTI_SPACE_RE = re.compile(r"\s{2,}")


def _clean_header(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = _ARTIFACT_RE.sub(" ", text)
    text = _MULTI_SPACE_RE.sub(" ", text).strip().lower()
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    return text


def _cell_to_text(value: Any) -> str:
    """Convert cell value to plain text without altering meaningful identifiers."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value).strip()
    if isinstance(value, _dt.datetime):
        return value.strftime("%d %B %Y")
    if isinstance(value, _dt.date):
        return value.strftime("%d %B %Y")
    return str(value)


def normalize_identifier(value: Any) -> tuple[str, bool]:
    """Strip harmless line-break/whitespace export artifacts from identifiers.

    Returns (cleaned_value, had_artifact).
    Never modifies alphanumeric or punctuation characters of the actual identifier.
    """
    raw = _cell_to_text(value)
    if not raw:
        return "", False
    cleaned = _ARTIFACT_RE.sub("", raw).strip()
    had_artifact = cleaned != raw.strip() or ("\r" in raw or "\n" in raw or "_x000" in raw)
    return cleaned, had_artifact


def normalize_text(value: Any) -> str:
    raw = _cell_to_text(value)
    if not raw:
        return ""
    cleaned = _ARTIFACT_RE.sub(" ", raw)
    return _MULTI_SPACE_RE.sub(" ", cleaned).strip()


def _find_sheet(wb_sheetnames: list[str], candidates: tuple[str, ...]) -> str | None:
    norm_map = {_clean_header(name): name for name in wb_sheetnames}
    for cand in candidates:
        if cand in norm_map:
            return norm_map[cand]
    for norm_name, real_name in norm_map.items():
        for cand in candidates:
            if cand in norm_name:
                return real_name
    return None


def _find_header_row(
    ws: Worksheet,
    required_aliases: list[tuple[str, ...]],
    max_scan_rows: int = 10,
) -> tuple[int | None, dict[str, int]]:
    """Scan top rows to locate the header row matching required column aliases."""
    best_row: int | None = None
    best_map: dict[str, int] = {}
    best_hits = -1

    for row_idx in range(1, min(ws.max_row, max_scan_rows) + 1):
        row_headers: dict[int, str] = {}
        for col_idx in range(1, ws.max_column + 1):
            norm = _clean_header(ws.cell(row=row_idx, column=col_idx).value)
            if norm:
                row_headers[col_idx] = norm
        if not row_headers:
            continue

        matched: dict[str, int] = {}
        for alias_group in required_aliases:
            canonical = alias_group[0]
            for col_idx, norm in row_headers.items():
                if norm in alias_group:
                    matched[canonical] = col_idx
                    break
        hits = len(matched)
        if hits > best_hits:
            best_hits = hits
            best_row = row_idx
            best_map = matched
        if hits == len(required_aliases):
            return row_idx, matched

    if best_hits >= max(2, len(required_aliases) - 1):
        return best_row, best_map
    return None, {}


def _map_optional_headers(ws: Worksheet, header_row: int, alias_map: dict[str, tuple[str, ...]]) -> dict[str, int]:
    result: dict[str, int] = {}
    row_headers: dict[int, str] = {}
    for col_idx in range(1, ws.max_column + 1):
        norm = _clean_header(ws.cell(row=header_row, column=col_idx).value)
        if norm:
            row_headers[col_idx] = norm
    for canonical, aliases in alias_map.items():
        for col_idx, norm in row_headers.items():
            if norm in aliases:
                result[canonical] = col_idx
                break
    return result


def _parse_positive_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, float):
        if value.is_integer() and value > 0:
            return int(value)
        return None
    text = normalize_text(value)
    if not text:
        return None
    try:
        num = float(text)
        if num.is_integer() and num > 0:
            return int(num)
    except ValueError:
        return None
    return None


def _parse_seats_per_column(value: Any, rows: int, columns: int) -> tuple[list[int] | None, str | None, bool]:
    """Parse optional Seats per Column override.

    Accepts:
    - Blank/None -> [rows] * columns (no override)
    - Single positive int -> [n] * columns (override=True if n != rows)
    - Comma/semicolon/whitespace separated ints -> defines the physical column structure
      and overrides Rows and Columns per the SeatWise workbook specification.
    """
    raw = normalize_text(value)
    if not raw:
        return [rows] * columns, None, False

    tokens = [t for t in re.split(r"[,;/\s]+", raw) if t]
    parsed: list[int] = []
    for tok in tokens:
        val = _parse_positive_int(tok)
        if val is None:
            return None, f"Invalid Seats per Column value '{tok}'. All entries must be positive integers.", False
        parsed.append(val)

    if len(parsed) == 1:
        return [parsed[0]] * columns, None, parsed[0] != rows

    overridden = (len(parsed) != columns) or (max(parsed) != rows)
    return parsed, None, overridden


def _normalize_student_type(value: Any) -> tuple[StudentType | None, str]:
    raw = normalize_text(value)
    if not raw:
        return "Regular", ""
    low = re.sub(r"[\s_-]+", " ", raw).strip().lower()
    if low in ("regular", "reg", "r"):
        return "Regular", ""
    if low in ("ex student", "ex", "exstudent", "external", "backlog", "atkt", "repeater"):
        return "Ex-Student", ""
    return None, raw


def _parse_exam_details(ws: Worksheet) -> ExamDetails:
    details = ExamDetails()
    field_aliases: dict[str, tuple[str, ...]] = {
        "institution_name": ("institution name", "college name", "institute name", "institution"),
        "institution_code": ("institution code", "college code", "institute code", "inst code"),
        "examination_title": ("examination title", "exam title", "examination", "exam name", "title"),
        "examination_date": ("examination date", "exam date", "date"),
        "course_and_semester": (
            "course and semester",
            "course semester",
            "course sem",
            "semester",
            "course",
            "programme and semester",
        ),
        "subject_code": ("subject code", "paper code", "sub code", "subject"),
    }
    found: dict[str, str] = {}
    for row_idx in range(1, ws.max_row + 1):
        label = _clean_header(ws.cell(row=row_idx, column=1).value)
        if not label:
            continue
        val = normalize_text(ws.cell(row=row_idx, column=2).value)
        for field_name, aliases in field_aliases.items():
            if label in aliases and field_name not in found:
                found[field_name] = val
                break

    for field_name, val in found.items():
        setattr(details, field_name, val)
    return details


def read_excel_workbook(file_bytes: bytes, filename: str) -> ParsedWorkbook:
    """Read and normalize an uploaded .xlsx workbook into structured data + initial issues."""
    issues: list[ValidationIssue] = []

    if not filename.lower().endswith(".xlsx"):
        issues.append(
            ValidationIssue(
                severity="error",
                code="INVALID_FILE_TYPE",
                message="Only .xlsx Excel workbooks are supported.",
            )
        )
        return ParsedWorkbook(filename=filename, issues=issues)

    try:
        wb = load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=False)
    except Exception as exc:
        issues.append(
            ValidationIssue(
                severity="error",
                code="WORKBOOK_READ_ERROR",
                message=f"Could not read the Excel workbook. Ensure it is a valid .xlsx file. ({exc})",
            )
        )
        return ParsedWorkbook(filename=filename, issues=issues)

    sheetnames = list(wb.sheetnames)
    result = ParsedWorkbook(filename=filename, detected_sheets=sheetnames)

    # 1. Exam Details (optional in legacy templates, recommended)
    exam_sheet_name = _find_sheet(sheetnames, ("exam details", "examination details", "exam info"))
    if exam_sheet_name:
        result.exam_details = _parse_exam_details(wb[exam_sheet_name])
    else:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="MISSING_EXAM_DETAILS_SHEET",
                message=(
                    "Sheet 'Exam Details' was not found. Default blank headers will be used "
                    "on generated PDF reports unless you add an 'Exam Details' sheet."
                ),
            )
        )

    # 2. Room Capacity (mandatory)
    room_sheet_name = _find_sheet(sheetnames, ("room capacity", "rooms", "room list", "room configuration"))
    if not room_sheet_name:
        issues.append(
            ValidationIssue(
                severity="error",
                code="MISSING_ROOM_SHEET",
                message="Required sheet 'Room Capacity' was not found in the workbook.",
            )
        )
    else:
        _read_rooms(wb[room_sheet_name], room_sheet_name, result.rooms, issues)

    # 3. Student List (mandatory)
    student_sheet_name = _find_sheet(sheetnames, ("student list", "students", "candidate list", "candidates"))
    if not student_sheet_name:
        issues.append(
            ValidationIssue(
                severity="error",
                code="MISSING_STUDENT_SHEET",
                message="Required sheet 'Student List' was not found in the workbook.",
            )
        )
    else:
        _read_students(wb[student_sheet_name], student_sheet_name, result.students, issues)

    result.issues = issues
    return result


def _read_rooms(
    ws: Worksheet,
    sheet_name: str,
    rooms_out: list[RoomConfig],
    issues: list[ValidationIssue],
) -> None:
    required_aliases = [
        ("room no", "room number", "room", "room id"),
        ("rows", "row", "row count", "no of rows"),
        ("columns", "column", "cols", "col count", "no of columns"),
    ]
    header_row, col_map = _find_header_row(ws, required_aliases)
    if header_row is None:
        issues.append(
            ValidationIssue(
                severity="error",
                code="ROOM_HEADERS_NOT_FOUND",
                sheet=sheet_name,
                message=(
                    f"Could not find required headers (Room No, Rows, Columns) in sheet '{sheet_name}'."
                ),
            )
        )
        return

    missing_req = [a[0] for a in required_aliases if a[0] not in col_map]
    if missing_req:
        issues.append(
            ValidationIssue(
                severity="error",
                code="ROOM_MISSING_COLUMNS",
                sheet=sheet_name,
                message=f"Missing required column(s) in '{sheet_name}': {', '.join(missing_req)}.",
            )
        )
        return

    opt_map = _map_optional_headers(
        ws,
        header_row,
        {
            "seats_per_column": ("seats per column", "seat per column", "column capacities", "column heights", "seats per col"),
            "available_desks": ("available desk count", "available desks", "desk count", "desks", "no of desks"),
            "official_capacity": ("official capacity", "max capacity", "official room capacity", "room capacity"),
            "block": ("block", "building", "wing"),
            "floor": ("floor", "level"),
            "invigilator_1": ("invigilator", "invigilator 1", "first invigilator", "invigilator name", "invigilator i"),
            "invigilator_2": ("invigilator 2", "second invigilator", "invigilator ii", "co invigilator", "assistant invigilator"),
        },
    )

    order_idx = 0
    for r_idx in range(header_row + 1, ws.max_row + 1):
        room_no_raw = ws.cell(row=r_idx, column=col_map["room no"]).value
        rows_raw = ws.cell(row=r_idx, column=col_map["rows"]).value
        cols_raw = ws.cell(row=r_idx, column=col_map["columns"]).value
        if room_no_raw is None and rows_raw is None and cols_raw is None:
            continue

        room_no, _ = normalize_identifier(room_no_raw)
        if not room_no:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="ROOM_NO_MISSING",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Room No",
                    message=f"Row {r_idx}: Room No is missing.",
                )
            )
            continue

        rows_val = _parse_positive_int(rows_raw)
        cols_val = _parse_positive_int(cols_raw)
        if rows_val is None:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="ROOM_INVALID_ROWS",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Rows",
                    message=f"Row {r_idx} (Room {room_no}): Rows must be a positive integer (got '{_cell_to_text(rows_raw)}').",
                )
            )
            continue
        if cols_val is None:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="ROOM_INVALID_COLUMNS",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Columns",
                    message=f"Row {r_idx} (Room {room_no}): Columns must be a positive integer (got '{_cell_to_text(cols_raw)}').",
                )
            )
            continue

        spc_raw = ws.cell(row=r_idx, column=opt_map["seats_per_column"]).value if "seats_per_column" in opt_map else None
        col_heights, spc_err, spc_overridden = _parse_seats_per_column(spc_raw, rows_val, cols_val)
        if spc_err or col_heights is None:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="ROOM_INVALID_SEATS_PER_COLUMN",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Seats per Column",
                    message=f"Row {r_idx} (Room {room_no}): {spc_err}",
                )
            )
            continue

        effective_cols = len(col_heights)
        effective_rows = max(col_heights)
        if spc_overridden:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="ROOM_LAYOUT_OVERRIDDEN",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Seats per Column",
                    message=(
                        f"Row {r_idx} (Room {room_no}): Seats per Column ({', '.join(str(x) for x in col_heights)}) "
                        f"overrode Rows={rows_val}, Columns={cols_val} → "
                        f"{effective_cols} columns, max {effective_rows} rows ({sum(col_heights)} seats)."
                    ),
                )
            )

        avail_desks = (
            _parse_positive_int(ws.cell(row=r_idx, column=opt_map["available_desks"]).value)
            if "available_desks" in opt_map
            else None
        )
        official_cap = (
            _parse_positive_int(ws.cell(row=r_idx, column=opt_map["official_capacity"]).value)
            if "official_capacity" in opt_map
            else None
        )
        block = normalize_text(ws.cell(row=r_idx, column=opt_map["block"]).value) if "block" in opt_map else ""
        floor = normalize_text(ws.cell(row=r_idx, column=opt_map["floor"]).value) if "floor" in opt_map else ""
        inv1 = normalize_text(ws.cell(row=r_idx, column=opt_map["invigilator_1"]).value) if "invigilator_1" in opt_map else ""
        inv2 = normalize_text(ws.cell(row=r_idx, column=opt_map["invigilator_2"]).value) if "invigilator_2" in opt_map else ""

        rooms_out.append(
            RoomConfig(
                room_no=room_no,
                rows=effective_rows,
                columns=effective_cols,
                seats_per_column=col_heights,
                available_desk_count=avail_desks,
                official_capacity=official_cap,
                block=block,
                floor=floor,
                invigilator_1=inv1,
                invigilator_2=inv2,
                source_row=r_idx,
                order_index=order_idx,
            )
        )
        order_idx += 1


def _read_students(
    ws: Worksheet,
    sheet_name: str,
    students_out: list[StudentRecord],
    issues: list[ValidationIssue],
) -> None:
    required_aliases = [
        ("roll no", "roll number", "enrollment no", "enrollment number", "enrolment no", "enrolment number", "roll"),
        ("student name", "name", "candidate name", "student"),
        ("branch", "department", "dept", "stream", "discipline", "branch code"),
    ]
    header_row, col_map = _find_header_row(ws, required_aliases)
    if header_row is None:
        issues.append(
            ValidationIssue(
                severity="error",
                code="STUDENT_HEADERS_NOT_FOUND",
                sheet=sheet_name,
                message=(
                    f"Could not find required headers (Roll No, Student Name, Branch) in sheet '{sheet_name}'."
                ),
            )
        )
        return

    missing_req = [a[0] for a in required_aliases if a[0] not in col_map]
    if missing_req:
        issues.append(
            ValidationIssue(
                severity="error",
                code="STUDENT_MISSING_COLUMNS",
                sheet=sheet_name,
                message=f"Missing required column(s) in '{sheet_name}': {', '.join(missing_req)}.",
            )
        )
        return

    opt_map = _map_optional_headers(
        ws,
        header_row,
        {
            "academic_year": ("academic year", "year", "yr"),
            "semester": ("semester", "sem"),
            "subject": ("subject", "subject code", "paper", "paper code"),
            "student_type": ("student type", "type", "category", "regular ex", "status"),
        },
    )

    artifact_count = 0
    default_type_count = 0

    for r_idx in range(header_row + 1, ws.max_row + 1):
        roll_raw = ws.cell(row=r_idx, column=col_map["roll no"]).value
        name_raw = ws.cell(row=r_idx, column=col_map["student name"]).value
        branch_raw = ws.cell(row=r_idx, column=col_map["branch"]).value

        # Skip completely empty trailing rows
        if roll_raw is None and name_raw is None and branch_raw is None:
            continue

        roll_no, had_artifact = normalize_identifier(roll_raw)
        student_name = normalize_text(name_raw)
        branch = normalize_text(branch_raw)

        if had_artifact:
            artifact_count += 1

        if not roll_no:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="STUDENT_ROLL_MISSING",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Roll No",
                    message=f"Row {r_idx}: Enrollment / Roll No is missing (Student: '{student_name or 'unknown'}').",
                )
            )
            continue

        if not student_name:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="STUDENT_NAME_MISSING",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Student Name",
                    message=f"Row {r_idx} (Roll {roll_no}): Student Name is missing.",
                )
            )
            continue

        if not branch:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="STUDENT_BRANCH_MISSING",
                    sheet=sheet_name,
                    row=r_idx,
                    field="Branch",
                    message=f"Row {r_idx} (Roll {roll_no}): Branch is missing.",
                )
            )
            continue

        academic_year = normalize_text(ws.cell(row=r_idx, column=opt_map["academic_year"]).value) if "academic_year" in opt_map else ""
        semester = normalize_text(ws.cell(row=r_idx, column=opt_map["semester"]).value) if "semester" in opt_map else ""
        subject = normalize_text(ws.cell(row=r_idx, column=opt_map["subject"]).value) if "subject" in opt_map else ""

        student_type: StudentType = "Regular"
        if "student_type" in opt_map:
            raw_type_cell = ws.cell(row=r_idx, column=opt_map["student_type"]).value
            parsed_type, bad_raw = _normalize_student_type(raw_type_cell)
            if parsed_type is None:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="STUDENT_TYPE_INVALID",
                        sheet=sheet_name,
                        row=r_idx,
                        field="Student Type",
                        message=(
                            f"Row {r_idx} (Roll {roll_no}): Invalid Student Type '{bad_raw}'. "
                            "Expected 'Regular' or 'Ex-Student'."
                        ),
                    )
                )
                continue
            if not normalize_text(raw_type_cell):
                default_type_count += 1
            student_type = parsed_type

        students_out.append(
            StudentRecord(
                roll_no=roll_no,
                student_name=student_name,
                branch=branch,
                academic_year=academic_year or semester,
                semester=semester,
                subject=subject,
                student_type=student_type,
                source_row=r_idx,
                raw_roll_no=_cell_to_text(roll_raw) if had_artifact else None,
            )
        )

    if artifact_count > 0:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="ENROLLMENT_ARTIFACTS_CLEANED",
                sheet=sheet_name,
                message=(
                    f"Cleaned harmless formatting/line-break artifacts from {artifact_count} "
                    "enrollment number cell(s) without altering actual identifiers."
                ),
            )
        )

    if default_type_count > 0:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="DEFAULT_STUDENT_TYPE_APPLIED",
                sheet=sheet_name,
                message=f"Defaulted Student Type to 'Regular' for {default_type_count} blank cell(s).",
            )
        )
