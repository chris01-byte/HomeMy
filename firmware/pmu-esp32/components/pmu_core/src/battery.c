#include "pmu/battery.h"

#include <string.h>

#include "pmu/proto.h"

#define P(name) ((int32_t)pmu_param_get(p, PMU_P_##name))
#define VALID(v) ((v) != PMU_MEAS_INVALID)
#define MAMS_PER_MAH 3600000

/* Record: u32 sequence, u16 version, u8 flags (bit 0: full point known, bit 1: count raised since then), u8 0, s32 count
 * relative to the full point in mAh, u32 measured capacity in mAh, u32 number of full points, 8 bytes 0, u32 CRC-32 of
 * bytes 0-27. */
enum { REC_VERSION = 1 };

static void put32(uint8_t *b, uint32_t v)
{
    b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); b[2] = (uint8_t)(v >> 16); b[3] = (uint8_t)(v >> 24);
}
static uint32_t get32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

void pmu_bat_init(pmu_battery_t *b, pmu_log_storage_t store, uint32_t now)
{
    memset(b, 0, sizeof *b);
    b->store = store;
    b->soc_permille = PMU_INVALID_U16;
    b->hall_avg_mv = PMU_MEAS_INVALID;
    pmu_delay_init(&b->f_charge, now);
    pmu_delay_init(&b->f_hall_low, now);
    pmu_delay_init(&b->f_hall_high, now);
    pmu_delay_init(&b->f_full, now);
    pmu_delay_init(&b->f_station, now);
    pmu_delay_init(&b->f_batt_loss, now);
    uint32_t newest = 0;
    bool found = false;
    uint8_t r[PMU_BAT_ENTRY_SIZE];
    for (uint32_t slot = 0; store.read && slot < store.capacity; slot++) {
        if (!store.read(store.ctx, slot, r)) continue;
        uint32_t seq = get32(r);
        if (seq == PMU_LOG_EMPTY_SEQ || seq % store.capacity != slot || (r[4] | r[5] << 8) != REC_VERSION ||
            get32(r + 28) != pmu_crc32(r, 28) || (found && seq <= newest))
            continue;
        found = true;
        newest = seq;
        b->ref = r[6] & 1u;
        b->raised = r[6] & 2u;
        b->rel_mams = (int64_t)(int32_t)get32(r + 8) * MAMS_PER_MAH;
        b->capacity_measured_mah = get32(r + 12);
        b->full_count = get32(r + 16);
    }
    b->next_seq = found ? newest + 1 : 0;
    b->saved_rel_mah = pmu_bat_rel_mah(b);
    b->saved_ref = b->ref;
    b->saved_once = found;
}

static void write_record(pmu_battery_t *b)
{
    if (!b->store.write || b->store.capacity == 0) return;
    uint8_t r[PMU_BAT_ENTRY_SIZE] = {0};
    put32(r, b->next_seq);
    r[4] = REC_VERSION;
    r[6] = (uint8_t)((b->ref ? 1u : 0u) | (b->raised ? 2u : 0u));
    put32(r + 8, (uint32_t)pmu_bat_rel_mah(b));
    put32(r + 12, b->capacity_measured_mah);
    put32(r + 16, b->full_count);
    put32(r + 28, pmu_crc32(r, 28));
    if (!b->store.write(b->store.ctx, b->next_seq % b->store.capacity, r)) {
        b->write_errors++;
        return;
    }
    b->next_seq++;
    b->saved_rel_mah = pmu_bat_rel_mah(b);
    b->saved_ref = b->ref;
    b->saved_once = true;
}

void pmu_bat_save(pmu_battery_t *b, bool force)
{
    int32_t d = pmu_bat_rel_mah(b) - b->saved_rel_mah;
    if (force || !b->saved_once || b->ref != b->saved_ref || d != 0) write_record(b);
}

static void update_soc(pmu_battery_t *b, const pmu_params_t *p)
{
    int64_t cap = P(BATTERY_CAPACITY_MAH);
    if (!b->ref || cap <= 0) { b->soc_permille = PMU_INVALID_U16; return; }
    int64_t level = cap * P(SOC_FULL_PERMILLE) / 1000 + pmu_bat_rel_mah(b);
    int64_t soc = level * 1000 / cap;
    b->soc_permille = (uint16_t)(soc < 0 ? 0 : soc > 1000 ? 1000 : soc);
}

