#include "../sort_bus_lines.h"
#include "../test_bus_lines.h"
#include "../main.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdbool.h>

//Define input errors
#define ERR_INVALID_CMD \
    "Usage: <program_name> {duration|distance|frequency|name|test}\n"
#define ERR_INVALID_NUM_LINES \
    "Error: number of lines should be an integer greater than 0\n"
#define ERR_INVALID_INPUT_NAME \
    "Error: bus names contain digits and small chars only.\n"
#define ERR_INVALID_INPUT_DISTANCE \
    "Error: distance should be an integer between 0 and 1000 (inclusive).\n"
#define ERR_INVALID_INPUT_DURATION \
    "Error: duration should be an integer between 10 and 100 (inclusive).\n"
#define ERR_INVALID_INPUT_FREQUENCY \
    "Error: frequency should be an integer between 1 and 50 (inclusive).\n"

//Define test related macros
#define TEST1_PASSED "TEST 1 PASSED: Array now sorted by distance.\n"
#define TEST1_FAILED "TEST 1 FAILED: Not sorted by distance.\n"

#define TEST2_PASSED \
    "TEST 2 PASSED: " \
    "Array sorted by distance is logically equal to original array.\n"
#define TEST2_FAILED \
    "TEST 2 FAILED: "\
    "Array sorted by distance NOT logically equal to original array.\n"

#define TEST3_PASSED "TEST 3 PASSED: Array now sorted by duration.\n"
#define TEST3_FAILED "TEST 3 FAILED: Not sorted by duration.\n"

#define TEST4_PASSED \
    "TEST 4 PASSED: " \
    "Array sorted by duration is logically equal to original array.\n"
#define TEST4_FAILED \
    "TEST 4 FAILED: "\
    "Array sorted by duration NOT logically equal to original array.\n"

#define TEST5_PASSED "TEST 5 PASSED: Array now sorted by frequency.\n"
#define TEST5_FAILED "TEST 5 FAILED: Not sorted by frequency.\n"

#define TEST6_PASSED \
    "TEST 6 PASSED: " \
    "Array sorted by frequency is logically equal to original array.\n"
#define TEST6_FAILED \
    "TEST 6 FAILED: "\
    "Array sorted by frequency NOT logically equal to original array.\n"

#define TEST7_PASSED "TEST 7 PASSED: Array now sorted by name.\n"
#define TEST7_FAILED "TEST 7 FAILED: Not sorted by name.\n"

#define TEST8_PASSED \
    "TEST 8 PASSED: " \
    "Array sorted by name is logically equal to original array.\n"
#define TEST8_FAILED \
    "TEST 8 FAILED: "\
    "Array sorted by name NOT logically equal to original array.\n"

//Define main related macros
#define BUFFER_SIZE 61 //+1 for '\0'
#define LINE_NAME_BUFFER 21 //+1 for '\0'
#define REQUEST_LINES_NUMBER "Enter number of lines. Then enter\n"
#define REQUEST_LINE_INFO "Enter line info. Then enter\n"

#define MAX_DIST 1000
#define MIN_DIST 0
#define MAX_DUR 100
#define MIN_DUR 10
#define MAX_FREQ 50
#define MIN_FREQ 1

#define EXPECTED_ARGC 2
#define MIN_NUM_LINES 1
#define EXPECTED_LINE_ARGS 4
#define DECIMAL_BASE 10

/**
 * Ensures supplied command is one of {duration,distance,frequency,name,test}.
 * @param cmd cmd passed in from CLI, this is argv[1].
 * @return true if cmd is valid, false otherwise.
 */
bool is_cmd_valid(char *cmd);

/**
 * Handles user input, filling up a BusLine array.\n
 * Note : This function performs in DYNAMIC OWNERSHIP state.\n
 * @param num_lines Required BusLine array length.
 * @return A pointer to a BusLine array, waiting to be sorted.\n
 * the returned pointer should be freed before program finishes.
 */
BusLine *input_handler(int num_lines);

/**
 * Creates new BusLine instance from user input, and assigned to address.
 * @param address The address to assign the new BusLine instance to.
 * @return true if BusLine is valid and inserted, false otherwise.
 */
bool get_next_line(BusLine *address);


/**
 * Checks validity of BusLine data, against exercise instruction.
 * @param line_name Array of chars representing BusLine name -
 * each in [a-z]U[0-9]
 * @param distance BusLine distance - int [0,1000].
 * @param duration BusLine duration - int [10,100].
 * @param frequency BusLine frequency - int [1,50].
 * @return true if BusLine valid, false otherwise.
 */
bool is_line_valid(char line_name[],
                   int distance,
                   int duration,
                   int frequency);

/**
 * Perform command logic as received as user input from cli.
 * @param array BusLine array to perform on.
 * @param num_lines Size of BusLine array.
 * @param command One of {duration, distance, frequency, name, name}.
 */
void perform_command(BusLine *array, int num_lines, char command[]);

/**
 * Performs all tests logic, in case user command is 'test'.
 * @param array BusLine array to test on.
 * @param num_lines Size of BusLine array.
 */
