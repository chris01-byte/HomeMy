/*
 * Only in the emulator build (idf.py -B build/qemu -DPMU_QEMU=1): checks the flash code of the platform layer on the
 * emulated ESP32-S3, where ADC, CAN and the LED driver are not available.
 *   Start 1: parameter copies, ring wrap-around with sector erase, recording slot, an invalid image is refused;
 *            then the core runs; after 3 s it must have stepped and logged; parameter set saved with
 *            update_confirm_s = 30; restart with the self-hold kept.
 *   Start 2: the saved parameter set and the event log must have survived the restart. Then a crash on purpose.
 *   Start 3: restart reason, crash counter, and the crash path must have run through the hook that closes the gate.
 * Prints "QEMU CHECK PASS" or "QEMU CHECK FAIL: n".
 * Not modelled by the emulator, to be checked on the bench: the output level of ESP_MOTION_REQUEST after a crash and
 * the task watchdog (a hanging control task).
 * Not covered: finishing an update and the rollback (the emulator crashes while the app verifies an image).
 */
#include <string.h>

#include "board.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "restart.h"
#include "storage.h"

static const char *TAG = "qemu";
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; ESP_LOGE(TAG, "FAIL %s:%d %s", __FILE__, __LINE__, #c); } } while (0)

static uint32_t stage(int set)
{
    nvs_handle_t h;
    uint32_t v = 0;
    if (nvs_open("qemu", NVS_READWRITE, &h) != ESP_OK) return 0;
    if (set >= 0) { nvs_set_u32(h, "stage", (uint32_t)set); nvs_commit(h); v = (uint32_t)set; }
    else nvs_get_u32(h, "stage", &v);
    nvs_close(h);
    return v;
}

static void check_storage(void)
{
    static uint8_t a[400], b[400], buf[512];
    size_t len = 0;
    pmu_param_storage_t ps = storage_params();
    CHECK(!ps.load(ps.ctx, buf, sizeof buf, &len) && !ps.damaged(ps.ctx));   /* blank flash */
    memset(a, 0x11, sizeof a);
    memset(b, 0x22, sizeof b);
    CHECK(ps.save(ps.ctx, a, 300) && ps.load(ps.ctx, buf, sizeof buf, &len) && len == 300 && !memcmp(buf, a, 300));
    CHECK(ps.save(ps.ctx, b, 400) && ps.load(ps.ctx, buf, sizeof buf, &len) && len == 400 && !memcmp(buf, b, 400));
    /* Damage the newest copy (its CRC field): the older copy must be used. */
    const esp_partition_t *pp = ps.ctx;
    uint32_t zero = 0, h0[4], h1[4];
    esp_partition_read(pp, 0, h0, 16);
    esp_partition_read(pp, 4096, h1, 16);
    uint32_t newest = h1[1] > h0[1] ? 4096 : 0;
    esp_partition_write(pp, newest + 12, &zero, 4);
    CHECK(ps.load(ps.ctx, buf, sizeof buf, &len) && len == 300 && !memcmp(buf, a, 300) && ps.damaged(ps.ctx));
    CHECK(ps.save(ps.ctx, b, 200) && ps.load(ps.ctx, buf, sizeof buf, &len) && len == 200 && !ps.damaged(ps.ctx));
    esp_partition_erase_range(pp, 0, pp->size);                         /* the core starts as a new PMU */

    pmu_log_storage_t r = storage_ring("battery");
    CHECK(r.capacity == 256);
    uint8_t e[32], g[32];
    for (uint32_t seq = 0; seq < 300; seq++) {                          /* wraps: sector 0 erased again */
        memset(e, (int)(seq & 0xFF), sizeof e);
        CHECK(r.write(r.ctx, seq % r.capacity, e));
    }
    /* Entry 256 went into slot 0 and erased sector 0 (slots 0-127): 128-299 remain, slots 44-127 are empty. */
    bool ring_ok = true;
    for (uint32_t seq = 128; seq < 300; seq++) {
        ring_ok = ring_ok && r.read(r.ctx, seq % r.capacity, g);
        memset(e, (int)(seq & 0xFF), sizeof e);
        ring_ok = ring_ok && !memcmp(e, g, 32);
    }
    CHECK(ring_ok);
    CHECK(r.read(r.ctx, 44, g) && g[0] == 0xFF && r.read(r.ctx, 127, g) && g[31] == 0xFF);
    const esp_partition_t *bp = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "battery");
    esp_partition_erase_range(bp, 0, bp->size);

    const pmu_rec_storage_t *rs = storage_recordings();
    CHECK(rs->slots == 16);
    CHECK(rs->erase(rs->ctx, 3));
    for (uint32_t o = 0; o < 65536; o += sizeof buf) {
        memset(buf, (int)(o >> 9), sizeof buf);
        CHECK(rs->write(rs->ctx, 3, o, buf, sizeof buf));
    }
    CHECK(rs->read(rs->ctx, 3, 65536 - 512, buf, 512) && buf[0] == 127 && buf[511] == 127);
    CHECK(rs->read(rs->ctx, 2, 0, buf, 16) && buf[0] == 0xFF);           /* neighbour slot untouched */
    ESP_LOGI(TAG, "storage checks done, %d failures", fails);
}

