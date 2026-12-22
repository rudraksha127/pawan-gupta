"""Pydantic models shared across reading, validation, allocation, and PDF reporting."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal["error", "warning"]
StudentType = Literal["Regular", "Ex-Student"]
OccupancyMode = Literal[1, 2]


class ValidationIssue(BaseModel):
    severity: Severity
    code: str
    message: str
    sheet: str | None = None
    row: int | None = None
    field: str | None = None


class ExamDetails(BaseModel):
    institution_name: str = ""
    institution_code: str = ""
    examination_title: str = ""
    examination_date: str = ""
    course_and_semester: str = ""
    subject_code: str = ""


class RoomConfig(BaseModel):
    room_no: str
    rows: int
    columns: int
    seats_per_column: list[int]
    available_desk_count: int | None = None
    official_capacity: int | None = None
    block: str = ""
    floor: str = ""
    invigilator_1: str = ""
    invigilator_2: str = ""
    source_row: int = 0
    order_index: int = 0

    @property
    def grid_desk_count(self) -> int:
        return sum(self.seats_per_column)

    @property
    def active_desk_count(self) -> int:
        if self.available_desk_count is not None:
            return min(self.grid_desk_count, self.available_desk_count)
        return self.grid_desk_count

    @property
    def effective_capacity(self) -> int:
        return self.capacity_for_occupancy(1)

    def capacity_for_occupancy(self, occupancy: int) -> int:
        cap = self.active_desk_count * occupancy
        if self.official_capacity is not None:
            return min(cap, self.official_capacity)
        return cap

    @property
    def max_rows(self) -> int:
        return max(self.seats_per_column) if self.seats_per_column else 0

    @property
    def parity_capacity(self) -> tuple[int, int]:
        """Return (parity_0_count, parity_1_count) on the physical desk grid."""
        p0 = 0
        p1 = 0
        for c, height in enumerate(self.seats_per_column):
            for r in range(height):
                if (r + c) % 2 == 0:
                    p0 += 1
                else:
                    p1 += 1
        return p0, p1

    def desk_number(self, row_index: int, col_index: int) -> int:
        """Column-wise desk numbering respecting irregular column heights."""
        return sum(self.seats_per_column[:col_index]) + row_index + 1

    def seat_number(self, row_index: int, col_index: int) -> int:
        return self.desk_number(row_index, col_index)


class StudentRecord(BaseModel):
    roll_no: str
    student_name: str
    branch: str
    academic_year: str = ""
    semester: str = ""
    subject: str = ""
    student_type: StudentType = "Regular"
    source_row: int = 0
    raw_roll_no: str | None = None


class ParsedWorkbook(BaseModel):
    filename: str
    exam_details: ExamDetails = Field(default_factory=ExamDetails)
    rooms: list[RoomConfig] = Field(default_factory=list)
    students: list[StudentRecord] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)
    detected_sheets: list[str] = Field(default_factory=list)


class SeatedStudent(BaseModel):
    seat_number: int
    desk_number: int
    desk_slot: int = 0  # 0 = Left/Single (A), 1 = Right (B)
    row_index: int
    col_index: int
    parity: int
    student: StudentRecord


class RoomAllocation(BaseModel):
    room: RoomConfig
    occupancy: int = 1
    seats: list[SeatedStudent] = Field(default_factory=list)
    # Keyed by "r:c" -> list of SeatedStudent (1 in single mode, up to 2 in double mode)
    desk_lookup: dict[str, list[SeatedStudent]] = Field(default_factory=dict)
    branch_counts: dict[str, int] = Field(default_factory=dict)

    @property
    def student_count(self) -> int:
        return len(self.seats)


class RoomSummaryRow(BaseModel):
    branch: str
    student_type: StudentType
    enrollment_range: str
    roll_numbers: list[str]
    count: int
    room_no: str
    block: str
    floor: str


class BoardSummaryRow(BaseModel):
    branch: str
    branch_code: str
    room_counts: dict[str, int]
    total: int


class BranchDistributionRow(BaseModel):
    branch: str
    students: int
    rooms: int
    status: str = "Allocated"


class AllocationCheck(BaseModel):
    label: str
    passed: bool


class MasterAllocation(BaseModel):
    exam_details: ExamDetails
    occupancy: int = 1
    seed: int = 2026
    active_rooms: list[RoomAllocation]
    all_rooms_count: int
    total_input_students: int
    total_allocated_students: int
    total_effective_capacity: int
    branches: list[str]
    branch_distribution: list[BranchDistributionRow] = Field(default_factory=list)
    verification_checks: list[AllocationCheck] = Field(default_factory=list)
    room_summary_rows: list[RoomSummaryRow]
    branch_totals: dict[str, int]
    board_rows: list[BoardSummaryRow]
    board_room_totals: dict[str, int]
    grand_total: int
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def is_reconciled(self) -> bool:
        room_chart_total = sum(r.student_count for r in self.active_rooms)
        room_summary_total = sum(r.count for r in self.room_summary_rows)
        board_total = sum(r.total for r in self.board_rows)
        return (
            self.total_input_students
            == self.total_allocated_students
            == room_chart_total
            == room_summary_total
            == board_total
            == self.grand_total
        )


class RoomSummaryInfo(BaseModel):
    room_no: str
    rows: int
    columns: int
    seats_per_column: list[int]
    active_desk_count: int
    official_capacity: int | None = None
    effective_capacity: int
    double_capacity: int
    parity_0_capacity: int
    parity_1_capacity: int
    max_parity_capacity: int
    block: str = ""
    floor: str = ""
    invigilator_1: str = ""
    invigilator_2: str = ""
    order_index: int = 0
    is_irregular: bool = False


class BranchSummaryInfo(BaseModel):
    branch: str
    total: int
    regular: int
    ex_student: int
    first_roll: str = ""
    last_roll: str = ""


class ValidationSummary(BaseModel):
    valid: bool
    filename: str
    student_count: int
    branch_count: int
    branches: list[str]
    branch_breakdown: list[BranchSummaryInfo] = Field(default_factory=list)
    room_count: int
    total_desks: int = 0
    total_capacity: int
    double_capacity: int = 0
    max_single_branch_count: int
    max_single_branch_name: str
    max_parity_capacity: int
    exam_details: ExamDetails
    rooms: list[RoomSummaryInfo] = Field(default_factory=list)
    errors: list[ValidationIssue]
    warnings: list[ValidationIssue]
    detected_sheets: list[str]
