# pmu_core: portable core of the PMU firmware. Plain C11 without ESP-IDF calls: tested on a PC, and an ESP-IDF
# component in the ESP32 build (firmware/pmu-esp32/CMakeLists.txt).
# The parameter and event tables are generated at build time from contracts/hardware/pmu-*.yaml.
set(PMU_REPO_ROOT ${CMAKE_CURRENT_LIST_DIR}/../../../..)
set(PMU_GEN_DIR ${CMAKE_CURRENT_BINARY_DIR}/generated)
if(NOT ESP_PLATFORM)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
add_custom_command(
    OUTPUT ${PMU_GEN_DIR}/pmu_params_gen.c ${PMU_GEN_DIR}/pmu_params_gen.h
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_LIST_DIR}/../../tools/gen_params.py ${PMU_GEN_DIR}
    DEPENDS ${CMAKE_CURRENT_LIST_DIR}/../../tools/gen_params.py
            ${PMU_REPO_ROOT}/tools/contracts/check_pmu_parameters.py
            ${PMU_REPO_ROOT}/contracts/hardware/pmu-parameters.yaml
            ${PMU_REPO_ROOT}/contracts/hardware/pmu-events.yaml
    COMMENT "Generating PMU parameter tables from the contract")
endif()
set(PMU_CORE_SRCS src/params.c src/param_service.c src/proto.c src/events.c src/measure.c src/monitor.c
    src/lifecycle.c src/drive.c src/motion.c src/app.c src/recorder.c src/battery.c src/isotp.c src/update.c src/sha256.c src/ina228.c src/currents.c ${PMU_GEN_DIR}/pmu_params_gen.c)

if(ESP_PLATFORM)
    # ESP-IDF: the tables are generated when the project is configured; a change of the contract tables
    # configures again. The IDF Python environment brings PyYAML.
    if(NOT CMAKE_BUILD_EARLY_EXPANSION)
        idf_build_get_property(python PYTHON)
        execute_process(COMMAND ${python} ${CMAKE_CURRENT_LIST_DIR}/../../tools/gen_params.py ${PMU_GEN_DIR}
                        RESULT_VARIABLE gen_result)
        if(NOT gen_result EQUAL 0)
            message(FATAL_ERROR "Generating the PMU tables from the contract failed")
        endif()
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
                     ${PMU_REPO_ROOT}/contracts/hardware/pmu-parameters.yaml
                     ${PMU_REPO_ROOT}/contracts/hardware/pmu-events.yaml
                     ${CMAKE_CURRENT_LIST_DIR}/../../tools/gen_params.py)
    endif()
    idf_component_register(SRCS ${PMU_CORE_SRCS} INCLUDE_DIRS include ${PMU_GEN_DIR})
    target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Werror)
else()
    add_library(pmu_core STATIC ${PMU_CORE_SRCS})
    target_include_directories(pmu_core PUBLIC include ${PMU_GEN_DIR})
    target_link_libraries(pmu_core PUBLIC m)
endif()
