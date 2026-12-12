"""
test_bus_module.py
==================
Automated test suite (Stage A.14) for bus_module bindings and main flow.
Uses pytest to verify:
1. Sorting by Name (bubble_sort)
2. Sorting by Distance (quick_sort)
3. Sorting by Duration (quick_sort)
4. Sorting by Frequency (quick_sort)
5. Invalidation checks (field bounds, non-digits/caps, invalid commands)
6. Full pipeline through run_main
7. C-level test verification helpers (verify_sorted)
"""

import pytest
from bus_module import (
    BusLine,
    SortType,
    bubble_sort,
    quick_sort,
    run_main,
    is_cmd_valid,
    is_line_valid,
    parse_and_validate_line,
    verify_sorted,
)


# ==============================================================================
# Test Fixtures & Sample Data
# ==============================================================================

@pytest.fixture
def sample_lines():
    """Returns a diverse set of bus lines for sorting tests."""
    return [
        BusLine("dan34", 150, 45, 12),
        BusLine("alice7", 20, 90, 3),
        BusLine("charlie1", 800, 15, 40),
        BusLine("bob99", 5, 25, 25),
        BusLine("dan02", 300, 60, 8),
    ]


# ==============================================================================
# 1. Sorting Tests by Metric (Stage A.14 core requirement)
# ==============================================================================

def test_sort_by_name(sample_lines):
    """Verifies lexicographical sorting by line name using bubble_sort."""
    sorted_lines = bubble_sort(sample_lines)
    
    names = [b.line_name for b in sorted_lines]
    assert names == ["alice7", "bob99", "charlie1", "dan02", "dan34"]
    assert verify_sorted(sorted_lines, "name") is True


def test_sort_by_distance(sample_lines):
    """Verifies ascending sort by distance (including min=0 and max=1000)."""
    lines = sample_lines + [BusLine("minbus", 0, 50, 10), BusLine("maxbus", 1000, 50, 10)]
    sorted_lines = quick_sort(lines, "distance")
    
    distances = [b.distance for b in sorted_lines]
    assert distances == sorted(distances)
    assert distances[0] == 0
    assert distances[-1] == 1000
    assert verify_sorted(sorted_lines, "distance") is True


def test_sort_by_duration(sample_lines):
    """Verifies ascending sort by duration (including min=10 and max=100)."""
    lines = sample_lines + [BusLine("fastbus", 100, 10, 10), BusLine("slowbus", 100, 100, 10)]
    sorted_lines = quick_sort(lines, "duration")
    
    durations = [b.duration for b in sorted_lines]
    assert durations == sorted(durations)
    assert durations[0] == 10
    assert durations[-1] == 100
    assert verify_sorted(sorted_lines, "duration") is True


def test_sort_by_frequency(sample_lines):
    """Verifies ascending sort by frequency (including min=1 and max=50)."""
    lines = sample_lines + [BusLine("rarebus", 100, 30, 1), BusLine("frequentbus", 100, 30, 50)]
    sorted_lines = quick_sort(lines, "frequency")
    
    frequencies = [b.frequency for b in sorted_lines]
    assert frequencies == sorted(frequencies)
    assert frequencies[0] == 1
    assert frequencies[-1] == 50
    assert verify_sorted(sorted_lines, "frequency") is True


# ==============================================================================
# 2. Invalid Input Checks (Stage A.14 requirement: "בדקו מתי הקלט לא תקין")
# ==============================================================================

class TestInvalidInputs:
    """Tests all boundary violations and malformed inputs directly with C."""

    def test_invalid_name_capital_letters(self):
        """Bus name with capital letters must be rejected by C."""
        assert is_line_valid("Bus12", 100, 20, 5) is False
        assert parse_and_validate_line("Bus12,100,20,5") is None

    def test_invalid_name_special_characters(self):
        """Bus name with hyphens/symbols must be rejected by C."""
        assert is_line_valid("bus-12", 100, 20, 5) is False
        assert is_line_valid("bus_12", 100, 20, 5) is False

    def test_invalid_distance_out_of_bounds(self):
        """Distance < 0 or > 1000 must be rejected."""
        assert is_line_valid("line1", -1, 20, 5) is False
        assert is_line_valid("line1", 1001, 20, 5) is False

    def test_invalid_duration_out_of_bounds(self):
        """Duration < 10 or > 100 must be rejected."""
        assert is_line_valid("line1", 100, 9, 5) is False
        assert is_line_valid("line1", 100, 101, 5) is False

    def test_invalid_frequency_out_of_bounds(self):
        """Frequency < 1 or > 50 must be rejected."""
        assert is_line_valid("line1", 100, 20, 0) is False
        assert is_line_valid("line1", 100, 20, 51) is False

    def test_malformed_string_format(self):
        """Fewer or more than 4 comma-separated values."""
        assert parse_and_validate_line("line1,100,20") is None
        assert parse_and_validate_line("line1,100,20,5,extra") is None
        assert parse_and_validate_line("line1,abc,20,5") is None

    def test_invalid_command_names(self):
        """Unrecognized CLI commands must fail validation."""
        assert is_cmd_valid("speed") is False
        assert is_cmd_valid("reverse") is False
        assert is_cmd_valid("") is False


# ==============================================================================
# 3. Pipeline & C Integration (run_main)
# ==============================================================================

def test_run_main_pipeline_name(sample_lines):
    """Tests run_main with 'name' command, verifying formatted string output."""
    status, output = run_main(sample_lines, "name")
    assert status == 0
    assert len(output) == len(sample_lines)
    assert output[0].startswith("alice7,")
    assert output[-1].startswith("dan34,")


def test_run_main_pipeline_distance(sample_lines):
    """Tests run_main with 'distance' command."""
    status, output = run_main(sample_lines, "distance")
    assert status == 0
    assert output[0].startswith("bob99,5,")
    assert output[-1].startswith("charlie1,800,")


def test_run_main_internal_c_test_suite(sample_lines):
    """Tests run_main with 'test' command to run Exercise 2's C test suite."""
    status, output = run_main(sample_lines, "test")
    assert status == 0


def test_run_main_raises_on_invalid_command(sample_lines):
    """run_main must raise ValueError when given an invalid command."""
    with pytest.raises(ValueError):
        run_main(sample_lines, "nonexistent_command")


def test_run_main_raises_on_empty_list():
    """run_main must raise ValueError when given an empty list."""
    with pytest.raises(ValueError):
        run_main([], "distance")


# ==============================================================================
# 4. Edge Cases: Single Element & Verification Failure
# ==============================================================================

def test_single_element_list():
    """Sorting a 1-element list should remain unchanged and valid."""
    single = [BusLine("onlyone", 50, 50, 10)]
    assert bubble_sort(single) == single
    assert quick_sort(single, "distance") == single


def test_verify_sorted_detects_unsorted_array():
    """verify_sorted must return False when array is not sorted by metric."""
    unsorted = [BusLine("bus_b", 500, 30, 10), BusLine("bus_a", 100, 30, 10)]
    assert verify_sorted(unsorted, "distance") is False
    assert verify_sorted(unsorted, "name") is False
