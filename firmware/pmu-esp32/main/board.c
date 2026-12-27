#include "board.h"

#include <stdatomic.h>

#include "driver/gpio.h"
#include "driver/gptimer.h"
#include "driver/i2c_master.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_private/adc_private.h"
#include "hal/gpio_ll.h"

static const char *TAG = "board";

/* Raw input bits (pmu/app.h) and their pins. All inputs have external pull resistors or drivers. */
static const struct { uint8_t pin; uint16_t bit; } INPUTS[] = {
    {35, PMU_IN_MAIN_FAULT_N},  {36, PMU_IN_MOTION_FLT_N},     {37, PMU_IN_MOTION_TEMP_FLT_N},
    {38, PMU_IN_CHOP_FAULT_N},  {39, PMU_IN_CHOP_ACTIVE_N},    {40, PMU_IN_INA_ALERT_N},
    {42, PMU_IN_MOTION_ARMED},  {47, PMU_IN_PERMIT},           {48, PMU_IN_CHOP_READY_N},
    {15, PMU_IN_PC_EFUSE_FAULT_N}, {21, PMU_IN_BUTTON_INT_N}, {20, PMU_IN_DRIVE_FLT_N},   /* IO20: USB D+, given up by gpio_config */
};

/* Analog inputs, all on ADC1 (ADC2 is not used). Ranges after calibration: 2.5 dB 0-1100 mV +-6 mV, 6 dB
 * 0-1600 mV +-10 mV. */
enum { A_TH20, A_TH21, A_J15, A_IMON, A_MOTION, A_SYS, A_HALL, A_DRIVE, A_COUNT };
static const struct { uint8_t pin; adc_atten_t atten; } ANALOG[A_COUNT] = {
    [A_TH20] = {1, ADC_ATTEN_DB_2_5}, [A_TH21] = {2, ADC_ATTEN_DB_2_5}, [A_J15] = {4, ADC_ATTEN_DB_2_5},
    [A_IMON] = {5, ADC_ATTEN_DB_2_5}, [A_MOTION] = {6, ADC_ATTEN_DB_6}, [A_SYS] = {7, ADC_ATTEN_DB_6},
    [A_HALL] = {8, ADC_ATTEN_DB_6}, [A_DRIVE] = {3, ADC_ATTEN_DB_6},
};
#define ADC_RAW_MAX 4095
#define ADC_SAMPLES 4

static adc_oneshot_unit_handle_t adc;
static adc_channel_t chan[A_COUNT];
static adc_cali_handle_t cali[A_COUNT];
static i2c_master_bus_handle_t i2c_bus;
static i2c_master_dev_handle_t ina;
static bool wdi_level;

static const uint8_t MOTION_PINS[] = {PIN_MOTION_REQUEST, PIN_DRIVE_REQUEST, PIN_MOTION_RESET, PIN_WDI};

void board_safe_outputs(bool main_hold)
{
    uint64_t mask = 0;
    for (size_t i = 0; i < sizeof MOTION_PINS; i++) {
        gpio_set_level(MOTION_PINS[i], 0);
        mask |= 1ULL << MOTION_PINS[i];
    }
    gpio_config_t low = {.pin_bit_mask = mask, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&low);
    gpio_set_level(PIN_MAIN_HOLD, main_hold);
    gpio_config_t o = {.pin_bit_mask = 1ULL << PIN_MAIN_HOLD, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&o);
    gpio_hold_dis(PIN_MAIN_HOLD);
}

void board_hold_for_restart(void)
{
    for (size_t i = 0; i < sizeof MOTION_PINS; i++) gpio_set_level(MOTION_PINS[i], 0);
    gpio_set_level(PIN_MAIN_HOLD, 1);
    gpio_hold_en(PIN_MAIN_HOLD);
}

/* ---- INA228: bus access for the driver in pmu_core (ina228.h) ------------------------------------------------ */
#define INA_TIMEOUT_MS 5

static bool ina_read(void *ctx, uint8_t reg, uint8_t *buf, size_t n)
{
    (void)ctx;
    return i2c_master_transmit_receive(ina, &reg, 1, buf, n, INA_TIMEOUT_MS) == ESP_OK;
}

