/*
 * Only in the bench build:
 *   idf.py -B build/bench -DPMU_BENCH=1 -DPROJECT_VER=0.99.0 build
 * Single keys on the service UART (J21) provoke the failures whose effect on the motion gate has to be measured on the
 * board (TP21, TP34): c = crash, r = restart of the ESP32 alone, h = the control task hangs. Version 0.99 shows on
 * the service page that this image is loaded. Never leave it on the robot.
 */
#include "bench.h"

#include <stdbool.h>
#include <stdlib.h>

#include "esp_log.h"
#include "esp_rom_uart.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "bench";
static volatile bool hang;

void bench_hang_point(void) { while (hang) {} }

static void keys(void *arg)
{
    (void)arg;
    for (;;) {
        uint8_t c = 0;
        while (esp_rom_output_rx_one_char(&c) == 0) {
            if (c != 'c' && c != 'r' && c != 'h') continue;
            ESP_LOGW(TAG, "key %c", c);
            vTaskDelay(pdMS_TO_TICKS(50));                       /* let the line out first */
            if (c == 'c') abort();
            if (c == 'r') esp_restart();
            hang = true;
        }
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}

void bench_start(void)
{
    ESP_LOGW(TAG, "BENCH BUILD: keys c = crash, r = restart, h = control task hangs. Not for the robot.");
    xTaskCreatePinnedToCore(keys, "bench", 3072, NULL, 1, NULL, 0);
}
