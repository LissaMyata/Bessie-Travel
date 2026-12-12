#include "sort_bus_lines.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stddef.h>

#define BUFFER_SIZE 61
#define LINE_NAME_BUFFER 21
#define EXPECTED_ARGC 2
#define MIN_NUM_LINES 1
#define EXPECTED_LINE_ARGS 4
#define DECIMAL_BASE 10

#define MAX_DIST 1000
#define MIN_DIST 0
#define MAX_DUR 100
#define MIN_DUR 10
#define MAX_FREQ 50
#define MIN_FREQ 1

#define ERR_INVALID_CMD \
    "Usage: <program_name> {duration|distance|frequency|name}\n"
#define REQUEST_LINES_NUMBER "Enter number of lines. Then enter\n"
#define REQUEST_LINE_INFO "Enter line info. Then enter\n"
#define ERR_INVALID_NUM_LINES "Error: number of lines should be an integer greater than 0\n"
#define ERR_INVALID_INPUT_NAME "Error: bus names contain digits and small chars only.\n"
#define ERR_INVALID_INPUT_DISTANCE "Error: distance should be an integer between 0 and 1000 (inclusive).\n"
#define ERR_INVALID_INPUT_DURATION "Error: duration should be an integer between 10 and 100 (inclusive).\n"
#define ERR_INVALID_INPUT_FREQUENCY "Error: frequency should be an integer between 1 and 50 (inclusive).\n"

/* -------------------------------------------------------------
 * Validation Functions (Self-contained from main.c)
 * ----------------------------------------------------------- */
static bool is_cmd_valid(char *cmd)
{
    if (!strcmp(cmd, "duration") ||
        !strcmp(cmd, "distance") ||
        !strcmp(cmd, "frequency") ||
        !strcmp(cmd, "name"))
    {
        return true;
    }
    return false;
}

static bool is_line_valid(char line_name[], int distance, int duration, int frequency)
{
    while (*line_name != '\0')
    {
        if (!('0' <= *line_name && *line_name <= '9') &&
            !('a' <= *line_name && *line_name <= 'z'))
        {
            printf(ERR_INVALID_INPUT_NAME);
            return false;
        }
        line_name++;
    }
    if (distance < MIN_DIST || distance > MAX_DIST)
    {
        printf(ERR_INVALID_INPUT_DISTANCE);
        return false;
    }
    if (duration < MIN_DUR || duration > MAX_DUR)
    {
        printf(ERR_INVALID_INPUT_DURATION);
        return false;
    }
    if (frequency < MIN_FREQ || frequency > MAX_FREQ)
    {
        printf(ERR_INVALID_INPUT_FREQUENCY);
        return false;
    }
    return true;
}

/* -------------------------------------------------------------
 * Helper Visualization Printers
 * ----------------------------------------------------------- */

static void print_memory_header(BusLine *base, int size)
{
    printf("\n  Index | Memory Address | Name                 | Distance | Duration | Frequency\n");
    printf("  ------+----------------+----------------------+----------+----------+----------\n");
    for (int k = 0; k < size; k++)
    {
        printf("  [%3d] | %p | %-20s | %8d | %8d | %9d\n",
               k,
               (void *)(base + k),
               (base + k)->name,
               (base + k)->distance,
               (base + k)->duration,
               (base + k)->frequency);
    }
    printf("\n");
}

static void print_current_state(BusLine *base, int size, BusLine *ptr1, const char *lbl1,
                                BusLine *ptr2, const char *lbl2)
{
    printf("  State Snapshot:\n  ");
    for (int k = 0; k < size; k++)
    {
        BusLine *curr = base + k;
        printf("[%s]", curr->name);
        if (curr == ptr1 && curr == ptr2)
        {
            printf("<-{%s,%s} ", lbl1, lbl2);
        }
        else if (curr == ptr1)
        {
            printf("<-{%s} ", lbl1);
        }
        else if (curr == ptr2)
        {
            printf("<-{%s} ", lbl2);
        }
        else
        {
            printf(" ");
        }
    }
    printf("\n");
}

/* -------------------------------------------------------------
 * Instrumented Visual Bubble Sort
 * (Mirroring bus_bubble_sort logic from sort_bus_lines.c)
 * ----------------------------------------------------------- */
