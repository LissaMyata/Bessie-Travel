import ctypes
import os
import sys

# Resolve path to the shared library in the same directory as this module
_dir = os.path.dirname(os.path.abspath(__file__))

# Check for .so or .dll in the directory
_lib_path_so = os.path.join(_dir, "libfib.so")
_lib_path_dll = os.path.join(_dir, "libfib.dll")

if os.path.exists(_lib_path_so):
    _lib_path = _lib_path_so
elif os.path.exists(_lib_path_dll):
    _lib_path = _lib_path_dll
else:
    _lib_path = _lib_path_so  # Default fallback

# Load the shared library
try:
    _fib_lib = ctypes.CDLL(_lib_path)
except OSError as e:
    raise RuntimeError(f"Failed to load shared library from {_lib_path}: {e}")

# Explicitly configure argtypes and restype
_fib_lib.CFib.argtypes = [ctypes.c_int]
_fib_lib.CFib.restype = ctypes.c_int


def fib(n: int) -> int:
    """
    Python wrapper for the C implementation CFib(n).
    Calculates the n-th Fibonacci number.
    """
    return _fib_lib.CFib(n)
