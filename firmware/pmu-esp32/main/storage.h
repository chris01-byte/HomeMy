#pragma once
/*
 * Flash areas of partitions.csv for the core, and the program area access for the update over CAN.
 * params: two 4 KiB sectors used alternately (the newest valid copy wins, a cut save leaves the older one).
 * eventlog, trend, battery: rings of 32-byte entries; a sector is erased when the first entry of it is written.
 * recordings: 16 slots of 64 KiB, erased sector by sector so that the control task keeps running.
 */
#include "pmu/app.h"

void storage_init(void);
pmu_param_storage_t storage_params(void);
pmu_log_storage_t storage_ring(const char *label);   /* "eventlog", "trend" or "battery" */
const pmu_rec_storage_t *storage_recordings(void);

/* Update over CAN (ESP-IDF OTA with boot loader rollback). */
const pmu_update_port_t *storage_ota_port(void);
/* What the boot loader started; *other = rejected version after a rollback (reported once). */
uint8_t storage_boot_state(uint32_t *other);
uint32_t storage_firmware_version(void);             /* PROJECT_VER "a.b.c" as a * 65536 + b * 256 + c */
/* Marks the running image invalid and restarts into the previous one (does not return). */
void storage_rollback_and_restart(void);
