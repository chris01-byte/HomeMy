# ESP-IDF project of the PMU firmware (ESP32-S3-WROOM-1-N8 on board Rev A3).
#   . $IDF_PATH/export.sh && idf.py -B build/esp32 build
# Host tests and the simulated PMU have their own CMake projects in test_host/ and sim/.
cmake_minimum_required(VERSION 3.16)
set(PROJECT_VER "0.1.0")            # reported as firmware_version (0x0001) and read by Linux before UPDATE_CONFIRM
set(SDKCONFIG "${CMAKE_BINARY_DIR}/sdkconfig")   # generated in the build directory, never committed
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(pmu_esp32)
