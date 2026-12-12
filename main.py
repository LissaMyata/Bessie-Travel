"""
main.py
Interactive CLI entry point in Python.
Replicates the user interaction of Exercise 2 while delegating logic to bus_module.
"""

import sys
from bus_module import is_cmd_valid, parse_and_validate_line, run_main

def main():
    if len(sys.argv) != 2 or not is_cmd_valid(sys.argv[1]):
        print("Usage: <program_name> {duration|distance|frequency|name|test}")
        sys.exit(1)

    command = sys.argv[1]

    # 1. Read number of lines
    print("Enter number of lines. Then enter")
    while True:
        try:
            line = input().strip()
            num_lines = int(line)
            if num_lines >= 1:
                break
        except ValueError:
            pass
        print("Error: number of lines should be an integer greater than 0")
        print("Enter number of lines. Then enter")

    # 2. Read each bus line with C validation
    valid_bus_lines = []
    while len(valid_bus_lines) < num_lines:
        print("Enter line info. Then enter")
        user_line = input().strip()
        
        bus_line = parse_and_validate_line(user_line)
        if bus_line is not None:
            valid_bus_lines.append(bus_line)
        # If invalid: C's is_line_valid already printed the exact error message!
        # The loop repeats until num_lines valid entries are collected.

    # 3. Execute via C wrapper
    status, output_lines = run_main(valid_bus_lines, command)
    
    if command != "test":
        for out in output_lines:
            print(out)

    sys.exit(status)

if __name__ == "__main__":
    main()
