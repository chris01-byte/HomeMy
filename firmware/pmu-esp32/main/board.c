#include "board.h"

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"

static const char *TAG = "board";

/* Raw input bits (pmu/app.h) and their pins. All inputs have external pull resistors or drivers. */
static const struct { uint8_t pin; uint16_t bit; } INPUTS[] = {
    {35, PMU_IN_MAIN_FAULT_N},  {36, PMU_IN_MOTION_FLT_N},     {37, PMU_IN_MOTION_TEMP_FLT_N},
    {38, PMU_IN_CHOP_FAULT_N},  {39, PMU_IN_CHOP_ACTIVE_N},    {40, PMU_IN_INA_ALERT_N},
    {42, PMU_IN_MOTION_ARMED},  {47, PMU_IN_PERMIT},           {48, PMU_IN_CHOP_READY_N},
    {15, PMU_IN_PC_EFUSE_FAULT_N}, {21, PMU_IN_BUTTON_INT_N},
};

/* Analog inputs, all on ADC1 (ADC2 is not used). Ranges after calibration: 2.5 dB 0-1100 mV +-6 mV, 6 dB
 * 0-1600 mV +-10 mV. */
enum { A_TH20, A_TH21, A_J15, A_IMON, A_MOTION, A_SYS, A_HALL, A_COUNT };
static const struct { uint8_t pin; adc_atten_t atten; } ANALOG[A_COUNT] = {
    [A_TH20] = {1, ADC_ATTEN_DB_2_5}, [A_TH21] = {2, ADC_ATTEN_DB_2_5}, [A_J15] = {4, ADC_ATTEN_DB_2_5},
    [A_IMON] = {5, ADC_ATTEN_DB_2_5}, [A_MOTION] = {6, ADC_ATTEN_DB_6}, [A_SYS] = {7, ADC_ATTEN_DB_6},
    [A_HALL] = {8, ADC_ATTEN_DB_6},
};
#define ADC_RAW_MAX 4095
#define ADC_SAMPLES 4

static adc_oneshot_unit_handle_t adc;
static adc_channel_t chan[A_COUNT];
static adc_cali_handle_t cali[A_COUNT];
static i2c_master_bus_handle_t i2c_bus;
static i2c_master_dev_handle_t ina;
static bool ina_ok;
static uint32_t ina_errors, ina_retry_ms;
static bool wdi_level;

void board_keep_main_hold(void)
{
    gpio_set_level(PIN_MAIN_HOLD, 1);
    gpio_config_t o = {.pin_bit_mask = 1ULL << PIN_MAIN_HOLD, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&o);
    gpio_hold_dis(PIN_MAIN_HOLD);
}

void board_hold_for_restart(void)
{
    gpio_set_level(PIN_MAIN_HOLD, 1);
    gpio_hold_en(PIN_MAIN_HOLD);
}

/* ---- INA228 ------------------------------------------------------------------------------------------------- */
#define INA_CONFIG 0x00
#define INA_ADC_CONFIG 0x01
#define INA_VSHUNT 0x04
#define INA_VBUS 0x05
#define INA_DIETEMP 0x06
#define INA_MANUFACTURER_ID 0x3E
#define INA_DEVICE_ID 0x3F
/* Continuous bus, shunt and temperature; 540 us each, 4 averages: one set every 6.5 ms. */
#define INA_ADC_CONFIG_VALUE 0xF921u
#define INA_VBUS_PPM 1015000u              /* R225 (15 kOhm) in front of the 1 MOhm VBUS input */

static bool ina_read(uint8_t reg, uint8_t *buf, size_t n)
{
    return i2c_master_transmit_receive(ina, &reg, 1, buf, n, 5) == ESP_OK;
}

static bool ina_write16(uint8_t reg, uint16_t v)
{
    uint8_t b[3] = {reg, (uint8_t)(v >> 8), (uint8_t)v};
    return i2c_master_transmit(ina, b, sizeof b, 5) == ESP_OK;
}

static bool ina_setup(void)
{
    uint8_t m[2], d[2];
    if (!ina_read(INA_MANUFACTURER_ID, m, 2) || !ina_read(INA_DEVICE_ID, d, 2)) return false;
    if ((m[0] << 8 | m[1]) != 0x5449 || ((d[0] << 8 | d[1]) >> 4) != 0x228) {
        ESP_LOGE(TAG, "INA228 not found (id %02x%02x %02x%02x)", m[0], m[1], d[0], d[1]);
        return false;
    }
    /* ADCRANGE 0: +-163.84 mV, with the 0.5 mOhm shunt +-327.68 A (FIRMWARE_PLATINENDATEN.md). */
    return ina_write16(INA_CONFIG, 0x0000) && ina_write16(INA_ADC_CONFIG, INA_ADC_CONFIG_VALUE);
}

