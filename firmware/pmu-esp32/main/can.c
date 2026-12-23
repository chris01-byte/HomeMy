#include "can.h"

#include <string.h>

#include "board.h"
#include "driver/twai.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "pmu/proto.h"

static const char *TAG = "can";
static QueueHandle_t urgent, normal;
static volatile uint32_t errors;

static void rx_task(void *arg)
{
    (void)arg;
    for (;;) {
        twai_message_t m;
        if (twai_receive(&m, portMAX_DELAY) != ESP_OK) continue;
        if (m.extd || m.rtr || m.identifier < 0x300 || m.identifier > 0x33F) continue;   /* joints use 29-bit ids */
        can_frame_t f = {.id = (uint16_t)m.identifier, .dlc = m.data_length_code};
        memcpy(f.data, m.data, sizeof f.data);
        if (xQueueSend(f.id <= PMU_ID_TIME_SYNC ? urgent : normal, &f, 0) != pdTRUE) errors++;
    }
}

bool can_next(can_frame_t *f)
{
    return xQueueReceive(urgent, f, 0) == pdTRUE || xQueueReceive(normal, f, 0) == pdTRUE;
}

#ifdef PMU_QEMU
/* Emulator: no TWAI model; nothing is received or sent. */
void can_start(void)
{
    (void)rx_task;
    (void)TAG;
    urgent = xQueueCreate(4, sizeof(can_frame_t));
    normal = xQueueCreate(4, sizeof(can_frame_t));
}
void can_send(void *ctx, uint16_t id, const uint8_t data[8]) { (void)ctx; (void)id; (void)data; }
uint32_t can_supervise(uint32_t *e) { (void)e; return 0; }
#else
void can_start(void)
{
    twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT(PIN_CAN_TX, PIN_CAN_RX, TWAI_MODE_NORMAL);
    g.tx_queue_len = 64;
    g.rx_queue_len = 128;
    g.alerts_enabled = TWAI_ALERT_NONE;
    twai_timing_config_t t = TWAI_TIMING_CONFIG_1MBITS();
    /* Hardware filter on id bits 10..6 = 0b01100 (0x300-0x33F); the receive task checks the rest. */
    twai_filter_config_t f = {.acceptance_code = 0x300u << 21, .acceptance_mask = ~(0x7C0u << 21), .single_filter = true};
    urgent = xQueueCreate(32, sizeof(can_frame_t));
    normal = xQueueCreate(256, sizeof(can_frame_t));
    ESP_ERROR_CHECK(twai_driver_install(&g, &t, &f));
    ESP_ERROR_CHECK(twai_start());
    xTaskCreatePinnedToCore(rx_task, "pmu_can_rx", 3072, NULL, configMAX_PRIORITIES - 1, NULL, 1);
}

void can_send(void *ctx, uint16_t id, const uint8_t data[8])
{
    (void)ctx;
    twai_message_t m = {.identifier = id, .data_length_code = 8};
    memcpy(m.data, data, 8);
    if (twai_transmit(&m, 0) != ESP_OK) errors++;
}

uint32_t can_supervise(uint32_t *e)
{
    uint32_t off = 0;
    twai_status_info_t s;
    if (twai_get_status_info(&s) == ESP_OK) {
        if (s.state == TWAI_STATE_BUS_OFF) {
            ESP_LOGW(TAG, "bus off, recovering");
            off = 1;
            twai_initiate_recovery();
        } else if (s.state == TWAI_STATE_STOPPED) {
            twai_start();                        /* recovery finished */
        }
    }
    *e += errors;
    errors = 0;
    return off;
}
#endif