static bool ina_write16(void *ctx, uint8_t reg, uint16_t v)
{
    (void)ctx;
    uint8_t b[3] = {reg, (uint8_t)(v >> 8), (uint8_t)v};
    return i2c_master_transmit(ina, b, sizeof b, INA_TIMEOUT_MS) == ESP_OK;
}

static pmu_ina_t monitor;

/* ---- short fault pulses --------------------------------------------------------------------------------------- */
/* The interrupt only notes that a line went low. It is switched off until the next control cycle, so that a disturbed
 * line cannot flood the processor. */
static const struct { uint8_t pin; uint16_t bit; } EDGES[] = {
    {35, PMU_IN_MAIN_FAULT_N}, {36, PMU_IN_MOTION_FLT_N}, {37, PMU_IN_MOTION_TEMP_FLT_N}, {38, PMU_IN_CHOP_FAULT_N},
    {47, PMU_IN_PERMIT},
};
#define EDGE_N (sizeof EDGES / sizeof EDGES[0])
static _Atomic uint32_t fallen;

static void IRAM_ATTR on_edge(void *arg)
{
    uint32_t pin_bit = (uint32_t)(uintptr_t)arg;
    gpio_ll_intr_disable(&GPIO, pin_bit >> 16);
    atomic_fetch_or(&fallen, pin_bit & 0xFFFFu);
}

static void edges_init(void)
{
    ESP_ERROR_CHECK(gpio_install_isr_service(ESP_INTR_FLAG_IRAM));
    for (size_t i = 0; i < EDGE_N; i++) {
        ESP_ERROR_CHECK(gpio_set_intr_type(EDGES[i].pin, GPIO_INTR_NEGEDGE));
        ESP_ERROR_CHECK(gpio_isr_handler_add(EDGES[i].pin, on_edge, (void *)(uintptr_t)((uint32_t)EDGES[i].pin << 16 | EDGES[i].bit)));
    }
}

static uint16_t edges_take(void)
{
    uint16_t f = (uint16_t)atomic_exchange(&fallen, 0);
    for (size_t i = 0; i < EDGE_N; i++) if (f & EDGES[i].bit) gpio_intr_enable(EDGES[i].pin);
    return f;
}

/* ---- fast watch (pins.fast_watch) ------------------------------------------------------------------------------- */
/* On a short circuit the motion MOSFETs overheat in the slow switch-on ramp before the hardware protection reacts, and
 * without a chopper braking lifts the motion bus by volts per millisecond. A timer interrupt therefore reads the
 * motion current or the bus voltage every 0.2 ms and closes the gate by itself. It runs from IRAM, so that not even a
 * flash access holds it up. */
#define WATCH_PERIOD_US 200
static gptimer_handle_t watch;
static int watch_raw;                               /* converter value of the limit */
static uint8_t watch_kind;                          /* PMU_FW_* */
static adc_channel_t watch_chan;
static volatile bool watch_running, watch_trip;
static volatile int watch_trip_raw;
static bool request;                                /* level given to ESP_MOTION_REQUEST */

static bool IRAM_ATTR on_watch(gptimer_handle_t t, const gptimer_alarm_event_data_t *e, void *ctx)
{
    (void)t;
    (void)e;
    (void)ctx;
    int r;
    if (watch_running && !watch_trip && adc_oneshot_read_isr(adc, watch_chan, &r) == ESP_OK && r > watch_raw) {
        gpio_ll_set_level(&GPIO, PIN_MOTION_REQUEST, 0);
        watch_trip_raw = r;
        watch_trip = true;
    }
    return false;
}