void perform_tests(BusLine *array, int num_lines);

/**
 * **This function should not be called on its own**\n
 * Performs test1.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test1(int num_lines, BusLine *cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test2.
 * @param array Original BusLine array as constructed in main.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test2(BusLine* array, int num_lines, BusLine* cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test3.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test3(int num_lines, BusLine *cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test4.
 * @param array Original BusLine array as constructed in main.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test4(BusLine* array, int num_lines, BusLine* cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test5.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test5(int num_lines, BusLine *cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test6.
 * @param array Original BusLine array as constructed in main.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test6(BusLine* array, int num_lines, BusLine* cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test7.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test7(int num_lines, BusLine *cpy_array);

/**
 * **This function should not be called on its own**\n
 * Performs test8.
 * @param array Original BusLine array as constructed in main.
 * @param num_lines Size of BusLine cpy_array.
 * @param cpy_array A copy of the original array, as constructed in main.
 */
void perform_test8(BusLine* array, int num_lines, BusLine* cpy_array);

/**
 * Prints BusLine array cells in the form of
 * <line_name>,<distance>,<duration>,<frequency>
 * @param array
 * @param num_lines
 */
void print_array(BusLine *array, int num_lines);

/**
 * Create a new copy of a BusLine array.\n
 * Note : This function performs in DYNAMIC OWNERSHIP state.\n
 * @return A BusLine pointer - a beginning of an array located on the heap.\n
 * copy_array should be freed before program finishes.
 */
BusLine *copy_array(BusLine* array, int num_lines);

/**
 * Perform sort_lines logic.\n
 * Note : This function performs in DYNAMIC OWNERSHIP state.
 * @param argc Argument count as received from cli.
 * @param argv List of char*, each representing an argument received from cli.
 * @return EXIT_SUCCESS on success, EXIT_FAILURE otherwise.
 */
int main (int argc, char *argv[])
{
    if (argc != EXPECTED_ARGC || !is_cmd_valid(argv[1]))
    {
        printf(ERR_INVALID_CMD);
        return EXIT_FAILURE;
    }
    //Get required array size
    printf(REQUEST_LINES_NUMBER);
    char buffer[BUFFER_SIZE];
    //Receive user input, input is assumed correct.
    int num_lines = 0;
    if (!fgets(buffer, BUFFER_SIZE, stdin))
    {
        return EXIT_FAILURE;
    }
    num_lines = (int)strtol(buffer, NULL, DECIMAL_BASE);
    while (num_lines < MIN_NUM_LINES)
    {//Keep receiving numbers until first integer. (int > 0)
        printf(ERR_INVALID_NUM_LINES);
        printf(REQUEST_LINES_NUMBER);
        if (!fgets(buffer, BUFFER_SIZE, stdin))
        {
            return EXIT_FAILURE;
        }
        num_lines = (int)strtol(buffer, NULL, DECIMAL_BASE);
    }
    //Perform required command via C wrapper
    BusLine *array = input_handler(num_lines);
    if (!array)
    {
        return EXIT_FAILURE;
    }
    if (run_sort_bus_lines(array, num_lines, argv[1]) != EXIT_SUCCESS)
    {
        free(array);
        return EXIT_FAILURE;
    }
    if (strcmp(argv[1],"test") != 0) //command wasn't test
    {
        print_array(array, num_lines);
    }
    free(array);
    return EXIT_SUCCESS;
}

bool is_cmd_valid(char *cmd)
{
    if (!strcmp(cmd, "duration") ||
        !strcmp(cmd, "distance") ||
        !strcmp(cmd, "frequency") ||
        !strcmp(cmd, "name") ||
        !strcmp(cmd, "test"))
    {
        return true;
    }
    return false;
}

BusLine *input_handler(int num_lines)
{
    BusLine *array = malloc(num_lines * sizeof(*array));
    if (!array)
    {
        return NULL;
    }
    //Start receiving bus lines information.
    int i = 0;
    while (i < num_lines)
    {
        if (get_next_line(array+i))
        {//NextLine received and integrated
            i++;
        }
    }
    return array;
}

bool get_next_line(BusLine *address)
{
    char buffer[BUFFER_SIZE];
    char line_name[LINE_NAME_BUFFER] = {0};
    int distance,duration,frequency;
    distance = duration = frequency = 0;

    printf(REQUEST_LINE_INFO);
    if (!fgets(buffer,BUFFER_SIZE,stdin))
    {
        return false;
    }
    int res = sscanf(buffer,"%[^,],%d,%d,%d",
        line_name,&distance,&duration,&frequency);
    if (res == EOF || res != EXPECTED_LINE_ARGS)
    {//Input failed.
        return false;
    }
    if (is_line_valid(line_name,distance,duration,frequency))
    {//BusLine entry can be created
        strcpy(address->name, line_name);
        address->distance = distance;
        address->duration = duration;
        address->frequency = frequency;
        return true;
    }
    return false; // Something failed.
}

bool is_line_valid(char line_name[],
                   int distance,
                   int duration,
                   int frequency)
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

