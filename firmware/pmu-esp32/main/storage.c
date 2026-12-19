#include "storage.h"

#include <stdio.h>
#include <string.h>

#include "esp_app_desc.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"

static const char *TAG = "storage";
#define SECTOR 4096u

static const esp_partition_t *find(const char *label)
{
    const esp_partition_t *p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, label);
    if (!p) ESP_LOGE(TAG, "partition %s missing", label);
    return p;
}

void storage_init(void)
{
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        e = nvs_flash_init();
    }
    ESP_ERROR_CHECK(e);
}

/* ---- parameter set: two copies -------------------------------------------------------------------------------- */
#define PARAM_MAGIC 0x53554D50u          /* "PMUS" */
typedef struct { uint32_t magic, seq, len, crc; } copy_header_t;

static bool copy_valid(const esp_partition_t *p, uint32_t off, copy_header_t *h, uint8_t *buf, size_t cap)
{
    if (esp_partition_read(p, off, h, sizeof *h) != ESP_OK || h->magic != PARAM_MAGIC || h->len > cap ||
        h->len > SECTOR - sizeof *h)
        return false;
    return esp_partition_read(p, off + sizeof *h, buf, h->len) == ESP_OK && pmu_crc32(buf, h->len) == h->crc;
}

static int newest_copy(const esp_partition_t *p, uint8_t *buf, size_t cap, copy_header_t *best)
{
    int which = -1;
    for (int i = 0; i < 2; i++) {
        copy_header_t h;
        if (copy_valid(p, i * SECTOR, &h, buf, cap) && (which < 0 || h.seq > best->seq)) { which = i; *best = h; }
    }
    return which;
}

static bool params_load(void *ctx, uint8_t *buf, size_t cap, size_t *len)
{
    copy_header_t h;
    int i = newest_copy(ctx, buf, cap, &h);
    if (i < 0) return false;
    copy_valid(ctx, (uint32_t)i * SECTOR, &h, buf, cap);      /* buf may hold the other copy */
    *len = h.len;
    return true;
}

static bool params_save(void *ctx, const uint8_t *buf, size_t len)
{
    static uint8_t tmp[SECTOR];
    const esp_partition_t *p = ctx;
    copy_header_t old;
    int i = newest_copy(p, tmp, sizeof tmp, &old);
    uint32_t off = i == 0 ? SECTOR : 0;                         /* write over the older copy */
    copy_header_t h = {PARAM_MAGIC, i < 0 ? 1 : old.seq + 1, (uint32_t)len, pmu_crc32(buf, len)};
    return len <= SECTOR - sizeof h && esp_partition_erase_range(p, off, SECTOR) == ESP_OK &&
           esp_partition_write(p, off + sizeof h, buf, len) == ESP_OK &&
           esp_partition_write(p, off, &h, sizeof h) == ESP_OK;  /* header last */
}

pmu_param_storage_t storage_params(void) { return (pmu_param_storage_t){params_load, params_save, (void *)find("params")}; }

/* ---- rings of 32-byte entries --------------------------------------------------------------------------------- */
static bool ring_write(void *ctx, uint32_t slot, const uint8_t e[PMU_LOG_ENTRY_SIZE])
{
    const esp_partition_t *p = ctx;
    uint32_t off = slot * PMU_LOG_ENTRY_SIZE;
    if (off % SECTOR == 0 && esp_partition_erase_range(p, off, SECTOR) != ESP_OK) return false;
    return esp_partition_write(p, off, e, PMU_LOG_ENTRY_SIZE) == ESP_OK;
}

static bool ring_read(void *ctx, uint32_t slot, uint8_t e[PMU_LOG_ENTRY_SIZE])
{
    return esp_partition_read(ctx, slot * PMU_LOG_ENTRY_SIZE, e, PMU_LOG_ENTRY_SIZE) == ESP_OK;
}

pmu_log_storage_t storage_ring(const char *label)
{
    const esp_partition_t *p = find(label);
    return (pmu_log_storage_t){p ? p->size / PMU_LOG_ENTRY_SIZE : 0, ring_write, ring_read, (void *)p};
}

/* ---- recordings ------------------------------------------------------------------------------------------------- */
#define REC_SLOT 0x10000u

static bool rec_erase(void *ctx, uint16_t slot)
{
    for (uint32_t o = 0; o < REC_SLOT; o += SECTOR) {
        if (esp_partition_erase_range(ctx, slot * REC_SLOT + o, SECTOR) != ESP_OK) return false;
        vTaskDelay(1);                                           /* let the control task run between sectors */
    }
    return true;
}
static bool rec_write(void *ctx, uint16_t slot, uint32_t off, const uint8_t *d, uint32_t n)
{
    return esp_partition_write(ctx, slot * REC_SLOT + off, d, n) == ESP_OK;
}
static bool rec_read(void *ctx, uint16_t slot, uint32_t off, uint8_t *d, uint32_t n)
{
    return esp_partition_read(ctx, slot * REC_SLOT + off, d, n) == ESP_OK;
}

