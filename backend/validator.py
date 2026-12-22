"""Input validator producing structured errors, warnings, and summary metrics."""

from __future__ import annotations

from collections import Counter, defaultdict

from .enrollment import natural_sort_key
from .models import (
    BranchSummaryInfo,
    ParsedWorkbook,
    RoomSummaryInfo,
    ValidationIssue,
    ValidationSummary,
)


def validate_workbook(parsed: ParsedWorkbook) -> ValidationSummary:
    """Validate parsed rooms, students, duplicates, consistency, and capacities."""
    issues: list[ValidationIssue] = list(parsed.issues)

    # 1. Duplicate Room Numbers
    seen_rooms: dict[str, int] = {}
    for room in parsed.rooms:
        key = room.room_no.strip().upper()
        if key in seen_rooms:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="DUPLICATE_ROOM_NO",
                    sheet="Room Capacity",
                    row=room.source_row,
                    field="Room No",
                    message=(
                        f"Duplicate Room No '{room.room_no}' (first seen on row {seen_rooms[key]}, "
                        f"repeated on row {room.source_row})."
                    ),
                )
            )
        else:
            seen_rooms[key] = room.source_row

    # 2. Check at least one room and one student if sheets were readable
    has_room_sheet_err = any(
        i.code in ("INVALID_FILE_TYPE", "WORKBOOK_READ_ERROR", "MISSING_ROOM_SHEET", "ROOM_HEADERS_NOT_FOUND")
        for i in issues
    )
    has_student_sheet_err = any(
        i.code in ("INVALID_FILE_TYPE", "WORKBOOK_READ_ERROR", "MISSING_STUDENT_SHEET", "STUDENT_HEADERS_NOT_FOUND")
        for i in issues
    )

    if not has_room_sheet_err and not parsed.rooms:
        issues.append(
            ValidationIssue(
                severity="error",
                code="NO_ROOMS_FOUND",
                sheet="Room Capacity",
                message="No valid room records were found in 'Room Capacity'.",
            )
        )

    if not has_student_sheet_err and not parsed.students:
        issues.append(
            ValidationIssue(
                severity="error",
                code="NO_STUDENTS_FOUND",
                sheet="Student List",
                message="No valid student records were found in 'Student List'.",
            )
        )

    # 3. Duplicate Roll / Enrollment Numbers
    seen_rolls: dict[str, int] = {}
    for student in parsed.students:
        key = student.roll_no.strip().upper()
        if key in seen_rolls:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="DUPLICATE_ROLL_NO",
                    sheet="Student List",
                    row=student.source_row,
                    field="Roll No",
                    message=(
                        f"Duplicate Roll No '{student.roll_no}' (first seen on row {seen_rolls[key]}, "
                        f"repeated on row {student.source_row})."
                    ),
                )
            )
        else:
            seen_rolls[key] = student.source_row

    # 4. Branch counts & invalid branch checks
    branch_counts = Counter(s.branch for s in parsed.students)
    branches = sorted(branch_counts.keys())

    # 5. Consistency warnings for Semester and Subject
    semesters = sorted({s.semester for s in parsed.students if s.semester})
    subjects = sorted({s.subject for s in parsed.students if s.subject})
    if len(semesters) > 1:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="INCONSISTENT_SEMESTERS",
                sheet="Student List",
                message=f"Multiple semester values detected in Student List: {', '.join(semesters)}.",
            )
        )
    if len(subjects) > 1:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="INCONSISTENT_SUBJECTS",
                sheet="Student List",
                message=f"Multiple subject values detected in Student List: {', '.join(subjects)}.",
            )
        )

    # Per-branch semester inconsistency check (more specific)
    branch_sems: dict[str, set[str]] = defaultdict(set)
    for s in parsed.students:
        if s.semester:
            branch_sems[s.branch].add(s.semester)
    for br, sems in sorted(branch_sems.items()):
        if len(sems) > 1:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="BRANCH_MIXED_SEMESTERS",
                    sheet="Student List",
                    message=f"Branch '{br}' contains mixed semesters: {', '.join(sorted(sems))}.",
                )
            )

    # 6. Desk & Occupancy capacity metrics
    total_desks = sum(r.active_desk_count for r in parsed.rooms)
    total_capacity = sum(r.capacity_for_occupancy(1) for r in parsed.rooms)
    double_capacity = sum(r.capacity_for_occupancy(2) for r in parsed.rooms)
    total_students = len(parsed.students)
    if parsed.rooms and total_students > double_capacity:
        shortage = total_students - double_capacity
        issues.append(
            ValidationIssue(
                severity="error",
                code="INSUFFICIENT_TOTAL_CAPACITY",
                message=(
                    f"Insufficient room capacity even in Double Occupancy mode: {total_students} students "
                    f"require seats, but max capacity across {len(parsed.rooms)} room(s) is "
                    f"{double_capacity} (shortage: {shortage} seat(s))."
                ),
            )
        )

    # 7. Alternate-seat (desk adjacency) capacity summary
    max_parity_capacity = sum(max(r.parity_capacity) for r in parsed.rooms)
    max_branch_name = ""
    max_branch_count = 0
    if branch_counts:
        max_branch_name, max_branch_count = max(
            branch_counts.items(), key=lambda kv: (kv[1], kv[0])
        )
        if parsed.rooms and max_branch_count > max_parity_capacity:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="DOMINANT_BRANCH_WARNING",
                    message=(
                        f"Branch '{max_branch_name}' has {max_branch_count} students, which exceeds "
                        f"the single-parity desk count ({max_parity_capacity}). Alternate seating may "
                        "require additional rooms or adjusted branch distribution."
                    ),
                )
            )

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]

    room_infos = [
        RoomSummaryInfo(
            room_no=r.room_no,
            rows=r.rows,
            columns=r.columns,
            seats_per_column=r.seats_per_column,
            active_desk_count=r.active_desk_count,
            official_capacity=r.official_capacity,
            effective_capacity=r.capacity_for_occupancy(1),
            double_capacity=r.capacity_for_occupancy(2),
            parity_0_capacity=r.parity_capacity[0],
            parity_1_capacity=r.parity_capacity[1],
            max_parity_capacity=max(r.parity_capacity),
            block=r.block,
            floor=r.floor,
            invigilator_1=r.invigilator_1,
            invigilator_2=r.invigilator_2,
            order_index=r.order_index,
            is_irregular=(len(set(r.seats_per_column)) > 1 or r.seats_per_column[0] != r.rows),
        )
        for r in parsed.rooms
    ]

    # Build detailed per-branch breakdown for operator comparison
    by_branch_students: dict[str, list] = defaultdict(list)
    for s in parsed.students:
        by_branch_students[s.branch].append(s)
    branch_breakdown = []
    for br in branches:
        st_list = by_branch_students[br]
        ordered_rolls = sorted((s.roll_no for s in st_list), key=natural_sort_key)
        reg_cnt = sum(1 for s in st_list if s.student_type == "Regular")
        ex_cnt = sum(1 for s in st_list if s.student_type == "Ex-Student")
        branch_breakdown.append(
            BranchSummaryInfo(
                branch=br,
                total=len(st_list),
                regular=reg_cnt,
                ex_student=ex_cnt,
                first_roll=ordered_rolls[0] if ordered_rolls else "",
                last_roll=ordered_rolls[-1] if ordered_rolls else "",
            )
        )

    return ValidationSummary(
        valid=len(errors) == 0,
        filename=parsed.filename,
        student_count=total_students,
        branch_count=len(branches),
        branches=branches,
        branch_breakdown=branch_breakdown,
        room_count=len(parsed.rooms),
        total_desks=total_desks,
        total_capacity=total_capacity,
        double_capacity=double_capacity,
        max_single_branch_count=max_branch_count,
        max_single_branch_name=max_branch_name,
        max_parity_capacity=max_parity_capacity,
        exam_details=parsed.exam_details,
        rooms=room_infos,
        errors=errors,
        warnings=warnings,
        detected_sheets=parsed.detected_sheets,
    )
