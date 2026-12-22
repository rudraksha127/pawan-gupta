"""Tests for branch-wise random alternate seating (Single & Double Occupancy)."""

import pytest

from backend.allocator import AllocationError, allocate_seats
from backend.enrollment import natural_sort_key
from backend.models import ExamDetails, RoomConfig, StudentRecord


def _make_students(branch: str, roll_numbers: list[str], ex_indices: set[int] | None = None) -> list[StudentRecord]:
    ex = ex_indices or set()
    return [
        StudentRecord(
            roll_no=roll,
            student_name=f"{branch} Student {i + 1}",
            branch=branch,
            academic_year="2",
            semester="2",
            subject="M-2",
            student_type="Ex-Student" if i in ex else "Regular",
        )
        for i, roll in enumerate(roll_numbers)
    ]


def test_single_branch_checkerboard_within_parity_capacity():
    room = RoomConfig(room_no="101", rows=4, columns=4, seats_per_column=[4, 4, 4, 4], order_index=0)
    students = _make_students("IT", [f"IT-{i}" for i in range(1, 9)])
    master = allocate_seats(ExamDetails(), [room], students, occupancy=1, seed=2026)

    assert master.is_reconciled
    assert master.total_allocated_students == 8
    rolls = [s.student.roll_no for s in master.active_rooms[0].seats]
    assert rolls == [f"IT-{i}" for i in range(1, 9)]


def test_single_branch_fails_when_exceeding_alternate_capacity():
    room = RoomConfig(room_no="101", rows=4, columns=4, seats_per_column=[4, 4, 4, 4], order_index=0)
    students = _make_students("IT", [f"IT-{i}" for i in range(1, 10)])
    with pytest.raises(AllocationError):
        allocate_seats(ExamDetails(), [room], students, occupancy=1, seed=2026)


def test_double_occupancy_different_branches_per_desk_and_no_adjacent():
    rooms = [
        RoomConfig(room_no="101", rows=4, columns=4, seats_per_column=[4, 4, 4, 4], order_index=0),
        RoomConfig(room_no="102", rows=4, columns=4, seats_per_column=[4, 4, 4, 4], order_index=1),
    ]
    # 6 branches -> plenty of diversity for double occupancy + orthogonal separation
    students = []
    for br in ("CS", "IT", "CE", "ME", "EC", "AI"):
        students.extend(_make_students(br, [f"{br}-{i:02d}" for i in range(1, 9)]))

    master = allocate_seats(ExamDetails(), rooms, students, occupancy=2, seed=42)
    assert master.is_reconciled
    assert master.occupancy == 2
    assert master.total_allocated_students == 48

    for ra in master.active_rooms:
        for desk_list in ra.desk_lookup.values():
            branches_on_desk = [s.student.branch for s in desk_list]
            assert len(branches_on_desk) == len(set(branches_on_desk))  # no duplicate branch on same desk
        # Orthogonal check
        coords = {
            (s.row_index, s.col_index): {x.student.branch for x in ra.desk_lookup[f"{s.row_index}:{s.col_index}"]}
            for s in ra.seats
        }
        for (r, c), brs in coords.items():
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = coords.get((r + dr, c + dc))
                if nb:
                    assert not (brs & nb)


def test_reproducible_seed_and_randomized_interleaving():
    rooms = [
        RoomConfig(room_no="101", rows=4, columns=4, seats_per_column=[4, 4, 4, 4], order_index=0),
        RoomConfig(room_no="102", rows=4, columns=4, seats_per_column=[4, 4, 4, 4], order_index=1),
    ]
    students = []
    for br in ("CS", "IT", "CE", "ME"):
        students.extend(_make_students(br, [f"{br}-{i:02d}" for i in range(1, 8)]))

    m1 = allocate_seats(ExamDetails(), rooms, students, occupancy=1, seed=101)
    m2 = allocate_seats(ExamDetails(), rooms, students, occupancy=1, seed=101)
    m3 = allocate_seats(ExamDetails(), rooms, students, occupancy=1, seed=999)

    seq1 = [(ra.room.room_no, [(s.desk_number, s.student.roll_no) for s in ra.seats]) for ra in m1.active_rooms]
    seq2 = [(ra.room.room_no, [(s.desk_number, s.student.roll_no) for s in ra.seats]) for ra in m2.active_rooms]
    seq3 = [(ra.room.room_no, [(s.desk_number, s.student.roll_no) for s in ra.seats]) for ra in m3.active_rooms]

    assert seq1 == seq2  # reproducible with same seed
    assert seq1 != seq3  # genuinely different interleaving with different seed

    # Within every branch, order MUST remain strictly ascending in both seeds
    for master in (m1, m3):
        for br in ("CS", "IT", "CE", "ME"):
            rolls = [s.student.roll_no for ra in master.active_rooms for s in ra.seats if s.student.branch == br]
            assert rolls == sorted(rolls, key=natural_sort_key)


def test_irregular_room_layout_and_official_capacity():
    room = RoomConfig(
        room_no="236",
        rows=7,
        columns=6,
        seats_per_column=[5, 6, 6, 6, 7, 7],
        official_capacity=30,
        order_index=0,
    )
    assert room.grid_desk_count == 37
    assert room.capacity_for_occupancy(1) == 30  # capped by official_capacity
    assert room.capacity_for_occupancy(2) == 30  # still capped by official_capacity