/* State of charge in 0.1 % at this voltage without load drop: straight lines between 0 % (undervoltage stage 3), the three
 * points of the measured curve and the full point. */
static int32_t soc_from_rest(const pmu_params_t *p, int32_t mv)
{
    const int32_t v[5] = {P(UV_SHUTDOWN_MV), P(SOC_20_MV), P(SOC_50_MV), P(SOC_80_MV), P(SOC_FULL_MV)};
    const int32_t s[5] = {0, 200, 500, 800, P(SOC_FULL_PERMILLE)};
    if (mv <= v[0]) return 0;
    for (int k = 1; k < 5; k++)
        if (mv < v[k]) return s[k - 1] + (s[k] - s[k - 1]) * (mv - v[k - 1]) / (v[k] - v[k - 1]);
    return s[4];
}

void pmu_bat_switched_on(pmu_battery_t *b, const pmu_params_t *p, int32_t rest_mv, pmu_events_t *e, uint32_t now)
{
    update_soc(b, p);
    if (b->soc_permille == PMU_INVALID_U16 || !VALID(rest_mv)) return;
    int32_t least = soc_from_rest(p, rest_mv) - PMU_SOC_REST_MARGIN;
    if (least <= b->soc_permille) return;
    pmu_ev_log(e, PMU_EV_SOC_RAISED, b->soc_permille, now);
    b->rel_mams = (int64_t)P(BATTERY_CAPACITY_MAH) * (least - P(SOC_FULL_PERMILLE)) / 1000 * MAMS_PER_MAH;
    b->raised = true;
    update_soc(b, p);
    pmu_bat_save(b, true);
}