void perform_command(BusLine *array, int num_lines, char command[])
{//Command must be valid, otherwise we wouldn't get here.
    //Perform a weird switch-case for string comparisons
    if (!strcmp(command,"distance"))
    {//Command : distance
        bus_quick_sort(array,array+num_lines-1,DISTANCE);
    }
    else if (! strcmp(command,"duration"))
    {//Command : duration
        bus_quick_sort(array,array+num_lines-1,DURATION);
    }
    else if (!strcmp(command,"frequency"))
    {//Command : frequency
        bus_quick_sort(array,array+num_lines-1,FREQUENCY);
    }
    else if (!strcmp(command,"name"))
    {//Command : name
        bus_bubble_sort(array,array+num_lines-1);
    }
    else
    {//Command : test
        perform_tests(array, num_lines);
    }
}

int run_sort_bus_lines(BusLine *lines, int num_lines, const char *command)
{
    if (!lines || num_lines < MIN_NUM_LINES || !command || !is_cmd_valid((char *)command))
    {
        return EXIT_FAILURE;
    }
    perform_command(lines, num_lines, (char *)command);
    return EXIT_SUCCESS;
}

void perform_tests(BusLine *array, int num_lines)
{//Array is populated
    BusLine *cpy_array = copy_array(array, num_lines);
    if (!cpy_array)
    {//copy functions was unsuccessful, probably due to malloc
        return;
    }
    //Copy successful. perform tests on cpy_array against original array.
    perform_test1(num_lines, cpy_array);
    perform_test2(array, num_lines, cpy_array);
    perform_test3(num_lines, cpy_array);
    perform_test4(array, num_lines, cpy_array);
    perform_test5(num_lines, cpy_array);
    perform_test6(array, num_lines, cpy_array);
    perform_test7(num_lines, cpy_array);
    perform_test8(array, num_lines, cpy_array);

    free(cpy_array);
}

BusLine *copy_array(BusLine* array, int num_lines)
{
    BusLine *copy = malloc(num_lines * sizeof(*array));
    if (!copy)
    {
        return NULL;
    }
    //Received a good address in heap.
    for (int i = 0 ; i < num_lines; i++)
    {
        *(copy+i) = *(array+i); //Copies BusLine entries in memory.
    }
    return copy;
}

void perform_test1(int num_lines, BusLine* cpy_array)
{
    bus_quick_sort(cpy_array,cpy_array+num_lines-1,DISTANCE);
    if (is_sorted_by_distance(cpy_array,cpy_array+num_lines-1))
    {
        printf(TEST1_PASSED);
    }
    else
    {
        printf(TEST1_FAILED);
    }
}

void perform_test2(BusLine* array, int num_lines, BusLine* cpy_array)
{
    if (is_equal(cpy_array,cpy_array+num_lines-1,
                 array,array+num_lines-1))
    {
        printf(TEST2_PASSED);
    }
    else
    {
        printf(TEST2_FAILED);
    }
}

void perform_test3(int num_lines, BusLine* cpy_array)
{
    bus_quick_sort(cpy_array,cpy_array+num_lines-1,DURATION);
    if (is_sorted_by_duration(cpy_array,cpy_array+num_lines-1))
    {
        printf(TEST3_PASSED);
    }
    else
    {
        printf(TEST3_FAILED);
    }
}

void perform_test4(BusLine* array, int num_lines, BusLine* cpy_array)
{
    if (is_equal(cpy_array,cpy_array+num_lines-1,
                 array,array+num_lines-1))
    {
        printf(TEST4_PASSED);
    }
    else
    {
        printf(TEST4_FAILED);
    }
}

void perform_test5(int num_lines, BusLine* cpy_array)
{
    bus_quick_sort(cpy_array,cpy_array+num_lines-1,FREQUENCY);
    if (is_sorted_by_frequency(cpy_array,cpy_array+num_lines-1))
    {
        printf(TEST5_PASSED);
    }
    else
    {
        printf(TEST5_FAILED);
    }
}

void perform_test6(BusLine* array, int num_lines, BusLine* cpy_array)
{
    if (is_equal(cpy_array,cpy_array+num_lines-1,
                 array,array+num_lines-1))
    {
        printf(TEST6_PASSED);
    }
    else
    {
        printf(TEST6_FAILED);
    }
}

void perform_test7(int num_lines, BusLine* cpy_array)
{
    bus_bubble_sort(cpy_array,cpy_array+num_lines-1);
    if (is_sorted_by_name(cpy_array,cpy_array+num_lines-1))
    {
        printf(TEST7_PASSED);
    }
    else
    {
        printf(TEST7_FAILED);
    }
}

void perform_test8(BusLine* array, int num_lines, BusLine* cpy_array)
{
    if (is_equal(cpy_array,cpy_array+num_lines-1,
                 array,array+num_lines-1))
    {
        printf(TEST8_PASSED);
    }
    else
    {
        printf(TEST8_FAILED);
    }
}

void print_array(BusLine *array, int num_lines)
{
    for (int i = 0; i < num_lines; i++)
    {
        printf("%s,%d,%d,%d\n",
                      array[i].name,
                      array[i].distance,
                      array[i].duration,
                      array[i].frequency);
    }
}