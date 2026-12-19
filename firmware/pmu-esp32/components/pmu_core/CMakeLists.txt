# pmu_core: portable core of the PMU firmware. No ESP-IDF dependency, so it builds and is tested on a PC.
# The parameter and event tables are generated at build time from contracts/hardware/pmu-*.yaml.
set(PMU_REPO_ROOT ${CMAKE_CURRENT_LIST_DIR}/../../../..)
set(PMU_GEN_DIR ${CMAKE_CURRENT_BINARY_DIR}/generated)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
add_custom_command(
    OUTPUT ${PMU_GEN_DIR}/pmu_params_gen.c ${PMU_GEN_DIR}/pmu_params_gen.h
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_LIST_DIR}/../../tools/gen_params.py ${PMU_GEN_DIR}
    DEPENDS ${CMAKE_CURRENT_LIST_DIR}/../../tools/gen_params.py
            ${PMU_REPO_ROOT}/tools/contracts/check_pmu_parameters.py
            ${PMU_REPO_ROOT}/contracts/hardware/pmu-parameters.yaml
            ${PMU_REPO_ROOT}/contracts/hardware/pmu-events.yaml
    COMMENT "Generating PMU parameter tables from the contract")
set(PMU_CORE_SRCS src/params.c src/param_service.c src/proto.c src/events.c src/measure.c src/monitor.c
    src/lifecycle.c src/motion.c src/app.c src/recorder.c src/battery.c src/isotp.c src/update.c src/sha256.c ${PMU_GEN_DIR}/pmu_params_gen.c)

if(ESP_PLATFORM)
    message(FATAL_ERROR "The ESP-IDF build of pmu_core is not set up yet (next step).")
else()
    add_library(pmu_core STATIC ${PMU_CORE_SRCS})
    target_include_directories(pmu_core PUBLIC include ${PMU_GEN_DIR})
    target_link_libraries(pmu_core PUBLIC m)
endif()
