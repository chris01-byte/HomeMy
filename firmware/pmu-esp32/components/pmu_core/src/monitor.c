#include "pmu/monitor.h"

#include <string.h>

#include "pmu/proto.h"

#define P(name) ((int32_t)pmu_param_get(p, PMU_P_##name))
#define VALID(v) ((v) != PMU_MEAS_INVALID)

void pmu_monitor_init(pmu_monitor_t *m, uint32_t now_ms)
{
    memset(m, 0, sizeof *m);
    pmu_delay_t *all[] = {&m->f_uv[0], &m->f_uv[1], &m->f_uv[2], &m->f_dip, &m->f_ov_warn, &m->f_ov_stop, &m->f_i_warn,
                          &m->f_i_stop, &m->f_t[0], &m->f_t[1], &m->f_t[2], &m->f_t_sensor, &m->f_chop_temp, &m->f_chop_stop, &m->f_chop_sensor, &m->f_main_hot,
                          &m->loss_batt, &m->loss_sys, &m->loss_motion, &m->f_sys_batt, &m->f_fed_back};
    for (size_t i = 0; i < sizeof all / sizeof all[0]; i++) pmu_delay_init(all[i], now_ms);
    m->last_ms = now_ms;
}

/* Delay filter that keeps its state and its running delay while the value is missing. */
static bool check(pmu_delay_t *d, bool valid, bool condition, uint32_t now, uint32_t on_ms, uint32_t off_ms)
{
    return valid ? pmu_delay_update(d, condition, now, on_ms, off_ms) : d->state;
}

bool pmu_main_open(const pmu_meas_t *x)
{
    return VALID(x->sys_mv) && VALID(x->batt_ma) && x->sys_mv < PMU_MAIN_OPEN_MV && x->batt_ma < PMU_MAIN_OPEN_MA &&
           x->batt_ma > -PMU_MAIN_OPEN_MA;
}

bool pmu_bus_fed_back(const pmu_meas_t *x)
{
    return VALID(x->sys_mv) && VALID(x->batt_mv) && x->batt_mv > PMU_BUS_ABOVE_MIN_MV &&
           x->sys_mv - x->batt_mv > PMU_BUS_ABOVE_BATT_MV;
}

static int32_t max3(int32_t a, int32_t b, int32_t c)
{
    int32_t m = PMU_MEAS_INVALID;
    if (VALID(a) && a > m) m = a;
    if (VALID(b) && b > m) m = b;
    if (VALID(c) && c > m) m = c;
    return m;
}

