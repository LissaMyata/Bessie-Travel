"""
bus_module.py
=============
Python ctypes bindings and wrappers for Exercise 2 (Bus Lines).
Directly reuses existing C functions: is_cmd_valid, is_line_valid,
bus_bubble_sort, bus_quick_sort, and run_sort_bus_lines.
"""

import os
import sys
import ctypes
from enum import IntEnum
from typing import List, Union, Tuple, Optional, Dict, Any


# ==============================================================================
# 1. Shared Library Loader
# ==============================================================================

def _load_shared_library() -> ctypes.CDLL:
    module_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(module_dir, "libbus.so"),
        os.path.join(module_dir, "libbus.dll"),
        os.path.join(module_dir, "cmake-build-debug", "libbus.so"),
        os.path.join(module_dir, "cmake-build-debug", "libbus.dll"),
    ]

    for path in candidates:
        if os.path.isfile(path):
            return ctypes.CDLL(path)

    lib_name = "libbus.dll" if sys.platform.startswith("win") else "./libbus.so"
    try:
        return ctypes.CDLL(lib_name)
    except OSError as err:
        raise OSError(
            f"Could not load '{lib_name}'. Please compile the shared library first:\n"
            f"gcc -Wall -Wextra -std=c99 -fPIC -shared -o libbus.so sort_bus_lines.c test_bus_lines.c main.c\n"
            f"Error details: {err}"
        )

_lib = _load_shared_library()


# ==============================================================================
# 2. C Data Structure & Enum Bindings (Stage A.13)
# ==============================================================================

NAME_LEN = 21

class SortType(IntEnum):
    """Matches enum SortType in sort_bus_lines.h"""
    DISTANCE = 0
    DURATION = 1
    FREQUENCY = 2


class BusLine(ctypes.Structure):
    """Matches struct BusLine in sort_bus_lines.h"""
    _fields_ = [
        ("name", ctypes.c_char * NAME_LEN),
        ("distance", ctypes.c_int),
        ("duration", ctypes.c_int),
        ("frequency", ctypes.c_int),
    ]

    def __init__(self, name: str = "", distance: int = 0, duration: int = 0, frequency: int = 0):
        super().__init__()
        self.line_name = name
        self.distance = distance
        self.duration = duration
        self.frequency = frequency

    @property
    def line_name(self) -> str:
        return self.name.decode("utf-8", errors="ignore").rstrip("\x00")

    @line_name.setter
    def line_name(self, value: str):
        self.name = value.encode("utf-8")

    def __repr__(self) -> str:
        return (f"BusLine(name='{self.line_name}', distance={self.distance}, "
                f"duration={self.duration}, frequency={self.frequency})")

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, BusLine):
            return False
        return (self.line_name == other.line_name and
                self.distance == other.distance and
                self.duration == other.duration and
                self.frequency == other.frequency)


# ==============================================================================
# 3. Binding Existing C Functions (No code duplication)
# ==============================================================================

# bool is_cmd_valid(char *cmd);
_lib.is_cmd_valid.argtypes = [ctypes.c_char_p]
_lib.is_cmd_valid.restype = ctypes.c_bool

# bool is_line_valid(char line_name[], int distance, int duration, int frequency);
_lib.is_line_valid.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
_lib.is_line_valid.restype = ctypes.c_bool

# void bus_bubble_sort(BusLine *start, BusLine *end);
_lib.bus_bubble_sort.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
_lib.bus_bubble_sort.restype = None

# void bus_quick_sort(BusLine *start, BusLine *end, SortType sort_type);
_lib.bus_quick_sort.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine), ctypes.c_int]
_lib.bus_quick_sort.restype = None

# int run_sort_bus_lines(BusLine *lines, int num_lines, const char *command);
_lib.run_sort_bus_lines.argtypes = [ctypes.POINTER(BusLine), ctypes.c_int, ctypes.c_char_p]
_lib.run_sort_bus_lines.restype = ctypes.c_int

# Verification functions from test_bus_lines.h
_lib.is_sorted_by_distance.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
_lib.is_sorted_by_distance.restype = ctypes.c_int

_lib.is_sorted_by_duration.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
_lib.is_sorted_by_duration.restype = ctypes.c_int

_lib.is_sorted_by_frequency.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
_lib.is_sorted_by_frequency.restype = ctypes.c_int

_lib.is_sorted_by_name.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
_lib.is_sorted_by_name.restype = ctypes.c_int

_lib.is_equal.argtypes = [
    ctypes.POINTER(BusLine), ctypes.POINTER(BusLine),
    ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)
]
_lib.is_equal.restype = ctypes.c_int


# ==============================================================================
# 4. Direct Validation Wrappers (Calling C directly)
# ==============================================================================

def is_cmd_valid(command: str) -> bool:
    """Calls C's is_cmd_valid function directly."""
    return bool(_lib.is_cmd_valid(command.encode("utf-8")))


