"""Tests for natural/alphanumeric enrollment sorting and range compaction."""

from backend.enrollment import format_enrollment_ranges, natural_sort_key


def test_natural_sort_order():
    rolls = ["IT-10", "IT-2", "IT-1", "IT-12", "IT-3"]
    assert sorted(rolls, key=natural_sort_key) == ["IT-1", "IT-2", "IT-3", "IT-10", "IT-12"]


def test_natural_sort_mixed_prefixes():
    rolls = ["24CS010", "24CS002", "24CS001", "24CE001"]
    assert sorted(rolls, key=natural_sort_key) == ["24CE001", "24CS001", "24CS002", "24CS010"]


def test_range_compaction_consecutive_and_gaps():
    rolls = ["IT-12", "IT-13", "IT-14", "IT-15", "IT-17", "IT-19", "IT-20", "IT-22"]
    assert format_enrollment_ranges(rolls) == "IT-12 to IT-15, IT-17, IT-19, IT-20, IT-22"


def test_range_compaction_preserves_zero_padding_and_prefix():
    rolls = ["24IT001", "24IT002", "24IT003", "24IT005", "24IT006", "24IT007", "24CS001"]
    assert format_enrollment_ranges(rolls) == "24CS001, 24IT001 to 24IT003, 24IT005 to 24IT007"


def test_range_compaction_single_and_empty():
    assert format_enrollment_ranges([]) == ""
    assert format_enrollment_ranges(["ME-042"]) == "ME-042"
