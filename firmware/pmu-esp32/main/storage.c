#include "storage.h"

#include <stdatomic.h>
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
#define PARAM_MAGIC 0x32554D50u          /* "PMU2" */
typedef struct { uint32_t magic, seq, len, crc; } copy_header_t;
enum { COPY_NONE, COPY_DAMAGED, COPY_GOOD };

static uint32_t copy_crc(const copy_header_t *h, const uint8_t *data)
{
    return pmu_crc32_more(pmu_crc32((const uint8_t *)&h->seq, 8), data, h->len);     /* sequence, length and data */
}

/* A cut save leaves an erased sector or data without a header: no copy. A header with a wrong checksum is damage. */
static int copy_check(const esp_partition_t *p, uint32_t off, copy_header_t *h, uint8_t *buf, size_t cap)
{
    if (esp_partition_read(p, off, h, sizeof *h) != ESP_OK || h->magic != PARAM_MAGIC) return COPY_NONE;
    if (h->len > cap || h->len > SECTOR - sizeof *h ||
        esp_partition_read(p, off + sizeof *h, buf, h->len) != ESP_OK || copy_crc(h, buf) != h->crc)
        return COPY_DAMAGED;
    return COPY_GOOD;
}

/* Index of the newest good copy or -1; *seq: highest sequence number of any copy, *damaged: number of damaged ones. */
static int newest_copy(const esp_partition_t *p, uint8_t *buf, size_t cap, uint32_t *seq, int *damaged)
{
    int which = -1;
    uint32_t best = 0;
    *seq = 0;
    *damaged = 0;
    for (int i = 0; i < 2; i++) {
        copy_header_t h;
        int c = copy_check(p, (uint32_t)i * SECTOR, &h, buf, cap);
        if (c == COPY_DAMAGED) (*damaged)++;
        if (c != COPY_GOOD) continue;
        if (which < 0 || h.seq > best) { which = i; best = h.seq; }
        if (h.seq > *seq) *seq = h.seq;
    }
    return which;
}

static bool params_load(void *ctx, uint8_t *buf, size_t cap, size_t *len)
{
    copy_header_t h;
    uint32_t seq;
    int damaged, i = newest_copy(ctx, buf, cap, &seq, &damaged);
    if (i < 0) return false;
    copy_check(ctx, (uint32_t)i * SECTOR, &h, buf, cap);        /* buf may hold the other copy */
    *len = h.len;
    return true;
}

static uint8_t copy_buf[SECTOR];

static bool params_damaged(void *ctx)
{
    uint32_t seq;
    int damaged;
    newest_copy(ctx, copy_buf, sizeof copy_buf, &seq, &damaged);
    return damaged > 0;
}

static bool params_save(void *ctx, const uint8_t *buf, size_t len)
{
    const esp_partition_t *p = ctx;
    uint32_t seq;
    int damaged, i = newest_copy(p, copy_buf, sizeof copy_buf, &seq, &damaged);
    uint32_t off = i == 0 ? SECTOR : 0;                         /* write over the older or the damaged copy */
    copy_header_t h = {PARAM_MAGIC, seq + 1, (uint32_t)len, 0};
    if (len > SECTOR - sizeof h) return false;
    h.crc = copy_crc(&h, buf);
    return esp_partition_erase_range(p, off, SECTOR) == ESP_OK &&
           esp_partition_write(p, off + sizeof h, buf, len) == ESP_OK &&
           esp_partition_write(p, off, &h, sizeof h) == ESP_OK;  /* header last */
}

pmu_param_storage_t storage_params(void)
{
    return (pmu_param_storage_t){params_load, params_save, params_damaged, (void *)find("params")};
}

/* ---- rings of 32-byte entries --------------------------------------------------------------------------------- */
/* An erase stops both processor cores for typically 70 ms, at most 500 ms (module data sheet). Therefore, once the
 * control task runs, entries wait in RAM and the flash task writes them; it erases the next sector ahead while motion
 * is locked, and leaves the flash alone while motion is being enabled. */
#define ERASE_PAUSE_MS 25                                        /* lets several control cycles run between erases */
#define QUEUE_N 128u                       /* restoring all start values logs up to 80 changes at once */

