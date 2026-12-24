#include "led.h"

#include <stdatomic.h>
#include <string.h>

#include "board.h"
#include "driver/rmt_encoder.h"
#include "driver/rmt_tx.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "pmu/led.h"
#include "pmu/proto.h"

#define LED_MAX 300
#define FRAME_MS 20

static _Atomic uint32_t wanted;                 /* state | LIVE | count << 8 | brightness << 24 */
#define LIVE 0x80u
static _Atomic uint32_t fed_ms;                 /* time of the last led_set; 0 before the first one */
#define STALE_MS 1000u                          /* control task silent for longer: show the fault pattern */
static rmt_channel_handle_t chan;
static rmt_encoder_handle_t enc;
static uint8_t px[LED_MAX * 3];

static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }

void led_set(uint8_t state, bool live, uint16_t count, uint8_t brightness_pct)
{
    if (count > LED_MAX) count = LED_MAX;
    brightness_pct = pmu_led_dim(count, brightness_pct);
    atomic_store(&wanted, (uint32_t)state | (live ? LIVE : 0u) | (uint32_t)count << 8 | (uint32_t)brightness_pct << 24);
    atomic_store(&fed_ms, now_ms() | 1u);
}

/* 0..255 triangle over the period */
static uint32_t tri(uint32_t t, uint32_t period)
{
    uint32_t x = t % period * 510 / period;
    return x < 255 ? x : 510 - x;
}

static void put(int i, uint32_t r, uint32_t g, uint32_t b, uint32_t level)   /* level 0..255 incl. brightness */
{
    px[3 * i] = (uint8_t)(g * level / 255);
    px[3 * i + 1] = (uint8_t)(r * level / 255);
    px[3 * i + 2] = (uint8_t)(b * level / 255);
}

/* No picture flashes more than three times a second (photosensitive epilepsy). None is brighter than 455 of 255 per
 * colour added up (cyan): PMU_LED_FULL_MA counts on that. */
static void render(uint8_t state, int n, uint32_t bright, uint32_t t)
{
    memset(px, 0, sizeof px);
    for (int i = 0; i < n; i++) {
        switch (state) {
        case PMU_LC_BOOTING: put(i, 0, 0, 255, bright * (40 + tri(t, 2000) * 215 / 255) / 255); break;  /* pulsing blue */
        case PMU_LC_SELF_TEST: {                                                                          /* moving yellow */
            int head = (int)(t / 40 % (uint32_t)n), d = (i - head + n) % n;
            put(i, 255, 180, 0, d < n / 6 + 1 ? bright : bright / 8);
            break;
        }
        case PMU_LC_READY: put(i, 0, 255, 0, bright); break;                                              /* steady green */
        case PMU_LC_READY_LIMITED: put(i, 255, 120, 0, bright); break;                                    /* amber */
        case PMU_LC_OPERATING: {                                                                          /* cyan activity */
            int head = (int)(t / 25 % (uint32_t)n), d = (i - head + n) % n;
            put(i, 0, 200, 255, d < 3 ? bright : bright / 4);
            break;
        }
        case PMU_LC_FAULT: put(i, 255, 0, 0, t % 500 < 250 ? bright : 0); break;                          /* flashing red */
        case PMU_LC_SHUTTING_DOWN: put(i, 160, 0, 255, bright * (40 + tri(t, 2000) * 215 / 255) / 255); break;
        case PMU_LED_MOTION_WARNING: put(i, 255, 120, 0, t % 400 < 200 ? bright : 0); break;              /* fast amber */
        case PMU_LED_BUTTON_HELD: put(i, 160, 0, 255, t % 400 < 200 ? bright : 0); break;                 /* fast violet */
        case PMU_LED_BATTERY_EMPTY:                                        /* first tenth blinks red slowly, rest dark */
            if (i <= n / 10 && t % 1000 < 500) put(i, 255, 0, 0, bright);
            break;
        default: break;                                                                                   /* dark */
        }
    }
}

/* Drives live: both ends of the strip blink amber on top of any state. */
static void render_live(int n, uint32_t bright, uint32_t t)
{
    for (int i = 0; i < n; i++)
        if (i <= n / 10 || i >= n - 1 - n / 10) put(i, 255, 120, 0, t % 1000 < 500 ? bright : 0);
}

static void led_task(void *arg)
{
    (void)arg;
    rmt_transmit_config_t tc = {.loop_count = 0};
    TickType_t last = xTaskGetTickCount();
    for (uint32_t t = 0;; t += FRAME_MS) {
        uint32_t w = atomic_load(&wanted);
        int n = (int)(w >> 8 & 0xFFFF);
        uint32_t bright = (w >> 24) * 255 / 100;
        uint32_t fed = atomic_load(&fed_ms);
        bool stale = fed && (uint32_t)(now_ms() - fed) > STALE_MS;
        render(stale ? PMU_LC_FAULT : (uint8_t)(w & ~LIVE), n, bright, t);
        if (w & LIVE) render_live(n, bright, t);
        if (n > 0 && rmt_transmit(chan, enc, px, (size_t)n * 3, &tc) == ESP_OK) rmt_tx_wait_all_done(chan, 50);
        vTaskDelayUntil(&last, pdMS_TO_TICKS(FRAME_MS));
    }
}

#ifdef PMU_QEMU
void led_start(void) { (void)led_task; }      /* emulator: no RMT model */
#else
void led_start(void)
{
    /* 20 MHz: T0H 0.35 us, T0L 0.9 us, T1H 0.7 us, T1L 0.55 us - inside the WS2812B and the SK6812 windows. */
    rmt_tx_channel_config_t cc = {.gpio_num = PIN_LED_DATA, .clk_src = RMT_CLK_SRC_DEFAULT, .resolution_hz = 20000000,
                                  .mem_block_symbols = 64, .trans_queue_depth = 2};
    ESP_ERROR_CHECK(rmt_new_tx_channel(&cc, &chan));
    rmt_bytes_encoder_config_t ec = {.bit0 = {.level0 = 1, .duration0 = 7, .level1 = 0, .duration1 = 18},
                                     .bit1 = {.level0 = 1, .duration0 = 14, .level1 = 0, .duration1 = 11},
                                     .flags.msb_first = 1};
    ESP_ERROR_CHECK(rmt_new_bytes_encoder(&ec, &enc));
    ESP_ERROR_CHECK(rmt_enable(chan));
    atomic_store(&wanted, PMU_LC_BOOTING | 60u << 8 | 40u << 24);   /* visible while the core still starts */
    xTaskCreatePinnedToCore(led_task, "pmu_led", 3072, NULL, 3, NULL, 0);
}
#endif