static void visualize_bus_bubble_sort(BusLine *start, BusLine *end, BusLine *base_arr, int total_size)
{
    ptrdiff_t size = end - start + 1;
    BusLine *current = start;
    BusLine temp;

    printf("\n======================================================\n");
    printf("   STARTING BUBBLE SORT VISUALIZATION (by name)\n");
    printf("======================================================\n");
    printf("  start: %p (Element 0)\n", (void *)start);
    printf("  end:   %p (Element %d)\n", (void *)end, (int)(size - 1));
    printf("  size:  %d elements\n", (int)size);

    print_memory_header(base_arr, total_size);

    for (int i = 0; i < size; i++)
    {
        printf("\n------------------------------------------------------\n");
        printf("  >>> PASS i = %d (i pointer: %p) <<<\n", i, (void *)(start + i));
        printf("------------------------------------------------------\n");

        for (int j = 0; j < size - 1; j++)
        {
            BusLine *j_ptr = current;
            BusLine *next_ptr = current + 1;

            printf("\n  [Pass %d | Step j = %d]\n", i, j);
            printf("    j pointer   (current)   : %p -> \"%s\"\n", (void *)j_ptr, j_ptr->name);
            printf("    j+1 pointer (current+1) : %p -> \"%s\"\n", (void *)next_ptr, next_ptr->name);

            int cmp_res = strcmp(j_ptr->name, next_ptr->name);
            printf("    strcmp(\"%s\", \"%s\") = %d\n", j_ptr->name, next_ptr->name, cmp_res);

            if (cmp_res > 0)
            {
                printf("    >>> strcmp > 0: SWAP TRIGGERED! <<<\n");
                printf("    Swapping *(%p) [\"%s\"] with *(%p) [\"%s\"]\n",
                       (void *)j_ptr, j_ptr->name, (void *)next_ptr, next_ptr->name);

                // Exact swap from sort_bus_lines.c
                temp = *(current + 1);
                *(current + 1) = *current;
                *current = temp;

                print_current_state(base_arr, total_size, j_ptr, "current", next_ptr, "current+1");
            }
            else
            {
                printf("    >>> strcmp <= 0: NO SWAP <<<\n");
            }

            current++; // Advance current pointer
        }
        current = start; // Reset current pointer
        printf("\n  End of Pass i = %d: 'current' reset to start (%p)\n", i, (void *)start);
    }

    printf("\n======================================================\n");
    printf("   BUBBLE SORT COMPLETE\n");
    printf("======================================================\n");
    print_memory_header(base_arr, total_size);
}

/* -------------------------------------------------------------
 * Instrumented Visual Quick Sort Partition Helpers
 * (Mirroring partition functions from sort_bus_lines.c)
 * ----------------------------------------------------------- */
static BusLine *visualize_partition(BusLine *start, BusLine *end, SortType sort_type,
                                    BusLine *base_arr, int total_size, int depth)
{
    const char *type_str = (sort_type == DISTANCE) ? "DISTANCE" :
                           (sort_type == DURATION) ? "DURATION" : "FREQUENCY";

    printf("\n%*s--- PARTITION [depth %d, by %s] ---\n", depth * 2, "", depth, type_str);
    printf("%*sSubarray range: [%p .. %p]\n", depth * 2, "", (void *)start, (void *)end);
    printf("%*sPivot (end): %p [name: %s, dist: %d, dur: %d, freq: %d]\n",
           depth * 2, "", (void *)end, end->name, end->distance, end->duration, end->frequency);

    BusLine *current, *smaller;
    current = smaller = start;
    BusLine temp;

    while (current != end)
    {
        bool condition = false;
        int val_curr = 0, val_pivot = 0;

        if (sort_type == DISTANCE)
        {
            val_curr = current->distance;
            val_pivot = end->distance;
            condition = (val_curr < val_pivot);
        }
        else if (sort_type == DURATION)
        {
            val_curr = current->duration;
            val_pivot = end->duration;
            condition = (val_curr < val_pivot);
        }
        else // FREQUENCY
        {
            val_curr = current->frequency;
            val_pivot = end->frequency;
            condition = (val_curr < val_pivot);
        }

        printf("%*sComparing: current (%p, val=%d) < pivot (%p, val=%d) -> %s\n",
               depth * 2, "", (void *)current, val_curr, (void *)end, val_pivot,
               condition ? "TRUE" : "FALSE");

        if (condition)
        {
            printf("%*s>>> Swap: *smaller (%p, \"%s\") <-> *current (%p, \"%s\")\n",
                   depth * 2, "", (void *)smaller, smaller->name, (void *)current, current->name);

            temp = *smaller;
            *smaller = *current;
            *current = temp;

            smaller += 1;
        }
        current++;
    }

    printf("%*s>>> Placing Pivot: *smaller (%p, \"%s\") <-> *end (%p, \"%s\")\n",
           depth * 2, "", (void *)smaller, smaller->name, (void *)end, end->name);

    temp = *smaller;
    *smaller = *end;
    *end = temp;

    print_current_state(base_arr, total_size, smaller, "pivot_placed", NULL, "");
    return smaller;
}