static void check_invalid_image(void)
{
    const pmu_update_port_t *p = storage_ota_port();
    static uint8_t chunk[4088];
    memset(chunk, 0x5A, sizeof chunk);                                   /* not an ESP32 application */
    CHECK(p->slot_size == 0x200000);
    CHECK(p->begin(p->ctx, sizeof chunk) && p->write(p->ctx, 0, chunk, sizeof chunk) && !p->finish(p->ctx));
    p->cancel(p->ctx);
    CHECK(esp_ota_get_boot_partition() == esp_ota_get_running_partition());
}

static pmu_app_t *APP;
extern uint32_t qemu_crash_hook;                                         /* restart.c: set by the crash path */

static void later(void *arg)
{
    uint32_t s = (uint32_t)(uintptr_t)arg;
    vTaskDelay(pdMS_TO_TICKS(3000));
    uint32_t newest = pmu_log_newest(&APP->ev);
    if (s == 0) {
        CHECK(pmu_param_get(&APP->params, PMU_P_UPTIME_S) >= 2);         /* the control task steps the core */
        CHECK(newest >= 2);                                              /* POWER_ON, PARAM_SET_INVALID, ... */
        CHECK(pmu_param_write(&APP->params, 0x0804, 30, true, PMU_SRC_PARAM_ACCESS) == PMU_PS_OK);
        CHECK(pmu_params_save(&APP->params) == PMU_PS_OK);
        nvs_handle_t h;
        if (nvs_open("qemu", NVS_READWRITE, &h) == ESP_OK) { nvs_set_u32(h, "newest", newest); nvs_close(h); }
        stage(1);
        if (fails) { ESP_LOGE(TAG, "QEMU CHECK FAIL: %d", fails); vTaskDelete(NULL); }
        ESP_LOGI(TAG, "restart with the self-hold kept");
        board_hold_for_restart();
        esp_restart();
    }
    uint32_t before = 0;
    nvs_handle_t h;
    if (nvs_open("qemu", NVS_READONLY, &h) == ESP_OK) { nvs_get_u32(h, "newest", &before); nvs_close(h); }
    CHECK(pmu_param_get(&APP->params, PMU_P_UPDATE_CONFIRM_S) == 30);   /* parameter set survived the restart */
    CHECK(pmu_params_set_valid(&APP->params));
    CHECK(before >= 2 && newest > before && pmu_log_oldest(&APP->ev) == 1);   /* log continues after the restart */
    stage(2);
    if (fails) { ESP_LOGE(TAG, "QEMU CHECK FAIL: %d", fails); vTaskDelete(NULL); }
    ESP_LOGI(TAG, "crash on purpose");
    qemu_crash_hook = 0;
    abort();
}

/* Before pmu_app_init. */
bool qemu_check_before_init(uint8_t boot)
{
    uint32_t s = stage(-1);
    ESP_LOGI(TAG, "stage %u, boot state %u, reset reason %u, crashes %u", (unsigned)s, boot, restart_reason(),
             restart_crash_count());
    CHECK(boot == PMU_BOOT_NORMAL);
    CHECK(restart_crash_count() == (s < 2 ? 0 : s - 1));
    CHECK(restart_cold() == (s == 0));                                   /* power-on, then restart, then crash */
    if (restart_crash_count() > 3) ESP_LOGE(TAG, "QEMU CHECK FAIL: crash loop");
    CHECK(s != 2 || (restart_reason() == ESP_RST_PANIC && qemu_crash_hook == 0xC0FFEEu));
    if (s == 0) {
        check_storage();
        check_invalid_image();
    }
    return true;
}

/* After pmu_app_init and pmu_app_set_update. */
void qemu_check_after_init(pmu_app_t *app, uint8_t boot)
{
    (void)boot;
    APP = app;
    uint32_t s = stage(-1);
    if (s < 2) xTaskCreate(later, "qemu_check", 4096, (void *)(uintptr_t)s, 1, NULL);
    if (s == 2) {
        stage(3);
        if (fails) ESP_LOGE(TAG, "QEMU CHECK FAIL: %d", fails);
        else ESP_LOGI(TAG, "QEMU CHECK PASS");
    }
}
