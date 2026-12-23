/* ZU3 zu N36-01/N36-02: ein Start des ESP32 je Prozess. Flash und NVS liegen in Dateien. Unverändert: storage.c, esp_ota_ops.c,
 * Bootloader-Auswahl (Auszug). Nachgebildet: Partitionen, NVS, Programmprüfung (Magic + Prüfsumme), Neustart = Prozessende 3.
 * Aufruf: ota_welt FLASH NVS [update DATEI]   Rückgabe 3 = Neustart, 0 = läuft */
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/param.h>
#include "esp_err.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_flash_partitions.h"
#include "esp_image_format.h"
#include "esp_flash_encrypt.h"
#include "bootloader_common.h"
#include "esp_app_desc.h"
#include "nvs.h"
#include "sdkconfig.h"
#include "storage.h"
#define FL 0x624000u
static const char *TAG = "boot";
static uint8_t F[FL];
static const char *ffile, *nfile;
static uint32_t nvs_seen; static bool nvs_da;
static const esp_partition_t PT[] = {
    {0, ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_OTA, 0xd000, 0x2000, 4096, "otadata", 0, 0},
    {0, ESP_PARTITION_TYPE_APP, 0x10, 0x10000, 0x200000, 4096, "ota_0", 0, 0}, {0, ESP_PARTITION_TYPE_APP, 0x11, 0x210000, 0x200000, 4096, "ota_1", 0, 0},
    {0, ESP_PARTITION_TYPE_DATA, 0x40, 0x410000, 0x2000, 4096, "params", 0, 0}, {0, ESP_PARTITION_TYPE_DATA, 0x41, 0x412000, 0x2000, 4096, "battery", 0, 0},
    {0, ESP_PARTITION_TYPE_DATA, 0x42, 0x414000, 0x10000, 4096, "eventlog", 0, 0}, {0, ESP_PARTITION_TYPE_DATA, 0x43, 0x424000, 0x100000, 4096, "recordings", 0, 0},
    {0, ESP_PARTITION_TYPE_DATA, 0x44, 0x524000, 0x100000, 4096, "trend", 0, 0}};