static void watch_init(void)
{
    gptimer_config_t c = {.clk_src = GPTIMER_CLK_SRC_DEFAULT, .direction = GPTIMER_COUNT_UP, .resolution_hz = 1000000};
    gptimer_event_callbacks_t cb = {.on_alarm = on_watch};
    gptimer_alarm_config_t a = {.alarm_count = WATCH_PERIOD_US, .reload_count = 0, .flags.auto_reload_on_alarm = true};
    ESP_ERROR_CHECK(gptimer_new_timer(&c, &watch));
    ESP_ERROR_CHECK(gptimer_register_event_callbacks(watch, &cb, NULL));
    ESP_ERROR_CHECK(gptimer_set_alarm_action(watch, &a));
    ESP_ERROR_CHECK(gptimer_enable(watch));
}

/* Smallest raw value at or above the limit; without a calibration the watch trips at once (no motion). */
static int raw_for_mv(int i, int32_t mv)
{
    int lo = 0, hi = ADC_RAW_MAX;
    while (lo < hi) {
        int mid = (lo + hi) / 2, v = 0;
        if (!cali[i] || adc_cali_raw_to_voltage(cali[i], mid, &v) != ESP_OK) return 0;
        if (v >= mv) hi = mid;
        else lo = mid + 1;
    }
    return lo;
}

static int watch_input(void) { return watch_kind == PMU_FW_BUS_VOLTAGE ? A_MOTION : A_IMON; }

static void watch_stop(void)
{
    if (!watch_running) return;
    watch_running = false;
    gptimer_stop(watch);
}

static void watch_start(uint8_t kind, int32_t limit_mv)
{
    watch_stop();
    watch_kind = kind;
    watch_chan = chan[watch_input()];
    watch_raw = raw_for_mv(watch_input(), limit_mv);
    watch_trip = false;
    watch_running = true;
    gptimer_set_raw_count(watch, 0);
    ESP_ERROR_CHECK(gptimer_start(watch));
}

/* ESP_MOTION_REQUEST is written only when it changes, so that the interrupt keeps the last word. */
static void write_request(const pmu_pins_t *p)
{
    if (p->fast_watch == PMU_FW_NONE) watch_stop();
    else if (!watch_running || p->fast_watch != watch_kind) watch_start(p->fast_watch, p->fast_limit_mv);
    if (p->motion_request == request) return;
    request = p->motion_request;
    gpio_set_level(PIN_MOTION_REQUEST, request);
    if (request && watch_trip) gpio_set_level(PIN_MOTION_REQUEST, 0);
}

/* ---- init, read, write ------------------------------------------------------------------------------------- */
#ifdef PMU_QEMU
/* Emulator: ADC and INA228 are not modelled; inputs read as quiet, analog values as missing. */
void board_init(void) {}
void board_read(pmu_raw_t *raw)
{
    const int32_t no = PMU_MEAS_INVALID;
    *raw = (pmu_raw_t){.ina_mv = no, .ina_ma = no, .ina_dc = no, .adc_sys_mv = no, .adc_motion_mv = no,
                       .adc_drive_mv = no, .adc_imon_mv = no, .adc_hall_mv = no, .adc_th20_mv = no, .adc_th21_mv = no, .adc_j15_mv = no,
                       .inputs = PMU_IN_IDLE};
}
#else
void board_init(void)
{
    gpio_config_t out = {.pin_bit_mask = 1ULL << PIN_CAN_STB, .mode = GPIO_MODE_OUTPUT};
    gpio_set_level(PIN_CAN_STB, 0);                 /* TCAN1042: low = normal mode */
    ESP_ERROR_CHECK(gpio_config(&out));
    uint64_t mask = 0;
    for (size_t i = 0; i < sizeof INPUTS / sizeof INPUTS[0]; i++) mask |= 1ULL << INPUTS[i].pin;
    gpio_config_t in = {.pin_bit_mask = mask, .mode = GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&in));

    adc_oneshot_unit_init_cfg_t uc = {.unit_id = ADC_UNIT_1};
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&uc, &adc));
    for (int i = 0; i < A_COUNT; i++) {
        adc_unit_t unit;
        ESP_ERROR_CHECK(adc_oneshot_io_to_channel(ANALOG[i].pin, &unit, &chan[i]));
        adc_oneshot_chan_cfg_t cc = {.atten = ANALOG[i].atten, .bitwidth = ADC_BITWIDTH_DEFAULT};
        ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, chan[i], &cc));
        adc_cali_curve_fitting_config_t cf = {.unit_id = ADC_UNIT_1, .chan = chan[i], .atten = ANALOG[i].atten,
                                              .bitwidth = ADC_BITWIDTH_DEFAULT};
        if (adc_cali_create_scheme_curve_fitting(&cf, &cali[i]) != ESP_OK) {
            cali[i] = NULL;
            ESP_LOGW(TAG, "no ADC calibration for IO%d", ANALOG[i].pin);
        }
    }

    i2c_master_bus_config_t bc = {.i2c_port = I2C_NUM_0, .sda_io_num = PIN_I2C_SDA, .scl_io_num = PIN_I2C_SCL,
                                  .clk_source = I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt = 7,
                                  .flags.enable_internal_pullup = false};          /* R226, R227 2.2 kOhm */
    ESP_ERROR_CHECK(i2c_new_master_bus(&bc, &i2c_bus));
    i2c_device_config_t dc = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = INA228_ADDR,
                              .scl_speed_hz = 100000};   /* about 48 cm of track and cable */
    ESP_ERROR_CHECK(i2c_master_bus_add_device(i2c_bus, &dc, &ina));
    watch_init();
    edges_init();
    pmu_ina_init(&monitor, (pmu_ina_bus_t){ina_read, ina_write16, NULL}, esp_log_timestamp());
}

