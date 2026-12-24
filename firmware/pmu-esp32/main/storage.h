#pragma once
/*
 * Flash areas of partitions.csv for the core, and the program area access for the update over CAN.
 * params: two 4 KiB sectors used alternately (the newest valid copy wins, a cut save leaves the older one).
 * eventlog, trend, battery: rings of 32-byte entries; a sector is erased before the first entry of it is written.
 * recordings: 16 slots of 64 KiB, erased sector by sector with a pause so that the control task keeps running.
 */
#include <stdbool.h>

#include "pmu/app.h"

void storage_init(void);
pmu_param_storage_t storage_params(void);
pmu_log_storage_t storage_ring(const char *label);   /* "eventlog", "trend" or "battery" */
const pmu_rec_storage_t *storage_recordings(void);
pmu_defect_storage_t storage_defects(void);          /* known defects, in NVS */

/* From now on ring entries wait in RAM until the flash task writes them (before: written at once). */
void storage_background(void);
/* From the control task every cycle. quiet: motion is being enabled, no flash work now. long_allowed: motion is
 * locked, sectors may be erased ahead. */
void storage_mode(bool quiet, bool long_allowed);
/* Flash task: writes the oldest waiting entry; false if there is none. */
bool storage_write_pending(void);
/* Flash task: erases the next sector of one ring if it is not blank yet; false if there is nothing to do. */
bool storage_erase_ahead(void);
/* Waits until no entry is waiting (before a restart and before the self-hold is released). */
bool storage_sync(uint32_t timeout_ms);
uint32_t storage_write_errors(void);                 /* failed background writes since the last call */

/* Update over CAN (ESP-IDF OTA with boot loader rollback). */
const pmu_update_port_t *storage_ota_port(void);
/* What the boot loader started; *other = rejected version after a rollback (reported once). */
uint8_t storage_boot_state(uint32_t *other);
uint32_t storage_firmware_version(void);             /* PROJECT_VER "a.b.c" as a * 65536 + b * 256 + c */
/* Marks the running image invalid and restarts into the previous one (does not return). */
void storage_rollback_and_restart(void);