void pmu_monitor_update(pmu_monitor_t *m, const pmu_params_t *p, const pmu_meas_t *x, pmu_events_t *e, uint32_t now)
{
    /* Missing measurements are a fault: without them the software protection is blind. */
    bool lb = pmu_delay_update(&m->loss_batt, !VALID(x->batt_mv) || !VALID(x->batt_ma), now, PMU_MEAS_LOSS_MS, 0);
    bool ls = pmu_delay_update(&m->loss_sys, !VALID(x->sys_mv), now, PMU_MEAS_LOSS_MS, 0);
    bool lm = pmu_delay_update(&m->loss_motion, !VALID(x->motion_mv), now, PMU_MEAS_LOSS_MS, 0);
    /* A dead or stuck channel still delivers numbers: with the main switch closed the system bus cannot lie far
     * below the battery (above it is normal while braking). After switching off the bus runs down. */
    bool both = VALID(x->sys_mv) && VALID(x->batt_mv);
    bool sb = check(&m->f_sys_batt, both, both && !m->switched_off && x->sys_mv < x->batt_mv - PMU_SYS_BELOW_BATT_MV && !pmu_main_open(x),
                    now, PMU_MEAS_LOSS_MS, PMU_MEAS_LOSS_MS);
    bool ie = x->ina_error_permille >= PMU_INA_UNUSABLE_PERMILLE;
    int32_t cause = lb ? PMU_MI_BATTERY : ls ? PMU_MI_SYS : lm ? PMU_MI_MOTION : sb ? PMU_MI_SYS_BATTERY
                    : x->ina_memory_fault ? PMU_MI_INA_MEMORY : ie ? PMU_MI_INA_ERRORS : 0;
    m->meas_invalid = cause != 0;
    pmu_ev_set(e, PMU_EV_MEAS_INVALID, m->meas_invalid, cause, now);
    pmu_ev_set(e, PMU_EV_MEAS_DISTURBED, x->ina_error_permille >= PMU_INA_DISTURBED_PERMILLE, x->ina_error_permille, now);

    /* FW-97: the charging station supplies the converters behind a diode. A shorted one lets its voltage back into the bus,
     * and only the main switch still keeps it off the battery. Braking drives lift the bus as well, hence motion locked. */
    bool fb = check(&m->f_fed_back, both, m->motion_locked && pmu_bus_fed_back(x), now, PMU_BUS_ABOVE_MS, PMU_BUS_ABOVE_MS);
    pmu_ev_set(e, PMU_EV_CONVERTER_DIODE, fb, both ? x->sys_mv - x->batt_mv : 0, now);

    /* Undervoltage stages on the voltage without load drop (FW-40, FW-43). */
    static const int thr[3] = {PMU_P_UV_WARN_MV, PMU_P_UV_DOCK_MV, PMU_P_UV_SHUTDOWN_MV};
    static const int dly[3] = {PMU_P_UV_WARN_DELAY_MS, PMU_P_UV_DOCK_DELAY_MS, PMU_P_UV_SHUTDOWN_DELAY_MS};
    static const uint16_t uv_ev[3] = {PMU_EV_UV_WARN, PMU_EV_UV_DOCK, PMU_EV_UV_SHUTDOWN};
    m->uv_stage = 0;
    for (int k = 0; k < 3; k++) {
        uint32_t d = (uint32_t)pmu_param_get(p, dly[k]);
        if (check(&m->f_uv[k], VALID(x->rest_mv), x->rest_mv < pmu_param_get(p, thr[k]), now, d, d))
            m->uv_stage = (uint8_t)(k + 1);
        pmu_ev_set(e, uv_ev[k], m->f_uv[k].state, x->rest_mv, now);
    }

    /* Fast voltage dip on the measured voltage (FW-42). */
    uint32_t dd = (uint32_t)P(DIP_STOP_DELAY_MS);
    m->dip = check(&m->f_dip, VALID(x->batt_mv), x->batt_mv < P(DIP_STOP_MV), now, dd, dd);
    pmu_ev_set(e, PMU_EV_DIP_STOP, m->dip, x->batt_mv, now);
    if (m->dip) { m->after_dip = true; m->dip_ms = now; }
    else if (m->after_dip && (uint32_t)(now - m->dip_ms) >= PMU_DIP_MEMORY_MS) m->after_dip = false;

    /* Overvoltage on the highest of battery, system bus and motion bus (FW-44). */
    int32_t v = max3(x->batt_mv, x->sys_mv, x->motion_mv);
    uint32_t od = (uint32_t)P(OV_STOP_DELAY_MS);
    m->ov_warning = check(&m->f_ov_warn, VALID(v), v > P(OV_WARN_MV), now, od, od);
    m->ov_stop = check(&m->f_ov_stop, VALID(v), v > P(OV_STOP_MV), now, od, od);
    pmu_ev_set(e, PMU_EV_OV_WARN, m->ov_warning, v, now);
    pmu_ev_set(e, PMU_EV_OV_STOP, m->ov_stop, v, now);

    /* Battery current (FW-50). */
    bool iw = check(&m->f_i_warn, VALID(x->batt_ma), x->batt_ma > P(I_WARN_MA), now, (uint32_t)P(I_WARN_DELAY_MS),
                    (uint32_t)P(I_WARN_DELAY_MS));
    bool is = check(&m->f_i_stop, VALID(x->batt_ma), x->batt_ma > P(I_STOP_MA), now, (uint32_t)P(I_STOP_DELAY_MS),
                    (uint32_t)P(I_STOP_DELAY_MS));
    /* These two need an unbroken excess. The drives take their current in bursts, and each short gap starts the delay
     * anew; the continuous limit of the battery needs the mean as well. */
    if (VALID(x->batt_ma)) m->i_last_ma = x->batt_ma;
    uint32_t dt = now - m->last_ms;
    m->last_ms = now;
    m->i_mean_q16 += ((int64_t)m->i_last_ma * 65536 - m->i_mean_q16) * (dt < PMU_I_MEAN_MS ? dt : PMU_I_MEAN_MS) / PMU_I_MEAN_MS;
    int32_t mean = (int32_t)(m->i_mean_q16 / 65536);
    m->i_mean_warn = mean > P(I_WARN_MA) - (m->i_mean_warn ? PMU_I_MEAN_HYST_MA : 0);
    m->i_mean_stop = mean > (m->i_mean_stop ? P(I_WARN_MA) : P(I_STOP_MA));
    m->i_stage = is || m->i_mean_stop ? 2 : iw || m->i_mean_warn ? 1 : 0;
    pmu_ev_set(e, PMU_EV_I_WARN, iw || m->i_mean_warn, iw ? x->batt_ma : mean, now);
    pmu_ev_set(e, PMU_EV_I_STOP, is, x->batt_ma, now);
    pmu_ev_set(e, PMU_EV_I_MEAN_STOP, m->i_mean_stop, mean, now);

    /* Board temperature: the higher of TH20 and TH21; both sensors must be valid. */
    uint32_t td = (uint32_t)P(T_DELAY_MS);
    int32_t floor_dc = VALID(x->ina_dc) ? x->ina_dc - PMU_T_BELOW_INA_DC : PMU_MEAS_INVALID;
    bool bad20 = !VALID(x->th20_dc) || x->th20_dc < floor_dc, bad21 = !VALID(x->th21_dc) || x->th21_dc < floor_dc;
    m->t_sensor_invalid = pmu_delay_update(&m->f_t_sensor, bad20 || bad21, now, td, td);
    pmu_ev_set(e, PMU_EV_T_SENSOR_INVALID, m->t_sensor_invalid, bad20 ? 1 : 2, now);
    int32_t t = max3(x->th20_dc, x->th21_dc, PMU_MEAS_INVALID);
    static const int tthr[3] = {PMU_P_T_WARN_DC, PMU_P_T_STOP_DC, PMU_P_T_SHUTDOWN_DC};
    static const uint16_t t_ev[3] = {PMU_EV_T_WARN, PMU_EV_T_STOP, PMU_EV_T_SHUTDOWN};
    m->t_stage = 0;
    for (int k = 0; k < 3; k++) {
        int32_t limit = (int32_t)pmu_param_get(p, tthr[k]) - (m->f_t[k].state ? P(T_HYSTERESIS_DC) : 0);
        if (check(&m->f_t[k], VALID(t), t > limit, now, td, td)) m->t_stage = (uint8_t)(k + 1);
        pmu_ev_set(e, t_ev[k], m->f_t[k].state, t, now);
    }

    /* A main switch without full gate drive carries the current in one MOSFET or in its body diodes. */
    bool th = !bad20 && !bad21;                                 /* not if one of the sensors is the problem */
    check(&m->f_main_hot, th, th && x->th20_dc - x->th21_dc > P(T_MAIN_EXCESS_DC), now, td, td);
    pmu_ev_set(e, PMU_EV_MAIN_SWITCH_HOT, m->f_main_hot.state, th ? x->th20_dc - x->th21_dc : 0, now);

    /* Resistor bank (J15), independent of the analog cut-off over J14: warning, then a planned stop that a person has
     * to acknowledge. */
    int32_t cl = P(T_CHOP_WARN_DC) - (m->f_chop_temp.state ? P(T_HYSTERESIS_DC) : 0);
    check(&m->f_chop_temp, VALID(x->j15_dc), x->j15_dc > cl, now, td, td);
    pmu_ev_set(e, PMU_EV_CHOP_TEMP_WARN, m->f_chop_temp.state, x->j15_dc, now);
    check(&m->f_chop_stop, VALID(x->j15_dc), x->j15_dc > P(T_CHOP_STOP_DC), now, td, td);
    pmu_ev_set(e, PMU_EV_CHOP_TEMP_STOP, m->f_chop_stop.state, x->j15_dc, now);
    m->chop_sensor_invalid = pmu_delay_update(&m->f_chop_sensor, !VALID(x->j15_dc), now, td, td);
    pmu_ev_set(e, PMU_EV_CHOP_SENSOR_INVALID, m->chop_sensor_invalid, x->j15_mv, now);
}

uint8_t pmu_monitor_requests(const pmu_monitor_t *m)
{
    uint8_t r = 0;
    if (m->uv_stage >= 2) r |= PMU_RQ_GO_TO_DOCK;
    if (m->uv_stage >= 1 || m->after_dip || m->i_stage >= 1 || m->t_stage >= 1 || m->f_chop_temp.state) r |= PMU_RQ_REDUCE_LOAD;
    return r;
}

uint16_t pmu_monitor_inhibit(const pmu_monitor_t *m)
{
    uint16_t r = 0;
    if (m->uv_stage >= 3 || m->dip) r |= 1u << PMU_INH_UNDERVOLTAGE;
    if (m->ov_stop) r |= 1u << PMU_INH_OVERVOLTAGE;
    if (m->t_stage >= 2) r |= 1u << PMU_INH_TEMPERATURE;
    if (m->chop_sensor_invalid || m->f_chop_stop.state) r |= 1u << PMU_INH_CHOPPER;
    return r;
}
