#ifndef EX2_REPO_SORTBUSLINES_H
#define EX2_REPO_SORTBUSLINES_H
// write only between #define EX2_REPO_SORTBUSLINES_H and #endif //EX2_REPO_SORTBUSLINES_H
#include <string.h>
#define NAME_LEN 21

typedef struct BusLine
{
    char name[NAME_LEN];
    int distance, duration, frequency;
} BusLine;

typedef enum SortType
{
    DISTANCE,
    DURATION,
    FREQUENCY
} SortType;

/**
 * Sorts BusLine array in place according to bus line_name field.
 * @param start A pointer to the beginning of the array.
 * @param end A pointer to the end of the array.
 */
void bus_bubble_sort (BusLine *start, BusLine *end);

/**
 * Sorts BusLine array in place according to the given sort_type.
 * @param start A pointer to the beginning of the array.
 * @param end A pointer to the end of the array.
 * @param sort_type one of SortType enum constants;
 * {DISTANCE, DURATION, FREQUENCY}
 */
void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type);

/**
 * **This function is for quick_sort inner use, and should not be called**
 * @param start A pointer to the beginning of the sub-array to be sorted.
 * @param end A pointer to the end of the sub-array to be sorted.
 * @param sort_type one of SortType enum constants;
 * {DISTANCE, DURATION, FREQUENCY}
 * @return A pointer to BusLine - the correct location of pivot.
 */
BusLine *partition (BusLine *start, BusLine *end, SortType sort_type);

/**
 * **This function is for quick_sort inner use, and should not be called**\n
 * Sorts BusLine array according to entries' distance field.
 * @param start A pointer to the beginning of the sub-array to be sorted.
 * @param end A pointer to the end of the sub-array to be sorted.
 * @return A pointer to BusLine - the correct location of pivot.
 */
BusLine *partition_distance (BusLine *start, BusLine *end);

/**
 * **This function is for quick_sort inner use, and should not be called**\n
 * Sorts BusLine array according to entries' duration field.
 * @param start A pointer to the beginning of the sub-array to be sorted.
 * @param end A pointer to the end of the sub-array to be sorted.
 * @return A pointer to BusLine - the correct location of pivot.
 */
BusLine *partition_duration (BusLine *start, BusLine *end);

/**
 * **This function is for quick_sort inner use, and should not be called**\n
 * Sorts BusLine array according to entries' frequency field.
 * @param start A pointer to the beginning of the sub-array to be sorted.
 * @param end A pointer to the end of the sub-array to be sorted.
 * @return A pointer to BusLine - the correct location of pivot.
 */
BusLine *partition_frequency (BusLine *start, BusLine *end);
// write only between #define EX2_REPO_SORTBUSLINES_H and #endif //EX2_REPO_SORTBUSLINES_H
#endif //EX2_REPO_SORTBUSLINES_H
