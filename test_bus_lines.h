#ifndef EX2_REPO_TESTBUSLINES_H
#define EX2_REPO_TESTBUSLINES_H
// write only between #define EX2_REPO_TESTBUSLINES_H and #endif //EX2_REPO_TESTBUSLINES_H
#include "sort_bus_lines.h"

/**
 * Checks if BusLine array entries are sorted by distance.
 * @param start A pointer to the beginning of the array.
 * @param end A pointer to the end of the array.
 * @return 1 if sorted by distance, 0 otherwise.
 */
int is_sorted_by_distance (const BusLine *start, const BusLine *end);

/**
 * Checks if BusLine array entries are sorted by duration.
 * @param start A pointer to the beginning of the array.
 * @param end A pointer to the end of the array.
 * @return 1 if sorted by duration, 0 otherwise.
 */
int is_sorted_by_duration (const BusLine *start, const BusLine *end);

/**
 * Checks if BusLine array entries are sorted by frequency.
 * @param start A pointer to the beginning of the array.
 * @param end A pointer to the end of the array.
 * @return 1 if sorted by frequency, 0 otherwise.
 */
int is_sorted_by_frequency (const BusLine *start, const BusLine *end);

/**
 * Checks if BusLine array entries are sorted by name.
 * @param start A pointer to the beginning of the array.
 * @param end A pointer to the end of the array.
 * @return 1 if sorted by name, 0 otherwise.
 */
int is_sorted_by_name (const BusLine *start, const BusLine *end);

/**
 * Checks if 2 BusLine array entries are equal.
 * @param start_sorted A pointer to the beginning of the sorted array.
 * @param end_sorted A pointer to the end of the sorted array.
 * @param start_original A pointer to the start of the original array.
 * @param end_original A pointer to the end of the original array.
 * @return 1 if entries remained equal, 0 otherwise.
 */
int is_equal (const BusLine *start_sorted,
              const BusLine *end_sorted,
              const BusLine *start_original,
              const BusLine *end_original);
// write only between #define EX2_REPO_TESTBUSLINES_H and #endif //EX2_REPO_TESTBUSLINES_H
#endif //EX2_REPO_TESTBUSLINES_H
