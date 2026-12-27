/*
 * PMU firmware on the ESP32-S3 (board Rev A5): platform layer around the portable core pmu_core.
 *
 * Tasks
 *   pmu_ctl     core 1, high priority: every 1 ms CAN frames into the core and ISO-TP pacing; every 10 ms inputs,
 *               measurement, pmu_app_step, outputs. Only this task calls the core, except the two flash jobs below.
 *   pmu_can_rx  core 1, highest priority: TWAI receive into two queues (heartbeat and commands first).
 *   pmu_flash   core 0, low priority: update jobs (pmu_app_update_work), recordings (pmu_app_rec_write), log entries.
 *   pmu_led     core 0: LED strip patterns.
 *
 * Nothing here moves a drive by itself: ESP_MOTION_REQUEST, ESP_DRIVE_REQUEST and ESP_MOTION_RESET follow the core, which
 * enables motion only on MOTION_ENABLE from Linux and with all conditions of the contract met.
 */
#include <stdatomic.h>

#include "board.h"
#include "can.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "led.h"
#include "pmu/app.h"
#include "restart.h"
#include "storage.h"

static const char *TAG = "pmu";
static pmu_app_t app;                         /* about 70 KB, static on purpose */
static TaskHandle_t flash_task;
static _Atomic int rec_state;                 /* 0 idle, 1 writing, 2 written */
static _Atomic int rec_slot;

#define JOB_UPDATE 1u
#define JOB_RECORDING 2u
#define STEP_MS 10u
#define FRAMES_PER_PASS 8                     /* a flood of frames must not hold up the control step */
#define SYNC_MS 300u                          /* log entries still waiting before a restart or before switching off */
#define CRASH_GIVE_UP 8u                      /* so many crashes in a row: do not even take over the self-hold */

#ifndef CONFIG_ESP_TASK_WDT_PANIC
#error "CONFIG_ESP_TASK_WDT_PANIC must be set: a hanging control task has to restart the ESP32 (sdkconfig.defaults)"
#endif

#ifdef PMU_BENCH
#include "bench.h"
#endif
#ifdef PMU_QEMU
bool qemu_check_before_init(uint8_t boot);
void qemu_check_after_init(pmu_app_t *app, uint8_t boot);
#endif

static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }

static void flash_worker(void *arg)
{
    (void)arg;
    for (;;) {
        uint32_t jobs = 0;
        xTaskNotifyWait(0, UINT32_MAX, &jobs, pdMS_TO_TICKS(20));
        pmu_app_update_work(&app);                               /* does nothing unless a job is pending */
        while (storage_write_pending()) {}
        if (jobs & JOB_RECORDING) {
            atomic_store(&rec_slot, pmu_app_rec_write(&app, storage_recordings()));
            atomic_store(&rec_state, 2);
        }
        storage_erase_ahead();
    }
}

static void control_step(uint32_t now)
{
    static uint32_t supervise_ms;
    pmu_raw_t raw;
    board_read(&raw);
    pmu_pins_t pins;
    pmu_app_step(&app, &raw, now, &pins);
    if (!pins.main_hold) storage_sync(SYNC_MS);                  /* POWER_OFF must be in the log */
    board_write(&pins);
    storage_mode(pins.flash_quiet, pins.motion_locked);
    led_set(pins.led_state, pins.led_live, (uint16_t)pmu_param_get(&app.params, PMU_P_LED_COUNT),
            (uint8_t)pmu_param_get(&app.params, PMU_P_LED_BRIGHTNESS_PCT));

    if (pins.update_work) xTaskNotify(flash_task, JOB_UPDATE, eSetBits);
    if (pins.rec_pending && atomic_load(&rec_state) == 0) {
        atomic_store(&rec_state, 1);
        xTaskNotify(flash_task, JOB_RECORDING, eSetBits);
    }
    if (atomic_load(&rec_state) == 2) {
        pmu_app_rec_done(&app, atomic_load(&rec_slot), now);
        atomic_store(&rec_state, 0);
    }
    if ((uint32_t)(now - supervise_ms) >= 100u) {
        supervise_ms = now;
        pmu_app_bus_off(&app, can_supervise(&app.can_errors), now);
        app.ev.log_write_errors += storage_write_errors();
        if (now >= PMU_STABLE_MS) restart_stable();
    }
    if (pins.rollback) {                                         /* FW-83: not confirmed in time */
        ESP_LOGW(TAG, "update not confirmed: back to the previous firmware");
        storage_sync(SYNC_MS);
        board_hold_for_restart();
        storage_rollback_and_restart();
    }
    if (pins.restart_off || pins.restart_on) {                   /* switched off, or on again, on a bench supply */
        storage_sync(SYNC_MS);
        restart_set_off(pins.restart_off);
        esp_restart();                                           /* the self-hold stays released until the next start */
    }
    if (pins.restart_requested) {                                /* PMU_RESTART, e.g. after UPDATE_END */
        ESP_LOGI(TAG, "restart");
        storage_sync(SYNC_MS);
        board_hold_for_restart();
        esp_restart();
    }
}

