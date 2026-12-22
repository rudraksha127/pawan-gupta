"""Natural/alphanumeric enrollment sorting and consecutive range compaction."""

from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"(\d+|\D+)")
_SPLIT_TAIL_RE = re.compile(r"^(.*?)(\d+)$")


def natural_sort_key(value: str) -> tuple[tuple[int, int | str], ...]:
    """Return a deterministic natural/alphanumeric sort key.

    Example: 'IT-2' < 'IT-10' < 'IT-12', '24CS001' < '24CS002' < '24CS010'.
    """
    parts = _TOKEN_RE.findall(value.strip())
    key: list[tuple[int, int | str]] = []
    for part in parts:
        if part.isdigit():
            # Numeric token: compare integer value first, then original length
            # so '01' and '1' still have a deterministic order.
            key.append((0, int(part)))
            key.append((2, len(part)))
        else:
            key.append((1, part.upper()))
            key.append((3, part))
    return tuple(key)


def _split_prefix_number(roll_no: str) -> tuple[str, int, int] | None:
    """Split a roll number into (prefix, int_value, digit_width) if it ends with digits."""
    m = _SPLIT_TAIL_RE.match(roll_no.strip())
    if not m:
        return None
    prefix, digits = m.group(1), m.group(2)
    return prefix, int(digits), len(digits)


def format_enrollment_ranges(roll_numbers: list[str]) -> str:
    """Compact genuinely consecutive enrollment numbers into readable ranges.

    Only merges two adjacent enrollment numbers when:
    - Both end in digits,
    - They share the exact same prefix,
    - Their integer value increments by exactly 1,
    - Non-contiguous gaps are preserved accurately.

    Example:
        ['IT-12', 'IT-13', 'IT-14', 'IT-16', 'IT-18', 'IT-19']
        -> 'IT-12 to IT-14, IT-16, IT-18 to IT-19'
    """
    if not roll_numbers:
        return ""

    ordered = sorted(roll_numbers, key=natural_sort_key)
    ranges: list[tuple[str, str, int]] = []  # (start_str, end_str, count)

    start_str = ordered[0]
    end_str = ordered[0]
    prev_parts = _split_prefix_number(ordered[0])
    count = 1

    for roll in ordered[1:]:
        curr_parts = _split_prefix_number(roll)
        is_consecutive = False
        if prev_parts is not None and curr_parts is not None:
            p_prefix, p_num, p_width = prev_parts
            c_prefix, c_num, c_width = curr_parts
            if (
                p_prefix == c_prefix
                and c_num == p_num + 1
                # Guard against silently equating '01' with '001' if widths differ wildly
                and (c_width == p_width or len(str(c_num)) == c_width)
            ):
                is_consecutive = True

        if is_consecutive:
            end_str = roll
            count += 1
        else:
            ranges.append((start_str, end_str, count))
            start_str = roll
            end_str = roll
            count = 1
        prev_parts = curr_parts

    ranges.append((start_str, end_str, count))

    formatted: list[str] = []
    for s, e, n in ranges:
        if n == 1:
            formatted.append(s)
        elif n == 2:
            formatted.append(f"{s}, {e}")
        else:
            formatted.append(f"{s} to {e}")
    return ", ".join(formatted)