static void visualize_bus_quick_sort(BusLine *start, BusLine *end, SortType sort_type,
                                     BusLine *base_arr, int total_size, int depth)
{
    if (start < end)
    {
        BusLine *pivot_index = visualize_partition(start, end, sort_type, base_arr, total_size, depth);
        visualize_bus_quick_sort(start, pivot_index - 1, sort_type, base_arr, total_size, depth + 1);
        visualize_bus_quick_sort(pivot_index + 1, end, sort_type, base_arr, total_size, depth + 1);
    }
}

/* -------------------------------------------------------------
 * Input Handling
 * ----------------------------------------------------------- */
static bool get_next_line_interactive(BusLine *address)
{
    char buffer[BUFFER_SIZE];
    char line_name[LINE_NAME_BUFFER] = {0};
    int distance = 0, duration = 0, frequency = 0;

    printf(REQUEST_LINE_INFO);
    if (!fgets(buffer, BUFFER_SIZE, stdin))
    {
        return false;
    }
    int res = sscanf(buffer, "%[^,],%d,%d,%d", line_name, &distance, &duration, &frequency);
    if (res == EOF || res != EXPECTED_LINE_ARGS)
    {
        return false;
    }

    if (is_line_valid(line_name, distance, duration, frequency))
    {
        strcpy(address->name, line_name);
        address->distance = distance;
        address->duration = duration;
        address->frequency = frequency;
        return true;
    }
    return false;
}

static BusLine *read_user_lines(int num_lines)
{
    BusLine *array = malloc(num_lines * sizeof(*array));
    if (!array)
    {
        return NULL;
    }
    int i = 0;
    while (i < num_lines)
    {
        if (get_next_line_interactive(array + i))
        {
            i++;
        }
    }
    return array;
}

/* -------------------------------------------------------------
 * Main Visualization Entry Point
 * ----------------------------------------------------------- */
int main(int argc, char *argv[])
{
    if (argc != EXPECTED_ARGC || !is_cmd_valid(argv[1]))
    {
        printf(ERR_INVALID_CMD);
        return EXIT_FAILURE;
    }

    char *command = argv[1];

    printf(REQUEST_LINES_NUMBER);
    char buffer[BUFFER_SIZE];
    int num_lines = 0;

    if (!fgets(buffer, BUFFER_SIZE, stdin))
    {
        return EXIT_FAILURE;
    }
    num_lines = (int)strtol(buffer, NULL, DECIMAL_BASE);
    while (num_lines < MIN_NUM_LINES)
    {
        printf(ERR_INVALID_NUM_LINES);
        printf(REQUEST_LINES_NUMBER);
        if (!fgets(buffer, BUFFER_SIZE, stdin))
        {
            return EXIT_FAILURE;
        }
        num_lines = (int)strtol(buffer, NULL, DECIMAL_BASE);
    }

    BusLine *array = read_user_lines(num_lines);
    if (!array)
    {
        return EXIT_FAILURE;
    }

    printf("\n=== SELECTED VISUALIZATION MODE: %s ===\n", command);

    if (strcmp(command, "name") == 0)
    {
        visualize_bus_bubble_sort(array, array + num_lines - 1, array, num_lines);
    }
    else if (strcmp(command, "distance") == 0)
    {
        printf("\n======================================================\n");
        printf("   STARTING QUICK SORT VISUALIZATION (by distance)\n");
        printf("======================================================\n");
        print_memory_header(array, num_lines);
        visualize_bus_quick_sort(array, array + num_lines - 1, DISTANCE, array, num_lines, 0);
        printf("\n======================================================\n");
        printf("   QUICK SORT COMPLETE\n");
        printf("======================================================\n");
        print_memory_header(array, num_lines);
    }
    else if (strcmp(command, "duration") == 0)
    {
        printf("\n======================================================\n");
        printf("   STARTING QUICK SORT VISUALIZATION (by duration)\n");
        printf("======================================================\n");
        print_memory_header(array, num_lines);
        visualize_bus_quick_sort(array, array + num_lines - 1, DURATION, array, num_lines, 0);
        printf("\n======================================================\n");
        printf("   QUICK SORT COMPLETE\n");
        printf("======================================================\n");
        print_memory_header(array, num_lines);
    }
    else if (strcmp(command, "frequency") == 0)
    {
        printf("\n======================================================\n");
        printf("   STARTING QUICK SORT VISUALIZATION (by frequency)\n");
        printf("======================================================\n");
        print_memory_header(array, num_lines);
        visualize_bus_quick_sort(array, array + num_lines - 1, FREQUENCY, array, num_lines, 0);
        printf("\n======================================================\n");
        printf("   QUICK SORT COMPLETE\n");
        printf("======================================================\n");
        print_memory_header(array, num_lines);
    }

    free(array);
    return EXIT_SUCCESS;
}