#define NP (sizeof PT / sizeof PT[0])
static const esp_partition_t *ZP[NP + 1];
static void sichern(void) { FILE *f = fopen(ffile, "wb"); fwrite(F, 1, FL, f); fclose(f); f = fopen(nfile, "wb"); if (nvs_da) fwrite(&nvs_seen, 4, 1, f); fclose(f); }
void esp_restart(void) { sichern(); exit(3); }
const esp_partition_t *esp_partition_find_first(esp_partition_type_t t, esp_partition_subtype_t s, const char *l)
{ for (size_t i = 0; i < NP; i++) if (PT[i].type == t && (s == ESP_PARTITION_SUBTYPE_ANY || PT[i].subtype == s) && (!l || !strcmp(l, PT[i].label))) return &PT[i]; return NULL; }
static int itn;
esp_partition_iterator_t esp_partition_find(esp_partition_type_t t, esp_partition_subtype_t s, const char *l)
{ (void)s; (void)l; itn = 0; for (size_t i = 0; i < NP; i++) if (PT[i].type == t) ZP[itn++] = &PT[i]; ZP[itn] = NULL; return itn ? ZP : NULL; }
const esp_partition_t *esp_partition_get(esp_partition_iterator_t i) { return *i; }
esp_partition_iterator_t esp_partition_next(esp_partition_iterator_t i) { return i[1] ? i + 1 : NULL; }
void esp_partition_iterator_release(esp_partition_iterator_t i) { (void)i; }
const esp_partition_t *esp_partition_verify(const esp_partition_t *p) { return p; }
esp_err_t esp_partition_read(const esp_partition_t *p, size_t o, void *d, size_t n) { memcpy(d, F + p->address + o, n); return ESP_OK; }
esp_err_t esp_partition_write(const esp_partition_t *p, size_t o, const void *d, size_t n) { const uint8_t *q = d; for (size_t i = 0; i < n; i++) F[p->address + o + i] &= q[i]; return ESP_OK; }
esp_err_t esp_partition_erase_range(const esp_partition_t *p, size_t o, size_t n) { memset(F + p->address + o, 0xFF, n); return ESP_OK; }
esp_err_t esp_partition_copy(const esp_partition_t *a, uint32_t b, const esp_partition_t *c, uint32_t d, size_t e) { (void)a; (void)b; (void)c; (void)d; (void)e; return ESP_FAIL; }
esp_err_t esp_partition_mmap(const esp_partition_t *p, size_t o, size_t n, int m, const void **r, esp_partition_mmap_handle_t *h) { (void)n; (void)m; *r = F + p->address + o; *h = 1; return ESP_OK; }
void esp_partition_munmap(esp_partition_mmap_handle_t h) { (void)h; }
uint32_t esp_rom_crc32_le(uint32_t crc, const uint8_t *b, uint32_t n) { crc = ~crc; while (n--) { crc ^= *b++; for (int k = 0; k < 8; k++) crc = crc & 1 ? crc >> 1 ^ 0xEDB88320u : crc >> 1; } return ~crc; }
#include "auszug_common.inc"
esp_err_t esp_image_verify(esp_image_load_mode_t m, const esp_partition_pos_t *p, esp_image_metadata_t *d)
{ (void)m; const uint8_t *b = F + p->offset; uint32_t n, c; if (b[0] != 0xE9) return ESP_FAIL; memcpy(&n, b + 8, 4); if (n < 1024 || n > p->size) return ESP_FAIL; memcpy(&c, b + n - 4, 4); d->image_len = n; return esp_rom_crc32_le(0, b, n - 4) == c ? ESP_OK : ESP_FAIL; }
/* Bootloader */
typedef struct { esp_partition_pos_t ota_info, factory, test, ota[16]; uint32_t app_count; } bootloader_state_t;
#define FACTORY_INDEX (-1)
#define INVALID_INDEX (-99)
#define FLASH_SECTOR_SIZE 0x1000
static bool ota_has_initial_contents;
static esp_err_t bootloader_common_read_otadata(const esp_partition_pos_t *i, esp_ota_select_entry_t *o) { memcpy(o, F + i->offset, sizeof *o); memcpy(o + 1, F + i->offset + 4096, sizeof *o); return ESP_OK; }
static esp_err_t write_otadata(esp_ota_select_entry_t *o, uint32_t off, bool w) { (void)w; memset(F + off, 0xFF, 4096); memcpy(F + off, o, sizeof *o); return ESP_OK; }
#include "auszug_utility.inc"
static uint32_t lauf_adr;
size_t spi_flash_cache2phys(const void *x) { (void)x; return lauf_adr + 0x1000; }
const esp_app_desc_t *esp_app_get_description(void) { return (const esp_app_desc_t *)(F + lauf_adr + 32); }
esp_err_t nvs_open(const char *n, int m, nvs_handle_t *h) { (void)n; (void)m; *h = 1; return ESP_OK; }
esp_err_t nvs_get_u32(nvs_handle_t h, const char *k, uint32_t *v) { (void)h; if (strcmp(k, "rb_seen")) abort(); if (!nvs_da) return 0x1102; *v = nvs_seen; return ESP_OK; }
esp_err_t nvs_set_u32(nvs_handle_t h, const char *k, uint32_t v) { (void)h; if (strcmp(k, "rb_seen")) abort(); nvs_seen = v; nvs_da = true; return ESP_OK; }
esp_err_t nvs_commit(nvs_handle_t h) { (void)h; return ESP_OK; }
void nvs_close(nvs_handle_t h) { (void)h; }
int main(int c, char **v)
{
    ffile = v[1]; nfile = v[2];
    FILE *f = fopen(ffile, "rb"); if (fread(F, 1, FL, f) != FL) return 9; fclose(f);
    f = fopen(nfile, "rb"); if (f) { nvs_da = fread(&nvs_seen, 4, 1, f) == 1; fclose(f); }
    bootloader_state_t bs = {.ota_info = {0xd000, 0x2000}, .app_count = 2, .ota = {{0x10000, 0x200000}, {0x210000, 0x200000}}};
    int i = bootloader_utility_get_selected_boot_partition(&bs);
    esp_image_metadata_t md;
    if (esp_image_verify(0, &bs.ota[i], &md) != ESP_OK) { printf("   Bootloader: ota_%d ungültig\n", i); i ^= 1; }
    if (ota_has_initial_contents) { esp_ota_select_entry_t o; memset(&o, 0xFF, sizeof o); o.ota_seq = i + 1; o.ota_state = ESP_OTA_IMG_VALID; o.crc = bootloader_common_ota_select_crc(&o); write_otadata(&o, 0xd000, false); }
    lauf_adr = bs.ota[i].offset;
    uint8_t verh = F[lauf_adr + 512];                  /* 0 gut, 1 stürzt vor storage_boot_state ab, 2 danach, 3 wird nicht bestätigt */
    printf("   Start ota_%d, Programm %s (%s): ", i, esp_app_get_description()->version, (const char *[]){"gut", "stürzt früh ab", "stürzt spät ab", "wird nicht bestätigt"}[verh]);
    if (verh == 1) { printf("Absturz vor storage_boot_state()\n"); esp_restart(); }
    storage_init();
    uint32_t other = 0; uint8_t b = storage_boot_state(&other);
    if (b == PMU_BOOT_PENDING_VERIFY) printf("wartet auf Bestätigung");
    else if (b == PMU_BOOT_AFTER_ROLLBACK) printf("UPDATE_ROLLED_BACK (Version %u.%u.%u)", other >> 16, other >> 8 & 255, other & 255);
    else printf("normaler Start, keine Meldung");
    printf(", rb_seen=%08x\n", nvs_da ? nvs_seen : 0);
    if (verh == 2) { printf("      Absturz danach\n"); esp_restart(); }
    const pmu_update_port_t *p = storage_ota_port();
    if (b == PMU_BOOT_PENDING_VERIFY) { if (verh == 3) { printf("      Frist abgelaufen, storage_rollback_and_restart()\n"); storage_rollback_and_restart(); } printf("      bestätigt: %d\n", p->confirm(p->ctx)); }
    if (c > 4 && !strcmp(v[3], "update")) {
        static uint8_t d[65536]; f = fopen(v[4], "rb"); size_t n = fread(d, 1, sizeof d, f); fclose(f);
        bool ok = p->begin(p->ctx, (uint32_t)n);
        for (size_t o = 0; ok && o < n; o += 4088) ok = p->write(p->ctx, (uint32_t)o, d + o, (uint32_t)MIN(4088, n - o));
        ok = ok && p->finish(p->ctx) && p->select(p->ctx);
        printf("   Update mit %s: %s, PMU_RESTART\n", strrchr(v[4], '/') + 1, ok ? "installiert" : "gescheitert"); esp_restart();
    }
    sichern(); return 0;
}
