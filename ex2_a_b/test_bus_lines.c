#include "../test_bus_lines.h"
#include <stdbool.h>
#include <string.h>
#include <stddef.h>

/* Note:
 * See header file for function documentations.
 * All sort functions operate using pointer arithmetic !
 */
int is_sorted_by_distance (const BusLine *start, const BusLine *end)
{
    const BusLine *current = start;//This is redundant but more readable.
    while (current < end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (current->distance > (current+1)->distance)
        {
            return 0;
        }
        current ++;
    }
    return 1;
}

int is_sorted_by_duration (const BusLine *start, const BusLine *end)
{
    const BusLine *current = start;//This is redundant but more readable.
    while (current < end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (current->duration > (current+1)->duration)
        {
            return 0;
        }
        current ++;
    }
    return 1;
}

int is_sorted_by_frequency (const BusLine *start, const BusLine *end)
{
    const BusLine *current = start;//This is redundant but more readable.
    while (current < end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (current->frequency > (current+1)->frequency)
        {
            return 0;
        }
        current ++;
    }
    return 1;
}

int is_sorted_by_name (const BusLine *start, const BusLine *end)
{
    const BusLine *current = start;//This is redundant but more readable.
    while (current < end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (strcmp(current->name,(current+1)->name) > 0)
        {
            return 0;
        }
        current ++;
    }
    return 1;
}

int is_equal (const BusLine *start_sorted,
              const BusLine *end_sorted,
              const BusLine *start_original,
              const BusLine *end_original)
{//Perform O(n^2) search for all entries and compare.
    const BusLine *sorted_ptr = start_sorted;
    const BusLine *original_ptr = start_original;
    ptrdiff_t sorted_size = end_sorted - start_sorted + 1;
    ptrdiff_t original_size = end_original - start_original + 1;
    bool name_found = false;//Assume a name is missing.

    if (original_size != sorted_size)
    {
        return 0;
    }
    //O(n^2) scan for entry comparisons
    for (int i = 0; i < original_size; i++)
    {//i will be used for scanning original array.
        for (int j = 0; j < sorted_size && !name_found; j++)
        {
            //j will be used for scanning the sorted array.
            if (!strcmp(original_ptr->name,sorted_ptr->name))
            {//Names are equal and unique, no need to confirm other data.
                name_found = true;
            }
            sorted_ptr++;
        }
        if (!name_found)
        {//Didn't find a match.
            return 0;
        }
        sorted_ptr = start_sorted;
        //Look for next name.
        name_found = false;
        original_ptr++;
    }
    return 1;
}