typedef struct {
    const esp_partition_t *p;
    uint32_t next;                                               /* slot after the last one written */
    bool known;
} ring_t;
static ring_t rings[3];
typedef struct { ring_t *r; uint32_t slot; uint8_t e[PMU_LOG_ENTRY_SIZE]; } pending_t;
static pending_t queue[QUEUE_N];
static uint32_t q_head, q_count;                                 /* q_head: oldest entry */
static portMUX_TYPE q_lock = portMUX_INITIALIZER_UNLOCKED;
static _Atomic bool background, quiet, long_work;
static _Atomic uint32_t write_errors;
static uint8_t sector[SECTOR];                                   /* read-ahead while the core searches the rings */
static const esp_partition_t *sector_p;
static uint32_t sector_no;

static bool blank(const esp_partition_t *p, uint32_t off)
{
    uint32_t w[64];
    for (uint32_t o = 0; o < SECTOR; o += sizeof w) {
        if (esp_partition_read(p, off + o, w, sizeof w) != ESP_OK) return false;
        for (size_t i = 0; i < 64; i++) if (w[i] != 0xFFFFFFFFu) return false;
    }
    return true;
}

static void pause_after_erase(void)
{
    if (atomic_load(&background)) vTaskDelay(pdMS_TO_TICKS(ERASE_PAUSE_MS));
}

static bool write_now(ring_t *r, uint32_t slot, const uint8_t *e)
{
    uint32_t off = slot * PMU_LOG_ENTRY_SIZE;
    if (off % SECTOR == 0 && !blank(r->p, off)) {
        if (esp_partition_erase_range(r->p, off, SECTOR) != ESP_OK) return false;
        pause_after_erase();
    }
    r->next = (slot + 1) % (r->p->size / PMU_LOG_ENTRY_SIZE);
    r->known = true;
    return esp_partition_write(r->p, off, e, PMU_LOG_ENTRY_SIZE) == ESP_OK;
}

static bool ring_write(void *ctx, uint32_t slot, const uint8_t e[PMU_LOG_ENTRY_SIZE])
{
    ring_t *r = ctx;
    if (!r->p) return false;
    if (!atomic_load(&background)) {
        sector_p = NULL;
        return write_now(r, slot, e);
    }
    bool ok = false;
    portENTER_CRITICAL(&q_lock);
    if (q_count < QUEUE_N) {
        pending_t *q = &queue[(q_head + q_count) % QUEUE_N];
        q->r = r;
        q->slot = slot;
        memcpy(q->e, e, PMU_LOG_ENTRY_SIZE);
        q_count++;
        ok = true;
    }
    portEXIT_CRITICAL(&q_lock);
    return ok;
}

static bool ring_read(void *ctx, uint32_t slot, uint8_t e[PMU_LOG_ENTRY_SIZE])
{
    ring_t *r = ctx;
    if (!r->p) return false;
    uint32_t off = slot * PMU_LOG_ENTRY_SIZE;
    if (atomic_load(&background)) {
        bool found = false;
        portENTER_CRITICAL(&q_lock);
        for (uint32_t i = q_count; i-- > 0 && !found;) {
            const pending_t *q = &queue[(q_head + i) % QUEUE_N];
            if (q->r == r && q->slot == slot) { memcpy(e, q->e, PMU_LOG_ENTRY_SIZE); found = true; }
        }
        portEXIT_CRITICAL(&q_lock);
        return found || esp_partition_read(r->p, off, e, PMU_LOG_ENTRY_SIZE) == ESP_OK;
    }
    if (sector_p != r->p || sector_no != off / SECTOR) {         /* start: 290 sectors instead of 35 000 reads */
        sector_p = NULL;
        if (esp_partition_read(r->p, off - off % SECTOR, sector, SECTOR) != ESP_OK) return false;
        sector_p = r->p;
        sector_no = off / SECTOR;
        if (sector_no % 32 == 31) vTaskDelay(1);
    }
    memcpy(e, sector + off % SECTOR, PMU_LOG_ENTRY_SIZE);
    return true;
}

