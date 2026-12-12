#ifndef MAIN_H
#define MAIN_H

#include <stdbool.h>
#include "../sort_bus_lines.h"

/**
 * Validates command string against {"duration", "distance", "frequency", "name", "test"}.
 */
bool is_cmd_valid(char *cmd);

/**
 * Validates BusLine fields from left to right.
 * Prints error to stdout and returns false on failure; returns true on success.
 */
bool is_line_valid(char line_name[], int distance, int duration, int frequency);

/**
 * Wrapper function replacing the interactive I/O flow of main() (Stage A.11).
 * Executes the requested command directly on an in-memory BusLine array without stdin/stdout interaction.
 */
int run_sort_bus_lines(BusLine *lines, int num_lines, const char *command);

#endif // MAIN_H
