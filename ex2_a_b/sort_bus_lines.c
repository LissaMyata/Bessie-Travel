#include "../sort_bus_lines.h"
# include <stddef.h>

/* Note:
 * See header file for function documentations.
 * All sort functions operate using pointer arithmetic !
 */
void bus_bubble_sort (BusLine *start, BusLine *end)
{
    ptrdiff_t size = end - start +1;
    BusLine *current = start;
    BusLine temp;
    for ( int i = 0; i < size; i ++)
    {
        for (int j = 0; j < size - 1 ; j++)
        {//Perform regular O(n^2) bubble sort.
            if (strcmp(current->name,(current+1)->name) > 0)
            {
                //current is lexicographically after current+1
                //All following lines use structs' SHALLOW copy behavior.
                temp = *(current+1);
                *(current+1) = *current;
                *current = temp;
            }
            current++;//Advance current
        }
        current = start;//Reset current
    }
}

void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type)
{
    if (start < end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        BusLine *pivot_index = partition(start, end, sort_type);
        bus_quick_sort(start, pivot_index-1, sort_type);//Sort left
        bus_quick_sort(pivot_index+1, end, sort_type);//Sort right
    }
}

BusLine *partition (BusLine *start, BusLine *end, SortType sort_type)
{
    if (sort_type == DISTANCE)
    {
        return partition_distance(start, end);
    }
    if (sort_type == DURATION)
    {
        return partition_duration(start, end);
    }
    //Input is assumed valid
    return partition_frequency(start, end);
}

BusLine *partition_distance (BusLine *start, BusLine *end)
{//End is pivot
    BusLine *current, *smaller;
    current = smaller = start;
    BusLine temp;//Garbage value
    while (current != end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (current->distance < end->distance)
        {//Swap entries
            temp = *smaller;
            *smaller = *current;
            *current = temp;
            smaller+=1;//Advance smaller entries pointer
        }
        current++;
    }
    //Place pivot in current location.
    temp = *smaller;
    *smaller = *end;
    *end = temp;
    return smaller;
}

BusLine *partition_duration (BusLine *start, BusLine *end)
{//End is pivot
    BusLine *current, *smaller;
    current = smaller = start;
    BusLine temp;//Garbage value
    while (current != end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (current->duration < end->duration)
        {//Swap entries
            temp = *smaller;
            *smaller = *current;
            *current = temp;
            smaller+=1;//Advance smaller entries pointer
        }
        current++;
    }
    //Place pivot in current location.
    temp = *smaller;
    *smaller = *end;
    *end = temp;
    return smaller;
}

BusLine *partition_frequency (BusLine *start, BusLine *end)
{//End is pivot
    BusLine *current, *smaller;
    current = smaller = start;
    BusLine temp;//Garbage value
    while (current != end)
    {//BusLine array is continuous in memory, addresses comparison is ok.
        if (current->frequency < end->frequency)
        {//Swap entries
            temp = *smaller;
            *smaller = *current;
            *current = temp;
            smaller+=1;//Advance smaller entries pointer
        }
        current++;
    }
    //Place pivot in current location.
    temp = *smaller;
    *smaller = *end;
    *end = temp;
    return smaller;
}