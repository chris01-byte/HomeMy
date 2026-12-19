/*
 * PMU firmware on the ESP32-S3 (board Rev A3): platform layer around the portable core pmu_core.
 *
 * Tasks
 *   pmu_ctl     core 1, high priority: every 1 ms CAN frames into the core and ISO-TP pacing; every 10 ms inputs,
 *               measurement, pmu_app_step, outputs. Only this task calls the core, except the two flash jobs below.
 *   pmu_can_rx  core 1, highest priority: TWAI receive into a queue.
 *   pmu_flash   core 0, low priority: update jobs (pmu_app_update_work) and writing recordings (pmu_app_rec_write).
 *   pmu_led     core 0: LED strip patterns.
 *
 * Nothing here moves a drive by itself: ESP_MOTION_REQUEST and ESP_MOTION_RESET follow the core, which enables
 * motion only on MOTION_ENABLE from Linux and with all conditions of the contract met.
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
#include "storage.h"

static const char *TAG = "pmu";
static pmu_app_t app;                         /* about 70 KB, static on purpose */
static QueueHandle_t rxq;
static TaskHandle_t flash_task;
static _Atomic int rec_state;                 /* 0 idle, 1 writing, 2 written */
static _Atomic int rec_slot;

#define JOB_UPDATE 1u
#define JOB_RECORDING 2u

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
        xTaskNotifyWait(0, UINT32_MAX, &jobs, pdMS_TO_TICKS(100));
        pmu_app_update_work(&app);                               /* does nothing unless a job is pending */
        if (jobs & JOB_RECORDING) {
            atomic_store(&rec_slot, pmu_app_rec_write(&app, storage_recordings()));
            atomic_store(&rec_state, 2);
        }
    }
}

static void control_task(void *arg)
{
    (void)arg;
    ESP_ERROR_CHECK(esp_task_wdt_add(NULL));
    TickType_t last = xTaskGetTickCount();
    for (uint32_t tick = 0;; tick++) {
        vTaskDelayUntil(&last, 1);
        uint32_t now = now_ms();
        can_frame_t f;
        while (xQueueReceive(rxq, &f, 0) == pdTRUE) pmu_app_can_rx(&app, f.id, f.dlc, f.data, now);
        pmu_app_poll_bulk(&app, now);
        if (tick % 10) continue;

        pmu_raw_t raw;
        board_read(&raw);
        pmu_pins_t pins;
        pmu_app_step(&app, &raw, now, &pins);
        board_write(&pins);
        led_set(pins.led_state, (uint16_t)pmu_param_get(&app.params, PMU_P_LED_COUNT),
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
        if (tick % 100 == 0) app.can_errors += can_supervise();
        if (pins.rollback) {                                     /* FW-83: not confirmed in time */
            ESP_LOGW(TAG, "update not confirmed: back to the previous firmware");
            board_hold_for_restart();
            storage_rollback_and_restart();
        }
        if (pins.restart_requested) {                            /* PMU_RESTART, e.g. after UPDATE_END */
            ESP_LOGI(TAG, "restart");
            board_hold_for_restart();
            esp_restart();
        }
        esp_task_wdt_reset();
    }
}

void app_main(void)
{
    board_keep_main_hold();
    storage_init();
    board_init();
    uint32_t other = 0;
    uint8_t boot = storage_boot_state(&other);
    uint32_t version = storage_firmware_version();
    rxq = can_start();                         /* before the core, so that POWER_ON goes out on the bus */
#ifdef PMU_QEMU
    qemu_check_before_init(boot);
#endif
    pmu_app_init(&app, storage_params(), storage_ring("eventlog"), storage_ring("trend"), storage_ring("battery"),
                 can_send, NULL, version, now_ms());
    pmu_app_set_update(&app, storage_ota_port(), boot, other);
    pmu_app_set_recordings(&app, storage_recordings());
#ifdef PMU_QEMU
    qemu_check_after_init(&app, boot);
#endif
    ESP_LOGI(TAG, "firmware %u.%u.%u, start %s", (unsigned)(version >> 16), (unsigned)(version >> 8 & 255),
             (unsigned)(version & 255),
             boot == PMU_BOOT_PENDING_VERIFY ? "after update, waiting for UPDATE_CONFIRM"
             : boot == PMU_BOOT_AFTER_ROLLBACK ? "after rollback" : "normal");
    led_start();
    xTaskCreatePinnedToCore(flash_worker, "pmu_flash", 6144, NULL, 2, &flash_task, 0);
    xTaskCreatePinnedToCore(control_task, "pmu_ctl", 8192, NULL, configMAX_PRIORITIES - 2, NULL, 1);
}
