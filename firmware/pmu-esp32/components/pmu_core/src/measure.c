#include "pmu/measure.h"

#include <math.h>

int32_t pmu_bus_mv(int32_t adc_mv, int64_t gain_ppm, int32_t offset_mv)
{
    if (adc_mv == PMU_MEAS_INVALID || adc_mv == PMU_ADC_OVERRANGE) return PMU_MEAS_INVALID;
    return (int32_t)((int64_t)adc_mv * PMU_BUS_DIVIDER_E3 * gain_ppm / 1000000000) + offset_mv;
}

int32_t pmu_imon_ma(int32_t adc_mv, int32_t offset_mv, int32_t uv_per_a)
{
    if (adc_mv == PMU_MEAS_INVALID || uv_per_a <= 0) return PMU_MEAS_INVALID;
    if (adc_mv == PMU_ADC_OVERRANGE) return PMU_IMON_OVERRANGE_MA;
    return (int32_t)((int64_t)(adc_mv - offset_mv) * 1000000 / uv_per_a);
}

int32_t pmu_hall_ma(int32_t adc_mv, int32_t zero_mv, int32_t uv_per_a)
{
    if (adc_mv == PMU_MEAS_INVALID || adc_mv == PMU_ADC_OVERRANGE || uv_per_a <= 0) return PMU_MEAS_INVALID;
    return (int32_t)((int64_t)(adc_mv - zero_mv) * 1000000 / uv_per_a);
}

int32_t pmu_ntc_dc(int32_t adc_mv, int32_t supply_mv, int32_t pullup_ohm, int32_t r25_ohm, int32_t beta_k)
{
    if (adc_mv == PMU_MEAS_INVALID || supply_mv <= 0 || beta_k <= 0 || r25_ohm <= 0) return PMU_MEAS_INVALID;
    if (adc_mv < PMU_NTC_SHORT_MV || adc_mv >= supply_mv) return PMU_MEAS_INVALID;   /* includes PMU_ADC_OVERRANGE */
    double r = (double)pullup_ohm * adc_mv / (double)(supply_mv - adc_mv);
    double t = 1.0 / (1.0 / 298.15 + log(r / r25_ohm) / beta_k) - 273.15;
    return (int32_t)lround(t * 10.0);
}

int32_t pmu_rest_mv(int32_t batt_mv, int32_t batt_ma, int32_t source_mohm)
{
    if (batt_mv == PMU_MEAS_INVALID || batt_ma == PMU_MEAS_INVALID) return PMU_MEAS_INVALID;
    return batt_mv + (int32_t)((int64_t)batt_ma * source_mohm / 1000);
}

void pmu_delay_init(pmu_delay_t *d, uint32_t now_ms)
{
    d->state = false;
    d->since_ms = now_ms;
}

bool pmu_delay_update(pmu_delay_t *d, bool condition, uint32_t now_ms, uint32_t on_delay_ms, uint32_t off_delay_ms)
{
    if (condition == d->state) {
        d->since_ms = now_ms;
    } else if ((uint32_t)(now_ms - d->since_ms) >= (condition ? on_delay_ms : off_delay_ms)) {
        d->state = condition;
        d->since_ms = now_ms;
    }
    return d->state;
}
