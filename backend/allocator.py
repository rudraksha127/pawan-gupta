"""Branch-wise random alternate seating allocation engine (Single & Double Occupancy).

Rules enforced strictly:
1. Within each branch, students remain in ascending natural enrollment number order.
2. Across desks, branches are interleaved randomly using a reproducible random seed
   (never a rigid fixed branch pattern like CS -> IT -> AIML).
3. No two students of the same branch sit on horizontally or vertically adjacent desks.
4. In double occupancy (2 students per desk), the two students on the same desk MUST
   belong to different branches.
5. Respects available desk count and any separately defined official room capacity.
6. Verifies all invariants post-allocation; never silently relaxes rules.
"""

from __future__ import annotations

import random
from collections import defaultdict, deque

from .enrollment import format_enrollment_ranges, natural_sort_key
from .models import (
    AllocationCheck,
    BoardSummaryRow,
    BranchDistributionRow,
    ExamDetails,
    MasterAllocation,
    RoomAllocation,
    RoomConfig,
    RoomSummaryRow,
    SeatedStudent,
    StudentRecord,
    StudentType,
)


class AllocationError(Exception):
    """Raised when a valid allocation cannot be produced without breaking rules."""

    def __init__(self, message: str, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or [message]


def _derive_branch_code(branch: str) -> str:
    stripped = branch.strip()
    if len(stripped) <= 10:
        return stripped.upper()
    parts = [p for p in stripped.replace("-", " ").split() if p]
    if len(parts) > 1:
        initials = "".join(p[0].upper() for p in parts if p[0].isalnum())
        if len(initials) >= 2:
            return initials[:8]
    return stripped[:8].upper()


def _pick_branch_weighted(
    eligible: list[str],
    queues: dict[str, deque[StudentRecord]],
    rng: random.Random,
) -> str:
    """Pick an eligible branch randomly, weighted by remaining queue size.

    This avoids rigid round-robin patterns while naturally prioritizing larger
    branches so they do not get stranded at the end without alternate neighbors.
    """
    if len(eligible) == 1:
        return eligible[0]

    total_rem = sum(len(q) for q in queues.values())
    # Guard: if one eligible branch holds >= half of all remaining students,
    # prioritize it immediately so alternate spacing stays feasible.
    urgent = [b for b in eligible if len(queues[b]) * 2 >= total_rem]
    if urgent:
        return rng.choice(urgent) if len(urgent) > 1 else urgent[0]

    weights = [len(queues[b]) ** 1.25 for b in eligible]
    return rng.choices(eligible, weights=weights, k=1)[0]


def _desk_coordinates_column_major(room: RoomConfig) -> list[tuple[int, int, int]]:
    """Return up to `active_desk_count` desks as (desk_no, row_idx, col_idx)."""
    coords: list[tuple[int, int, int]] = []
    limit = room.active_desk_count
    desk_no = 1
    for col_idx, col_height in enumerate(room.seats_per_column):
        for row_idx in range(col_height):
            if len(coords) >= limit:
                return coords
            coords.append((desk_no, row_idx, col_idx))
            desk_no += 1
    return coords


def allocate_seats(
    exam_details: ExamDetails,
    rooms: list[RoomConfig],
    students: list[StudentRecord],
    occupancy: int = 1,
    seed: int = 2026,
) -> MasterAllocation:
    """Allocate students across physical classroom desks with branch-wise random interleaving."""
    if occupancy not in (1, 2):
        raise AllocationError(f"Invalid occupancy mode ({occupancy}). Choose 1 (Single) or 2 (Double).")
    if not rooms:
        raise AllocationError("Cannot allocate seats: no rooms are selected.")
    if not students:
        raise AllocationError("Cannot allocate seats: no students are present.")

    ordered_rooms = sorted(rooms, key=lambda r: r.order_index)
    total_effective_capacity = sum(r.capacity_for_occupancy(occupancy) for r in ordered_rooms)

    if len(students) > total_effective_capacity:
        shortage = len(students) - total_effective_capacity
        mode_label = "Single Occupancy (1/desk)" if occupancy == 1 else "Double Occupancy (2/desk)"
        raise AllocationError(
            f"Insufficient room capacity for {mode_label}: {len(students)} students require seats, "
            f"but selected capacity across {len(ordered_rooms)} room(s) is {total_effective_capacity} "
            f"(shortage: {shortage} seat(s))."
        )

    # Group by branch and keep EVERY branch strictly sorted in natural ascending enrollment order
    branch_groups: dict[str, list[StudentRecord]] = defaultdict(list)
    for student in students:
        branch_groups[student.branch].append(student)

    branches = sorted(branch_groups.keys())
    queues: dict[str, deque[StudentRecord]] = {
        br: deque(sorted(branch_groups[br], key=lambda s: natural_sort_key(s.roll_no)))
        for br in branches
    }

    rng = random.Random(seed)
    active_rooms: list[RoomAllocation] = []

    for room in ordered_rooms:
        if not any(queues[b] for b in branches):
            break

        room_cap = room.capacity_for_occupancy(occupancy)
        desk_coords = _desk_coordinates_column_major(room)

        desk_branches: dict[tuple[int, int], set[str]] = {}
        desk_lookup: dict[str, list[SeatedStudent]] = {}
        room_seats: list[SeatedStudent] = []
        branch_counts: dict[str, int] = defaultdict(int)

        placed_in_room = 0
        # For each desk in physical column-major order, fill up to `occupancy` slots
        for desk_no, row_idx, col_idx in desk_coords:
            if placed_in_room >= room_cap:
                break
            if not any(queues[b] for b in branches):
                break

            # Collect branches occupying any orthogonally adjacent desk
            neighbor_forbidden: set[str] = set()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb = desk_branches.get((row_idx + dr, col_idx + dc))
                if nb:
                    neighbor_forbidden.update(nb)

            this_desk_branches: set[str] = set()
            this_desk_students: list[SeatedStudent] = []

            for slot in range(occupancy):
                if placed_in_room >= room_cap:
                    break
                forbidden = neighbor_forbidden | this_desk_branches
                eligible = [b for b in branches if queues[b] and b not in forbidden]
                if not eligible:
                    # Leave this slot empty rather than breaking adjacency or same-desk rule
                    continue

                chosen_branch = _pick_branch_weighted(eligible, queues, rng)
                student = queues[chosen_branch].popleft()
                seat_no = desk_no if occupancy == 1 else (desk_no - 1) * 2 + slot + 1

                seated = SeatedStudent(
                    seat_number=seat_no,
                    desk_number=desk_no,
                    desk_slot=slot,
                    row_index=row_idx,
                    col_index=col_idx,
                    parity=(row_idx + col_idx) % 2,
                    student=student,
                )
                this_desk_branches.add(chosen_branch)
                this_desk_students.append(seated)
                room_seats.append(seated)
                branch_counts[chosen_branch] += 1
                placed_in_room += 1

            if this_desk_students:
                desk_branches[(row_idx, col_idx)] = this_desk_branches
                desk_lookup[f"{row_idx}:{col_idx}"] = this_desk_students

        if room_seats:
            room_seats.sort(key=lambda s: (s.desk_number, s.desk_slot))
            active_rooms.append(
                RoomAllocation(
                    room=room,
                    occupancy=occupancy,
                    seats=room_seats,
                    desk_lookup=desk_lookup,
                    branch_counts=dict(sorted(branch_counts.items())),
                )
            )

    # Check if any students remain unallocated
    unallocated = {b: len(queues[b]) for b in branches if queues[b]}
    if unallocated:
        details = [
            f"Branch '{b}': {cnt} student(s) could not be seated without violating adjacency or same-desk rules"
            for b, cnt in sorted(unallocated.items())
        ]
        raise AllocationError(
            "Unable to allocate all students while preserving alternate branch seating "
            f"in {'Single' if occupancy == 1 else 'Double'} Occupancy mode. "
            + "; ".join(details)
            + ". Try adding more rooms or switching occupancy mode.",
            details=details,
        )

    room_summary_rows, branch_totals = _build_room_summary(active_rooms, branches)
    board_rows, board_room_totals = _build_board_summary(active_rooms, branches)
    branch_distribution = [
        BranchDistributionRow(
            branch=br,
            students=branch_totals[br],
            rooms=sum(1 for ra in active_rooms if br in ra.branch_counts),
            status="Allocated",
        )
        for br in branches
    ]

    master = MasterAllocation(
        exam_details=exam_details,
        occupancy=occupancy,
        seed=seed,
        active_rooms=active_rooms,
        all_rooms_count=len(ordered_rooms),
        total_input_students=len(students),
        total_allocated_students=sum(r.student_count for r in active_rooms),
        total_effective_capacity=total_effective_capacity,
        branches=branches,
        branch_distribution=branch_distribution,
        room_summary_rows=room_summary_rows,
        branch_totals=branch_totals,
        board_rows=board_rows,
        board_room_totals=board_room_totals,
        grand_total=sum(r.total for r in board_rows),
    )

    checks = verify_allocation(master, students)
    master.verification_checks = checks
    return master


def _build_room_summary(
    active_rooms: list[RoomAllocation],
    branches: list[str],
) -> tuple[list[RoomSummaryRow], dict[str, int]]:
    rows: list[RoomSummaryRow] = []
    branch_totals: dict[str, int] = {b: 0 for b in branches}

    for br in branches:
        for room_alloc in active_rooms:
            if br not in room_alloc.branch_counts:
                continue
            by_type: dict[StudentType, list[str]] = defaultdict(list)
            for seated in room_alloc.seats:
                if seated.student.branch == br:
                    by_type[seated.student.student_type].append(seated.student.roll_no)

            for st_type in ("Regular", "Ex-Student"):
                rolls = by_type.get(st_type)
                if not rolls:
                    continue
                rolls_sorted = sorted(rolls, key=natural_sort_key)
                rows.append(
                    RoomSummaryRow(
                        branch=br,
                        student_type=st_type,
                        enrollment_range=format_enrollment_ranges(rolls_sorted),
                        roll_numbers=rolls_sorted,
                        count=len(rolls_sorted),
                        room_no=room_alloc.room.room_no,
                        block=room_alloc.room.block,
                        floor=room_alloc.room.floor,
                    )
                )
                branch_totals[br] += len(rolls_sorted)

    return rows, branch_totals


def _build_board_summary(
    active_rooms: list[RoomAllocation],
    branches: list[str],
) -> tuple[list[BoardSummaryRow], dict[str, int]]:
    board_rows: list[BoardSummaryRow] = []
    room_totals: dict[str, int] = {ra.room.room_no: ra.student_count for ra in active_rooms}

    for br in branches:
        r_counts: dict[str, int] = {}
        total = 0
        for ra in active_rooms:
            cnt = ra.branch_counts.get(br, 0)
            r_counts[ra.room.room_no] = cnt
            total += cnt
        board_rows.append(
            BoardSummaryRow(
                branch=br,
                branch_code=_derive_branch_code(br),
                room_counts=r_counts,
                total=total,
            )
        )

    return board_rows, room_totals


def verify_allocation(
    master: MasterAllocation,
    input_students: list[StudentRecord],
) -> list[AllocationCheck]:
    """Verify all seating invariants strictly and return a checklist of passed checks."""
    errors: list[str] = []
    input_rolls = {s.roll_no for s in input_students}
    seen_rolls: set[str] = set()
    branch_global_sequence: dict[str, list[str]] = defaultdict(list)

    same_desk_ok = True
    adjacency_ok = True
    capacity_ok = True

    for ra in master.active_rooms:
        room = ra.room
        room_cap = room.capacity_for_occupancy(master.occupancy)
        if ra.student_count > room_cap:
            capacity_ok = False
            errors.append(
                f"Room {room.room_no} exceeds capacity: {ra.student_count} > {room_cap}."
            )

        desk_branch_map: dict[tuple[int, int], set[str]] = defaultdict(set)
        desk_count_map: dict[tuple[int, int], int] = defaultdict(int)

        for seated in ra.seats:
            coord = (seated.row_index, seated.col_index)
            br = seated.student.branch
            if br in desk_branch_map[coord]:
                same_desk_ok = False
                errors.append(
                    f"Room {room.room_no}: desk #{seated.desk_number} has two students from branch '{br}'."
                )
            desk_branch_map[coord].add(br)
            desk_count_map[coord] += 1
            if desk_count_map[coord] > master.occupancy:
                capacity_ok = False
                errors.append(
                    f"Room {room.room_no}: desk #{seated.desk_number} exceeds occupancy limit ({master.occupancy})."
                )

            roll = seated.student.roll_no
            if roll in seen_rolls:
                errors.append(f"Student '{roll}' was assigned more than once.")
            seen_rolls.add(roll)
            branch_global_sequence[br].append(roll)

        # Direct orthogonal adjacency check across physical desk coordinates
        for (r, c), brs in desk_branch_map.items():
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb_brs = desk_branch_map.get((r + dr, c + dc))
                if nb_brs:
                    overlap = brs & nb_brs
                    if overlap:
                        adjacency_ok = False
                        errors.append(
                            f"Room {room.room_no}: adjacent desks ({r},{c}) and ({r+dr},{c+dc}) "
                            f"share branch(es) {sorted(overlap)}."
                        )

    seq_ok = True
    for br, rolls in branch_global_sequence.items():
        if rolls != sorted(rolls, key=natural_sort_key):
            seq_ok = False
            errors.append(f"Branch '{br}' enrollment order is not ascending across rooms.")

    missing = input_rolls - seen_rolls
    extra = seen_rolls - input_rolls
    all_allocated_ok = len(missing) == 0 and len(extra) == 0 and master.is_reconciled
    if missing:
        errors.append(f"{len(missing)} student(s) were not allocated.")
    if extra:
        errors.append(f"{len(extra)} unexpected student(s) appeared in allocation.")
    if not master.is_reconciled:
        errors.append("Cross-report totals do not reconcile.")

    if errors:
        raise AllocationError(
            "Post-allocation verification failed: " + " | ".join(errors[:5]),
            details=errors,
        )

    checks = [
        AllocationCheck(label="Enrollment sequence maintained", passed=seq_ok),
        AllocationCheck(label="Alternate branch seating applied", passed=adjacency_ok),
        AllocationCheck(label="No adjacent same-branch seating", passed=adjacency_ok),
    ]
    if master.occupancy == 2:
        checks.append(
            AllocationCheck(
                label="Double occupancy: different branches per desk",
                passed=same_desk_ok,
            )
        )
    checks.append(
        AllocationCheck(
            label="Room capacity limits respected",
            passed=capacity_ok,
        )
    )
    checks.append(
        AllocationCheck(
            label="All students allocated successfully",
            passed=all_allocated_ok,
        )
    )
    return checks
