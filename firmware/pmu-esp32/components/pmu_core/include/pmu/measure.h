#pragma once
/*
 * Conversion of raw readings into physical values (FW-30 to FW-34, FIRMWARE_PLATINENDATEN.md) and a
 * delay filter for threshold checks. Pure functions, no hardware access.
 */
#include <stdbool.h>
#include <stdint.h>

#define PMU_MEAS_INVALID INT32_MIN
#define PMU_ADC_OVERRANGE INT32_MAX  /* converter at its upper end (raw 4095): open sensor or voltage above the range */

/* Component values of boards Rev A4 and A5. Rev A3 differs (1/23, 10 kOhm, no VBUS factor): never run this firmware there. */
#define PMU_BUS_DIVIDER_E3 31653     /* SYS_BUS_ADC, MOTION_BUS_ADC, DRIVE_BUS_ADC: 1/31.653 with the 100 kOhm ADC load */
#define PMU_NTC_SUPPLY_MV 3300       /* NTC dividers are fed from V3V3 */
#define PMU_NTC_PULLUP_OHM 47000     /* R260, R261, R324 */
#define PMU_NTC_SHORT_MV 10          /* below: sensor shorted (bank sensor J15 at 150 degC: 14 mV) */
#define PMU_SHUNT_NOMINAL_UOHM 500   /* RSH1; the measured value is parameter shunt_main_uohm */
#define PMU_IMON_OVERRANGE_MA 130000 /* reported while the current is above the converter range (about 120 A) */

/* Physical values of one measurement cycle. PMU_MEAS_INVALID where unavailable. */
typedef struct {
    int32_t batt_mv;     /* INA228 bus voltage */
    int32_t batt_ma;     /* INA228 current, positive = out of the battery */
    int32_t sys_mv, motion_mv;
    int32_t drive_mv;    /* behind the switch for wheels and lift */
    int32_t motion_ma;   /* IMON */
    int32_t charge_ma;   /* Hall sensor, positive = into the battery */
    int32_t th20_dc, th21_dc, j15_dc, ina_dc;
    int32_t j15_mv;      /* voltage at the J15 input, 3300 at the upper end of the range */
    int32_t rest_mv;     /* battery voltage without the load drop (FW-43) */
    uint16_t ina_error_permille;   /* failed INA228 cycles in the last 10 s */
    bool ina_memory_fault;         /* INA228 reports a damaged calibration memory */
} pmu_meas_t;

int32_t pmu_bus_mv(int32_t adc_mv, int64_t gain_ppm, int32_t offset_mv);
int32_t pmu_imon_ma(int32_t adc_mv, int32_t offset_mv, int32_t uv_per_a);
int32_t pmu_hall_ma(int32_t adc_mv, int32_t zero_mv, int32_t uv_per_a);
/* NTC to ground with a pull-up to the supply. Returns 0.1 degC, or PMU_MEAS_INVALID for an open or shorted sensor.
 * With 47 kOhm and the 2.5 dB range a healthy sensor below about 0 degC reads like an open one. */
int32_t pmu_ntc_dc(int32_t adc_mv, int32_t supply_mv, int32_t pullup_ohm, int32_t r25_ohm, int32_t beta_k);
/* FW-43: voltage without the drop across battery and cable resistance. */
int32_t pmu_rest_mv(int32_t batt_mv, int32_t batt_ma, int32_t source_mohm);

/* Delay filter: the state follows the condition only after it has held continuously for the delay. */
typedef struct {
    bool state;
    uint32_t since_ms;   /* time at which the condition last equalled the state */
} pmu_delay_t;

void pmu_delay_init(pmu_delay_t *d, uint32_t now_ms);
bool pmu_delay_update(pmu_delay_t *d, bool condition, uint32_t now_ms, uint32_t on_delay_ms, uint32_t off_delay_ms);