static void ina_measure(pmu_raw_t *raw, uint32_t now_ms)
{
    raw->ina_mv = raw->ina_ma = raw->ina_dc = PMU_MEAS_INVALID;
    if (!ina_ok) {
        if ((int32_t)(now_ms - ina_retry_ms) < 0) return;
        ina_retry_ms = now_ms + 1000;
        ina_ok = ina_setup();
        if (!ina_ok) return;
    }
    uint8_t v[3], s[3], t[2];
    if (!ina_read(INA_VBUS, v, 3) || !ina_read(INA_VSHUNT, s, 3) || !ina_read(INA_DIETEMP, t, 2)) {
        ina_errors++;
        ina_ok = false;
        return;
    }
    uint32_t vbus = ((uint32_t)v[0] << 16 | (uint32_t)v[1] << 8 | v[2]) >> 4;            /* 195.3125 uV */
    int32_t vsh = (int32_t)(((uint32_t)s[0] << 24 | (uint32_t)s[1] << 16 | (uint32_t)s[2] << 8)) >> 12;  /* 312.5 nV */
    int16_t temp = (int16_t)(t[0] << 8 | t[1]);                                            /* 7.8125 m degC */
    raw->ina_mv = (int32_t)((uint64_t)vbus * 25u * INA_VBUS_PPM / 128u / 1000000u);
    raw->ina_ma = vsh * 5 / 8;               /* 312.5 nV / 0.5 mOhm = 0.625 mA; positive = out of the battery */
    raw->ina_dc = temp * 5 / 64;
}

uint32_t board_ina_errors(void) { return ina_errors; }

/* ---- init, read, write ------------------------------------------------------------------------------------- */
#ifdef PMU_QEMU
/* Emulator: ADC and INA228 are not modelled; inputs read as quiet, analog values as missing. */
void board_init(void)
{
    gpio_config_t out = {.pin_bit_mask = 1ULL << PIN_MOTION_REQUEST | 1ULL << PIN_MOTION_RESET | 1ULL << PIN_WDI,
                         .mode = GPIO_MODE_OUTPUT};
    gpio_config(&out);
    (void)ina_measure;
}
void board_read(pmu_raw_t *raw)
{
    *raw = (pmu_raw_t){PMU_MEAS_INVALID, PMU_MEAS_INVALID, PMU_MEAS_INVALID, PMU_MEAS_INVALID, PMU_MEAS_INVALID,
                       PMU_MEAS_INVALID, PMU_MEAS_INVALID, PMU_MEAS_INVALID, PMU_MEAS_INVALID, PMU_MEAS_INVALID,
                       PMU_IN_IDLE};
}
#else
void board_init(void)
{
    gpio_config_t out = {.pin_bit_mask = 1ULL << PIN_MOTION_REQUEST | 1ULL << PIN_MOTION_RESET | 1ULL << PIN_WDI |
                                         1ULL << PIN_CAN_STB,
                         .mode = GPIO_MODE_OUTPUT};
    gpio_set_level(PIN_MOTION_REQUEST, 0);
    gpio_set_level(PIN_MOTION_RESET, 0);
    gpio_set_level(PIN_WDI, 0);
    gpio_set_level(PIN_CAN_STB, 0);                 /* TCAN1042: low = normal mode */
    ESP_ERROR_CHECK(gpio_config(&out));
    uint64_t mask = 0;
    for (size_t i = 0; i < sizeof INPUTS / sizeof INPUTS[0]; i++) mask |= 1ULL << INPUTS[i].pin;
    gpio_config_t in = {.pin_bit_mask = mask, .mode = GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&in));
    gpio_config_t strap = {.pin_bit_mask = 1ULL << 3, .mode = GPIO_MODE_INPUT, .pull_down_en = GPIO_PULLDOWN_ENABLE};
    ESP_ERROR_CHECK(gpio_config(&strap));           /* IO3 is open on the board: keep the strapping pin defined */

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
    ina_ok = ina_setup();
    if (!ina_ok) ESP_LOGE(TAG, "INA228 setup failed; battery values invalid until it answers");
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
    raw->adc_hall_mv = analog_mv(A_HALL);
    ina_measure(raw, (uint32_t)(esp_log_timestamp()));
}

#endif

void board_write(const pmu_pins_t *p)
{
    gpio_set_level(PIN_MOTION_REQUEST, p->motion_request);
    gpio_set_level(PIN_MOTION_RESET, p->motion_reset);
    gpio_set_level(PIN_MAIN_HOLD, p->main_hold);
    if (p->wdi_enable) {                            /* FW-20: served only from the control loop */
        wdi_level = !wdi_level;
        gpio_set_level(PIN_WDI, wdi_level);
    }
}