void pmu_bat_update(pmu_battery_t *b, const pmu_params_t *p, const pmu_bat_input_t *in, pmu_events_t *e,
                    uint32_t now, uint32_t dt)
{
    int32_t thr = P(CHARGE_THRESHOLD_MA);

    /* FW-93: below the valid range (an open cable reads 0 V over the pull-down) charging could not be seen any more:
     * planned stop. Above it a foreign voltage may be on the sensor cable: planned as well, 47 kOhm keep it off the input. */
    bool present = P(CHARGE_SENSOR_PRESENT) != 0;
    bool low = present && (!VALID(in->hall_mv) || in->hall_mv < P(HALL_VALID_MIN_MV));
    bool high = present && VALID(in->hall_mv) && in->hall_mv > P(HALL_VALID_MAX_MV);     /* also PMU_ADC_OVERRANGE */
    bool hall_raw_bad = !present || low || high;
    int32_t shown = !VALID(in->hall_mv) ? 0 : in->hall_mv == PMU_ADC_OVERRANGE ? 3300 : in->hall_mv;
    b->no_signal = pmu_delay_update(&b->f_hall_low, low, now, PMU_HALL_FILTER_MS, PMU_HALL_FILTER_MS);
    pmu_ev_set(e, PMU_EV_HALL_NO_SIGNAL, b->no_signal, shown, now);
    pmu_ev_set(e, PMU_EV_HALL_SIGNAL_INVALID,
               pmu_delay_update(&b->f_hall_high, high, now, PMU_HALL_FILTER_MS, PMU_HALL_FILTER_MS), shown, now);
    pmu_ev_set(e, PMU_EV_CHARGE_SENSOR_OFF, !present, 0, now);
    if (hall_raw_bad) {
        b->hall_avg_mv = PMU_MEAS_INVALID;
    } else {
        if (!VALID(b->hall_avg_mv)) b->hall_avg_q8 = in->hall_mv * 256;
        b->hall_avg_q8 += (int32_t)(((int64_t)in->hall_mv * 256 - b->hall_avg_q8) * (dt > 1000 ? 1000 : dt) / 1000);
        b->hall_avg_mv = (b->hall_avg_q8 + 128) / 256;
    }
    int32_t charge_ma = hall_raw_bad ? PMU_MEAS_INVALID : in->charge_ma;

    /* FW-90, FW-92: charging state with detection and release time. */
    bool above = VALID(charge_ma) && charge_ma > thr;
    bool was = b->charging;
    b->charging = pmu_delay_update(&b->f_charge, above, now, (uint32_t)P(CHARGE_DETECT_MS),
                                   (uint32_t)P(CHARGE_RELEASE_MS));
    if (b->charging && !was) {
        b->session_mams = 0;
        pmu_ev_log(e, PMU_EV_CHARGING_START, charge_ma, now);
        pmu_bat_save(b, true);
    }

    /* FW-95: at the charging station the computer runs from the supply there, also after charging. Once seen it lasts until
     * the battery delivers again, also while the computer restarts. */
    bool spared = VALID(in->batt_ma) ? in->batt_ma < (b->station ? PMU_STATION_END_MA : PMU_STATION_MA) : b->station;
    b->station = pmu_delay_update(&b->f_station, present && spared && (in->linux_alive || b->station), now,
                                  PMU_STATION_DETECT_MS, (uint32_t)P(CHARGE_RELEASE_MS));
    pmu_ev_set(e, PMU_EV_STATION_SUPPLY, b->station, VALID(in->batt_ma) ? in->batt_ma : 0, now);

    /* FW-94, FW-45: count. While the Hall signal is invalid only the discharge is counted (lower estimate). */
    bool batt_lost = pmu_delay_update(&b->f_batt_loss, !VALID(in->batt_ma), now, PMU_BAT_LOSS_MS, 0);
    if (VALID(in->batt_ma)) {
        int64_t in_ma = VALID(charge_ma) && charge_ma > 0 ? charge_ma : 0;
        b->rel_mams += (in_ma - in->batt_ma) * (int64_t)dt;
        if (b->charging) b->session_mams += in_ma * (int64_t)dt;
    }
    if (batt_lost) b->ref = false;       /* discharge not measured: state of charge unknown until the next point */

    if (!b->charging && was) {
        pmu_ev_log(e, PMU_EV_CHARGING_END, (int32_t)(b->session_mams / MAMS_PER_MAH), now);
        pmu_bat_save(b, true);
    }

    /* Full point: not charging, voltage without load drop high for a while; set once per rising edge. */
    bool full_cond = !b->charging && !(VALID(charge_ma) && charge_ma > thr) && VALID(in->rest_mv) &&
                     in->rest_mv >= P(SOC_FULL_MV);
    bool full = pmu_delay_update(&b->f_full, full_cond, now, PMU_SOC_FULL_FILTER_MS, 0);
    if (full && !b->full_prev) {
        update_soc(b, p);
        pmu_ev_log(e, PMU_EV_SOC_SET_FULL, b->soc_permille, now);
        b->rel_mams = 0;
        b->ref = true;
        b->raised = false;
        b->full_count++;
        pmu_bat_save(b, true);
    }
    b->full_prev = full;

    /* Empty point: undervoltage stage 3. After a full point this measures the capacity. */
    bool stage3 = in->uv_stage >= 3;
    if (stage3 && !b->stage3_prev) {
        int64_t cap = P(BATTERY_CAPACITY_MAH);
        int64_t discharged = -(int64_t)pmu_bat_rel_mah(b);
        if (b->ref && !b->raised && discharged * 1000 / P(SOC_FULL_PERMILLE) >= PMU_BAT_MIN_MEASURED_MAH) {
            b->capacity_measured_mah = (uint32_t)(discharged * 1000 / P(SOC_FULL_PERMILLE));
            pmu_ev_log(e, PMU_EV_BATTERY_CAPACITY_MEASURED, (int32_t)b->capacity_measured_mah, now);
        }
        if (cap > 0) {
            b->rel_mams = -(cap * P(SOC_FULL_PERMILLE) / 1000) * MAMS_PER_MAH;
            b->ref = true;
        }
        pmu_bat_save(b, true);
    }
    b->stage3_prev = stage3;

    /* FW-45: below soc_dock_permille the robot goes to the station (with a small hysteresis). */
    update_soc(b, p);
    int32_t soc = b->soc_permille == PMU_INVALID_U16 ? -1 : b->soc_permille;
    if (soc < 0) b->dock = false;
    else if (soc < P(SOC_DOCK_PERMILLE)) b->dock = true;
    else if (soc >= P(SOC_DOCK_PERMILLE) + PMU_SOC_DOCK_HYST) b->dock = false;
    pmu_ev_set(e, PMU_EV_SOC_DOCK, b->dock, soc, now);

    int32_t d = pmu_bat_rel_mah(b) - b->saved_rel_mah;
    if (d >= PMU_BAT_SAVE_STEP_MAH || d <= -PMU_BAT_SAVE_STEP_MAH || b->ref != b->saved_ref) pmu_bat_save(b, true);
}
