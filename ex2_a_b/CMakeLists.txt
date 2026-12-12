cmake_minimum_required(VERSION 4.2)
project(ex2_agent_workspace C)

set(CMAKE_C_STANDARD 99)

include_directories(..)

add_executable(ex2_agent_workspace
        main.c
        main.h
        sort_bus_lines.c
        sort_bus_lines.h
        test_bus_lines.c
        test_bus_lines.h)

add_executable(visualize_sort
        visualize_sort.c
        sort_bus_lines.h
)