static void control_task(void *arg)
{
    (void)arg;
    ESP_ERROR_CHECK(esp_task_wdt_add(NULL));
    uint32_t next = now_ms();
    for (;;) {
#ifdef PMU_BENCH
        bench_hang_point();
#endif
        vTaskDelay(1);
        uint32_t now = now_ms();
        can_frame_t f;
        for (int i = 0; i < FRAMES_PER_PASS && can_next(&f); i++) pmu_app_can_rx(&app, f.id, f.dlc, f.data, now);
        pmu_app_poll_bulk(&app, now);
        if ((int32_t)(now - next) < 0) continue;
        next += STEP_MS;
        if ((int32_t)(now - next) >= 0) next = now + STEP_MS;    /* after a flash pause: go on, do not catch up */
        control_step(now);
        esp_task_wdt_reset();
    }
}

void app_main(void)
{
    restart_init();
    /* Before anything that takes time or may fail. */
    board_safe_outputs(!restart_off() && restart_crash_count() < CRASH_GIVE_UP);
    led_start();                                                 /* BOOTING while the flash is searched */
    storage_init();
    board_init();
    uint32_t other = 0;
    uint8_t boot = storage_boot_state(&other);
    can_start();                               /* before the core, so that POWER_ON goes out on the bus */
#ifdef PMU_QEMU
    qemu_check_before_init(boot);
#endif
    const pmu_app_config_t cfg = {.params = storage_params(), .log = storage_ring("eventlog"),
                                  .trend = storage_ring("trend"), .battery = storage_ring("battery"),
                                  .defects = storage_defects(), .send = can_send, .off = restart_off(),
                                  .cold_start = restart_cold(),
                                  .firmware_version = storage_firmware_version(), .reset_reason = restart_reason(),
                                  .crash_count = restart_crash_count()};
    pmu_app_init(&app, &cfg, now_ms());
    pmu_app_set_update(&app, storage_ota_port(), boot, other);
    pmu_app_set_recordings(&app, storage_recordings());
    storage_background();
#ifdef PMU_QEMU
    qemu_check_after_init(&app, boot);
#endif
    ESP_LOGI(TAG, "firmware %u.%u.%u, start %s, reset reason %u, crashes %u, ready after %u ms",
             (unsigned)(cfg.firmware_version >> 16), (unsigned)(cfg.firmware_version >> 8 & 255),
             (unsigned)(cfg.firmware_version & 255),
             boot == PMU_BOOT_PENDING_VERIFY ? "after update, waiting for UPDATE_CONFIRM"
             : boot == PMU_BOOT_AFTER_ROLLBACK ? "after rollback" : "normal",
             cfg.reset_reason, cfg.crash_count, (unsigned)now_ms());
    xTaskCreatePinnedToCore(flash_worker, "pmu_flash", 6144, NULL, 2, &flash_task, 0);
    xTaskCreatePinnedToCore(control_task, "pmu_ctl", 8192, NULL, configMAX_PRIORITIES - 2, NULL, 1);
#ifdef PMU_BENCH
    bench_start();
#endif
}