const pmu_rec_storage_t *storage_recordings(void)
{
    static pmu_rec_storage_t st;
    const esp_partition_t *p = find("recordings");
    st = (pmu_rec_storage_t){p ? (uint16_t)(p->size / REC_SLOT) : 0, REC_SLOT, rec_erase, rec_write, rec_read, (void *)p};
    return &st;
}

/* ---- program area (OTA) ---------------------------------------------------------------------------------------- */
static esp_ota_handle_t ota;
static const esp_partition_t *ota_target;
static bool ota_open, ota_bad_image;

static bool ota_begin(void *ctx, uint32_t size)
{
    (void)ctx;
    (void)size;
    if (ota_open) { esp_ota_abort(ota); ota_open = false; }
    ota_bad_image = false;
    ota_target = esp_ota_get_next_update_partition(NULL);
    /* Sequential writes: each block erases only the sectors it needs, so the control task is never held long. */
    ota_open = ota_target && esp_ota_begin(ota_target, OTA_WITH_SEQUENTIAL_WRITES, &ota) == ESP_OK;
    return ota_open;
}
static bool ota_write(void *ctx, uint32_t off, const uint8_t *d, uint32_t n)
{
    (void)ctx;
    (void)off;                                                   /* the core checks the order */
    if (!ota_open) return false;
    if (ota_bad_image) return true;                              /* refused at UPDATE_END as "image invalid" */
    esp_err_t e = esp_ota_write(ota, d, n);
    if (e == ESP_ERR_OTA_VALIDATE_FAILED) { ota_bad_image = true; return true; }   /* not an ESP32 image */
    return e == ESP_OK;
}
static bool ota_finish(void *ctx)
{
    (void)ctx;
    if (!ota_open) return false;
    ota_open = false;
    if (ota_bad_image) { esp_ota_abort(ota); return false; }
    esp_err_t e = esp_ota_end(ota);                              /* checks the image format and its own hash */
    if (e != ESP_OK) ESP_LOGW(TAG, "image check failed: %s", esp_err_to_name(e));
    return e == ESP_OK;
}
static bool ota_select(void *ctx)
{
    (void)ctx;
    return ota_target && esp_ota_set_boot_partition(ota_target) == ESP_OK;
}
static void ota_cancel(void *ctx)
{
    (void)ctx;
    if (ota_open) { esp_ota_abort(ota); ota_open = false; }
    const esp_partition_t *run = esp_ota_get_running_partition();
    if (esp_ota_get_boot_partition() != run) esp_ota_set_boot_partition(run);   /* keep the running image */
}
static bool ota_confirm(void *ctx)
{
    (void)ctx;
    return esp_ota_mark_app_valid_cancel_rollback() == ESP_OK;
}

const pmu_update_port_t *storage_ota_port(void)
{
    static pmu_update_port_t port;
    const esp_partition_t *next = esp_ota_get_next_update_partition(NULL);
    port = (pmu_update_port_t){next ? next->size : 0, ota_begin, ota_write, ota_finish, ota_select, ota_cancel,
                               ota_confirm, NULL};
    return &port;
}

static uint32_t parse_version(const char *s)
{
    unsigned a = 0, b = 0, c = 0;
    if (s[0] == 'v') s++;
    if (sscanf(s, "%u.%u.%u", &a, &b, &c) != 3 || b > 255 || c > 255 || a > 65535) return 0;
    return a << 16 | b << 8 | c;
}

uint32_t storage_firmware_version(void) { return parse_version(esp_app_get_description()->version); }

uint8_t storage_boot_state(uint32_t *other)
{
    *other = 0;
    esp_ota_img_states_t st;
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY)
        return PMU_BOOT_PENDING_VERIFY;
    const esp_partition_t *bad = esp_ota_get_last_invalid_partition();
    esp_app_desc_t d;
    if (!bad || esp_ota_get_partition_description(bad, &d) != ESP_OK) return PMU_BOOT_NORMAL;
    /* Report a rollback once: remember the rejected image by the start of its hash. */
    uint32_t id;
    memcpy(&id, d.app_elf_sha256, sizeof id);
    nvs_handle_t h;
    uint32_t seen = 0;
    if (nvs_open("pmu", NVS_READWRITE, &h) != ESP_OK) return PMU_BOOT_NORMAL;
    nvs_get_u32(h, "rb_seen", &seen);
    bool fresh = seen != id;
    if (fresh) { nvs_set_u32(h, "rb_seen", id); nvs_commit(h); }
    nvs_close(h);
    if (!fresh) return PMU_BOOT_NORMAL;
    *other = parse_version(d.version);
    return PMU_BOOT_AFTER_ROLLBACK;
}

void storage_rollback_and_restart(void)
{
    esp_ota_mark_app_invalid_rollback_and_reboot();
    esp_restart();                                               /* not reached */
}