def is_line_valid(name: str, distance: int, duration: int, frequency: int) -> bool:
    """
    Calls C's is_line_valid function directly.
    C checks the fields from left to right, prints error message on failure,
    and returns True/False.
    """
    return bool(_lib.is_line_valid(name.encode("utf-8"), distance, duration, frequency))


def parse_and_validate_line(line_str: str) -> Optional[BusLine]:
    """
    Parses comma-separated string '<name>,<dist>,<dur>,<freq>' and validates
    it using C's is_line_valid function.
    Returns a BusLine instance if valid, or None if invalid (C will print the error).
    """
    parts = [p.strip() for p in line_str.strip().split(",")]
    if len(parts) != 4:
        return None

    name = parts[0]
    try:
        dist = int(parts[1])
        dur = int(parts[2])
        freq = int(parts[3])
    except ValueError:
        return None

    # Let C do the validation!
    if not is_line_valid(name, dist, dur, freq):
        return None

    return BusLine(name, dist, dur, freq)


# ==============================================================================
# 5. C Array Conversion Helper
# ==============================================================================

def to_c_array(lines: List[Union[BusLine, Tuple, Dict]]) -> Tuple[ctypes.Array, int]:
    n = len(lines)
    if n == 0:
        return (BusLine * 0)(), 0

    c_array_type = BusLine * n
    c_array = c_array_type()

    for i, item in enumerate(lines):
        if isinstance(item, BusLine):
            c_array[i] = item
        elif isinstance(item, (tuple, list)):
            c_array[i] = BusLine(item[0], item[1], item[2], item[3])
        elif isinstance(item, dict):
            c_array[i] = BusLine(item["name"], item["distance"], item["duration"], item["frequency"])
        else:
            raise TypeError(f"Unsupported item type: {type(item)}")

    return c_array, n


# ==============================================================================
# 6. High-Level Python Wrapper for main.c Flow (Stage A.11)
# ==============================================================================

def run_main(lines: List[BusLine], command: str) -> Tuple[int, List[str]]:
    """
    Replaces the I/O flow of main.c (Stage A.11).
    Receives in-memory BusLines, calls C's run_sort_bus_lines,
    and returns (status_code, formatted_output_strings).
    """
    if not is_cmd_valid(command):
        raise ValueError(f"Invalid command: '{command}'")

    if not lines:
        raise ValueError("Line list cannot be empty.")

    c_array, n = to_c_array(lines)
    status = _lib.run_sort_bus_lines(
        ctypes.byref(c_array[0]),
        n,
        command.encode("utf-8")
    )

    formatted_output = [
        f"{c_array[i].line_name},{c_array[i].distance},{c_array[i].duration},{c_array[i].frequency}"
        for i in range(n)
    ]
    return status, formatted_output


# ==============================================================================
# 7. Sorting Wrappers (Stage A.13)
# ==============================================================================

def bubble_sort(lines: List[BusLine]) -> List[BusLine]:
    """Wraps C's bus_bubble_sort (sorts by name)."""
    if not lines:
        return []
    c_array, n = to_c_array(lines)
    _lib.bus_bubble_sort(ctypes.byref(c_array[0]), ctypes.byref(c_array[n - 1]))
    return [c_array[i] for i in range(n)]


def quick_sort(lines: List[BusLine], sort_type: Union[SortType, str]) -> List[BusLine]:
    """Wraps C's bus_quick_sort (sorts by distance, duration, or frequency)."""
    if not lines:
        return []

    if isinstance(sort_type, str):
        mapping = {
            "distance": SortType.DISTANCE,
            "duration": SortType.DURATION,
            "frequency": SortType.FREQUENCY
        }
        cmd_key = sort_type.lower()
        if cmd_key not in mapping:
            raise ValueError(f"Invalid sort_type: '{sort_type}'")
        enum_val = mapping[cmd_key]
    else:
        enum_val = sort_type

    c_array, n = to_c_array(lines)
    _lib.bus_quick_sort(ctypes.byref(c_array[0]), ctypes.byref(c_array[n - 1]), int(enum_val))
    return [c_array[i] for i in range(n)]


# ==============================================================================
# 8. Test Verification Helpers (test_bus_lines.h)
# ==============================================================================

def verify_sorted(lines: List[BusLine], metric: str) -> bool:
    if not lines:
        return True
    c_array, n = to_c_array(lines)
    start = ctypes.byref(c_array[0])
    end = ctypes.byref(c_array[n - 1])

    funcs = {
        "distance": _lib.is_sorted_by_distance,
        "duration": _lib.is_sorted_by_duration,
        "frequency": _lib.is_sorted_by_frequency,
        "name": _lib.is_sorted_by_name,
    }
    func = funcs.get(metric.lower())
    if not func:
        raise ValueError(f"Unknown metric: {metric}")
    return bool(func(start, end))
