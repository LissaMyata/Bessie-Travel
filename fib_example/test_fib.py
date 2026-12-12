import pytest
import ctypes
from fib_module import fib

# --- Step A7: Standard & Base Cases ---

def test_fib_base_case_zero():
    assert fib(0) == 0

def test_fib_base_case_one():
    assert fib(1) == 1

def test_fib_medium_value():
    assert fib(10) == 55

def test_fib_small_values():
    assert fib(2) == 1
    assert fib(3) == 2
    assert fib(4) == 3
    assert fib(5) == 5

# --- Step A8: Edge Cases ---

def test_fib_negative_inputs():
    """
    Edge case: Negative numbers.
    The C code has: if (n <= 1) return n;
    So for any n <= 1, it directly returns n.
    """
    assert fib(-1) == -1
    assert fib(-10) == -10

def test_fib_invalid_type():
    """
    Edge case: Passing non-integer types.
    ctypes with argtypes=[ctypes.c_int] should raise ctypes.ArgumentError or TypeError.
    """
    with pytest.raises((ctypes.ArgumentError, TypeError)):
        fib("invalid")
