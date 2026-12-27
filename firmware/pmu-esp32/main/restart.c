#include "restart.h"

#include <stddef.h>
#include <string.h>

#include "board.h"
#include "esp_attr.h"
#include "esp_private/panic_internal.h"
#include "esp_system.h"
#include "hal/gpio_ll.h"
#include "pmu/params.h"

typedef struct {
    uint32_t magic;
    uint32_t crashes;
    uint32_t off;
    uint32_t fresh;                      /* switched on with the button while the ESP32 was still supplied */
    uint32_t crc;
} record_t;
#define MAGIC 0x52544D50u                /* "PMTR" */

static RTC_NOINIT_ATTR record_t rec;
static uint8_t reason;
static bool cold;

static uint32_t rec_crc(void) { return pmu_crc32((const uint8_t *)&rec, offsetof(record_t, crc)); }
static void seal(void) { rec.magic = MAGIC; rec.crc = rec_crc(); }

void restart_init(void)
{
    esp_reset_reason_t r = esp_reset_reason();
    reason = (uint8_t)r;
    bool warm = r == ESP_RST_SW || r == ESP_RST_PANIC || r == ESP_RST_INT_WDT || r == ESP_RST_TASK_WDT ||
                r == ESP_RST_WDT || r == ESP_RST_CPU_LOCKUP;
    if (!warm || rec.magic != MAGIC || rec.crc != rec_crc()) memset(&rec, 0, sizeof rec);
    if (warm && r != ESP_RST_SW) rec.crashes++;
    cold = !warm || rec.fresh;
    rec.fresh = 0;
    seal();
}

uint8_t restart_reason(void) { return reason; }
uint8_t restart_crash_count(void) { return rec.crashes > 255 ? 255 : (uint8_t)rec.crashes; }

void restart_stable(void)
{
    if (!rec.crashes) return;
    rec.crashes = 0;
    seal();
}

#ifdef PMU_QEMU
RTC_NOINIT_ATTR uint32_t qemu_crash_hook;
#endif

void restart_set_off(bool off)
{
    rec.off = off;
    rec.fresh = !off;
    seal();
}

bool restart_off(void) { return rec.off != 0; }
bool restart_cold(void) { return cold; }

void __real_esp_panic_handler(panic_info_t *info);
void IRAM_ATTR __wrap_esp_panic_handler(panic_info_t *info)
{
    gpio_ll_set_level(&GPIO, PIN_MOTION_REQUEST, 0);
    gpio_ll_set_level(&GPIO, PIN_DRIVE_REQUEST, 0);
    gpio_ll_set_level(&GPIO, PIN_MOTION_RESET, 0);
#ifdef PMU_QEMU
    qemu_crash_hook = 0xC0FFEEu;
#endif
    __real_esp_panic_handler(info);
}
