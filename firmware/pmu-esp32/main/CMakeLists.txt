# PMU_QEMU (idf.py -B build/qemu -DPMU_QEMU=1 build): emulator variant without ADC, CAN and LED, with the flash and
# update checks of qemu_check.c. Never flash it onto a board.
# PMU_BENCH: keys on the service UART provoke a crash, a restart and a hanging control task (bench.c). Bench only.
set(srcs main.c board.c can.c led.c storage.c restart.c)
if(PMU_QEMU)
    list(APPEND srcs qemu_check.c)
endif()
if(PMU_BENCH)
    list(APPEND srcs bench.c)
endif()
idf_component_register(SRCS ${srcs}
                       INCLUDE_DIRS .
                       REQUIRES pmu_core driver esp_driver_gpio esp_driver_gptimer esp_driver_i2c esp_driver_rmt esp_adc app_update
                                esp_partition nvs_flash esp_timer esp_app_format bootloader_support)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Werror)
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler")   # restart.c: gate off in a crash
if(PMU_BENCH)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE PMU_BENCH=1)
endif()
if(PMU_QEMU)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE PMU_QEMU=1)
    set_source_files_properties(board.c PROPERTIES COMPILE_OPTIONS "-Wno-unused-function;-Wno-unused-variable")
endif()