static int32_t analog_mv(int i)
{
    int sum = 0;
    for (int k = 0; k < ADC_SAMPLES; k++) {
        int r;
        if (adc_oneshot_read(adc, chan[i], &r) != ESP_OK) return PMU_MEAS_INVALID;
        sum += r;
    }
    if (sum >= ADC_SAMPLES * ADC_RAW_MAX) return PMU_ADC_OVERRANGE;
    int mv;
    if (!cali[i] || adc_cali_raw_to_voltage(cali[i], sum / ADC_SAMPLES, &mv) != ESP_OK) return PMU_MEAS_INVALID;
    return mv;
}

void board_read(pmu_raw_t *raw)
{
    raw->fell = edges_take();                       /* before the levels: a line that falls now shows up in both */
    uint16_t in = 0;
    for (size_t i = 0; i < sizeof INPUTS / sizeof INPUTS[0]; i++)
        if (gpio_get_level(INPUTS[i].pin)) in |= INPUTS[i].bit;
    raw->inputs = in;
    raw->adc_th20_mv = analog_mv(A_TH20);
    raw->adc_th21_mv = analog_mv(A_TH21);
    raw->adc_j15_mv = analog_mv(A_J15);
    raw->adc_imon_mv = analog_mv(A_IMON);
    raw->adc_motion_mv = analog_mv(A_MOTION);
    raw->adc_sys_mv = analog_mv(A_SYS);
    raw->adc_drive_mv = analog_mv(A_DRIVE);
    raw->adc_hall_mv = analog_mv(A_HALL);
    pmu_ina_measure(&monitor, esp_log_timestamp(), &raw->ina_mv, &raw->ina_ma, &raw->ina_dc);
    raw->ina_error_permille = pmu_ina_error_permille(&monitor);
    raw->ina_memory_fault = monitor.memory_fault;
    raw->fast_trip = watch_trip && request ? watch_kind : PMU_FW_NONE;
    int mv = 0;
    if (raw->fast_trip && cali[watch_input()]) adc_cali_raw_to_voltage(cali[watch_input()], watch_trip_raw, &mv);
    raw->fast_trip_mv = mv;
}

#endif

void board_write(const pmu_pins_t *p)
{
#ifdef PMU_QEMU
    (void)write_request;
#else
    write_request(p);
#endif
    gpio_set_level(PIN_DRIVE_REQUEST, p->drive_request);
    gpio_set_level(PIN_MOTION_RESET, p->motion_reset);
    gpio_set_level(PIN_MAIN_HOLD, p->main_hold);
    if (p->wdi_enable) {                            /* FW-20: served only from the control loop */
        wdi_level = !wdi_level;
        gpio_set_level(PIN_WDI, wdi_level);
    }
}