pmu_log_storage_t storage_ring(const char *label)
{
    static size_t used;
    ring_t *r = NULL;
    const esp_partition_t *p = find(label);
    for (size_t i = 0; i < used; i++) if (rings[i].p == p) r = &rings[i];
    if (!r) { r = &rings[used++]; r->p = p; }
    return (pmu_log_storage_t){p ? p->size / PMU_LOG_ENTRY_SIZE : 0, ring_write, ring_read, r, SECTOR / PMU_LOG_ENTRY_SIZE};
}

void storage_background(void) { sector_p = NULL; atomic_store(&background, true); }

void storage_mode(bool is_quiet, bool long_allowed)
{
    atomic_store(&quiet, is_quiet);
    atomic_store(&long_work, long_allowed);
}

static void wait_until_allowed(void) { while (atomic_load(&quiet)) vTaskDelay(pdMS_TO_TICKS(5)); }

bool storage_write_pending(void)
{
    pending_t q;
    portENTER_CRITICAL(&q_lock);
    bool any = q_count > 0;
    if (any) q = queue[q_head];
    portEXIT_CRITICAL(&q_lock);
    if (!any) return false;
    wait_until_allowed();
    if (!write_now(q.r, q.slot, q.e)) atomic_fetch_add(&write_errors, 1);
    portENTER_CRITICAL(&q_lock);                                 /* stays readable from the queue until it is written */
    q_head = (q_head + 1) % QUEUE_N;
    q_count--;
    portEXIT_CRITICAL(&q_lock);
    return true;
}

bool storage_erase_ahead(void)
{
    for (size_t i = 0; i < sizeof rings / sizeof rings[0]; i++) {
        ring_t *r = &rings[i];
        if (!r->p || !r->known || !atomic_load(&long_work)) continue;
        uint32_t off = (r->next * PMU_LOG_ENTRY_SIZE / SECTOR + (r->next * PMU_LOG_ENTRY_SIZE % SECTOR ? 1 : 0)) * SECTOR %
                       r->p->size;
        if (blank(r->p, off)) continue;
        if (esp_partition_erase_range(r->p, off, SECTOR) != ESP_OK) atomic_fetch_add(&write_errors, 1);
        pause_after_erase();
        return true;
    }
    return false;
}

bool storage_sync(uint32_t timeout_ms)
{
    for (uint32_t t = 0; t < timeout_ms; t++) {
        portENTER_CRITICAL(&q_lock);
        bool empty = q_count == 0;
        portEXIT_CRITICAL(&q_lock);
        if (empty) return true;
        vTaskDelay(1);
    }
    return false;
}

uint32_t storage_write_errors(void) { return atomic_exchange(&write_errors, 0); }

/* ---- recordings ------------------------------------------------------------------------------------------------- */
#define REC_SLOT 0x10000u

static bool rec_erase(void *ctx, uint16_t slot)
{
    for (uint32_t o = 0; o < REC_SLOT; o += SECTOR) {
        wait_until_allowed();
        if (blank(ctx, slot * REC_SLOT + o)) continue;
        if (esp_partition_erase_range(ctx, slot * REC_SLOT + o, SECTOR) != ESP_OK) return false;
        pause_after_erase();
    }
    return true;
}
static bool rec_write(void *ctx, uint16_t slot, uint32_t off, const uint8_t *d, uint32_t n)
{
    wait_until_allowed();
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

/* ---- known defects ---------------------------------------------------------------------------------------------- */
static uint32_t defects_load(void *ctx)
{
    (void)ctx;
    nvs_handle_t h;
    uint32_t v = 0;
    if (nvs_open("pmu", NVS_READONLY, &h) != ESP_OK) return 0;
    nvs_get_u32(h, "defects", &v);
    nvs_close(h);
    return v;
}

static void defects_save(void *ctx, uint32_t flags)
{
    (void)ctx;
    nvs_handle_t h;
    if (nvs_open("pmu", NVS_READWRITE, &h) != ESP_OK) { atomic_fetch_add(&write_errors, 1); return; }
    if (nvs_set_u32(h, "defects", flags) != ESP_OK || nvs_commit(h) != ESP_OK) atomic_fetch_add(&write_errors, 1);
    nvs_close(h);
}

pmu_defect_storage_t storage_defects(void) { return (pmu_defect_storage_t){defects_load, defects_save, NULL}; }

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
