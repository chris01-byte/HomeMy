/* Host tests of pmu_core. Every check refers to the contract contracts/hardware/pmu-can-interface.md. */
#include <stdio.h>
#include <string.h>

#include "pmu/param_service.h"
#include "pmu/params.h"
#include "pmu/proto.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* ---- RAM storage and log recorder ---------------------------------------------------------------------- */
typedef struct { uint8_t buf[PMU_PARAM_BLOB_MAX]; size_t len; bool present, fail_save, damaged; int saves; } mem_t;
static bool mem_load(void *ctx, uint8_t *buf, size_t cap, size_t *len)
{
    mem_t *m = ctx;
    if (!m->present || m->len > cap) return false;
    memcpy(buf, m->buf, m->len);
    *len = m->len;
    return true;
}
static bool mem_save(void *ctx, const uint8_t *buf, size_t len)
{
    mem_t *m = ctx;
    if (m->fail_save) return false;
    memcpy(m->buf, buf, len);
    m->len = len;
    m->present = true;
    m->saves++;
    return true;
}
static bool mem_damaged(void *ctx) { return ((mem_t *)ctx)->damaged; }
typedef struct { int n; uint16_t id; int64_t old_v, new_v; uint8_t src; } logrec_t;
static void rec(void *ctx, uint16_t id, int64_t o, int64_t n, uint8_t src)
{
    logrec_t *l = ctx;
    l->n++; l->id = id; l->old_v = o; l->new_v = n; l->src = src;
}
static pmu_param_storage_t st(mem_t *m) { return (pmu_param_storage_t){mem_load, mem_save, mem_damaged, m}; }

static void req(uint8_t out[8], uint8_t op, uint8_t seq, uint16_t id, uint32_t v)
{
    out[0] = (uint8_t)(op << 4 | (seq & 15)); out[1] = 0; out[2] = (uint8_t)id; out[3] = (uint8_t)(id >> 8);
    for (int i = 0; i < 4; i++) out[4 + i] = (uint8_t)(v >> (8 * i));
}
static int32_t val(const uint8_t r[8]) { return (int32_t)(r[4] | r[5] << 8 | r[6] << 16 | (uint32_t)r[7] << 24); }

/* ---- tests ---------------------------------------------------------------------------------------------- */
static void test_table(void)
{
    CHECK(PMU_PARAM_COUNT == 94);
    for (int i = 1; i < PMU_PARAM_COUNT; i++) CHECK(pmu_param_defs[i - 1].id < pmu_param_defs[i].id);
    int64_t v[PMU_PARAM_COUNT];
    for (int i = 0; i < PMU_PARAM_COUNT; i++) v[i] = pmu_param_defs[i].start;
    CHECK(pmu_params_check_rules(v) == -1);
    CHECK(pmu_param_index(0x0101) == PMU_P_UV_WARN_MV);
    CHECK(pmu_param_index(0x7777) == -1);
    for (int i = 0; i < PMU_EVENT_COUNT; i++)      /* every event from severity stop on names its kind of stop */
        CHECK(pmu_event_defs[i].severity < PMU_SEV_STOP || pmu_event_defs[i].stop != PMU_STOP_NONE);
    uint8_t known[] = "123456789";                 /* CRC-32 check value */
    CHECK(pmu_crc32(known, 9) == 0xCBF43926u);
}

static void test_init_and_write(void)
{
    mem_t m = {0};
    logrec_t l = {0};
    pmu_params_t p;
    pmu_params_init(&p, st(&m), rec, &l);
    CHECK(!pmu_params_set_valid(&p) && p.set_state == PMU_SET_MISSING);          /* FW-04 */
    CHECK(pmu_param_get(&p, PMU_P_UV_WARN_MV) == 35000);
    CHECK(pmu_param_get(&p, PMU_P_PARAM_TABLE_CRC32) == PMU_PARAM_TABLE_CRC32);

    CHECK(pmu_param_write(&p, 0x0101, 36000, true, 0) == PMU_PS_OK);
    CHECK(l.n == 1 && l.id == 0x0101 && l.old_v == 35000 && l.new_v == 36000);
    CHECK(pmu_params_unsaved(&p));
    CHECK(pmu_param_write(&p, 0x0101, 30000, true, 0) == PMU_PS_BELOW_MIN);
    CHECK(pmu_param_write(&p, 0x0111, 45800, true, 0) == PMU_PS_ABOVE_MAX);       /* hardware bound 45.5 V */
    CHECK(pmu_param_write(&p, 0x0103, 36500, true, 0) == PMU_PS_RULE_VIOLATION);  /* dock above warning */
    CHECK(pmu_param_get(&p, PMU_P_UV_DOCK_MV) == 34500);                          /* refused write: no change */
    CHECK(pmu_param_write(&p, 0x0002, 1, true, 0) == PMU_PS_READ_ONLY);
    CHECK(pmu_param_write(&p, 0x7777, 1, true, 0) == PMU_PS_UNKNOWN_ID);
    CHECK(l.n == 1);                                                              /* refusals are not logged */

    /* Protection limits: writable with motion running (decision 2026-12-18) unless the switch is set. */
    CHECK(pmu_param_write(&p, 0x0203, 48000, false, 0) == PMU_PS_OK);
    CHECK(pmu_param_write(&p, 0x040C, 1, false, 0) == PMU_PS_OK);
    CHECK(pmu_param_write(&p, 0x0203, 47000, false, 0) == PMU_PS_MOTION_ACTIVE);
    CHECK(pmu_param_write(&p, 0x0203, 47000, true, 0) == PMU_PS_OK);
    CHECK(pmu_param_write(&p, 0x0701, 80, false, 0) == PMU_PS_OK);               /* non-protection class */
}

static void test_save_load_and_corruption(void)
{
    mem_t m = {0};
    pmu_params_t p, q;
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(pmu_param_write(&p, 0x0301, 550, true, 0) == PMU_PS_OK);
    CHECK(pmu_param_write(&p, 0x0602, -150, true, 0) == PMU_PS_OK);              /* negative value round trip */
    CHECK(pmu_params_save(&p) == PMU_PS_OK && p.revision == 1 && !pmu_params_unsaved(&p));
    CHECK(pmu_params_set_valid(&p));
    pmu_params_init(&q, st(&m), NULL, NULL);
    CHECK(pmu_params_set_valid(&q) && q.revision == 1);
    CHECK(pmu_param_get(&q, PMU_P_T_WARN_DC) == 550 && pmu_param_get(&q, PMU_P_SYS_ADC_OFFSET_MV) == -150);
    CHECK(pmu_param_get(&q, PMU_P_PARAM_SET_REVISION) == 1);

    /* Try, then restart without saving: the stored value applies again. */
    CHECK(pmu_param_write(&q, 0x0301, 650, true, 0) == PMU_PS_OK);
    pmu_params_init(&q, st(&m), NULL, NULL);
    CHECK(pmu_param_get(&q, PMU_P_T_WARN_DC) == 550);

    m.buf[20] ^= 0x01;                                                          /* one flipped bit in flash */
    pmu_params_init(&q, st(&m), NULL, NULL);
    CHECK(q.set_state == PMU_SET_CORRUPT && pmu_param_get(&q, PMU_P_T_WARN_DC) == 600);
    m.buf[20] ^= 0x01;

    m.fail_save = true;
    CHECK(pmu_param_write(&p, 0x0301, 500, true, 0) == PMU_PS_OK);
    CHECK(pmu_params_save(&p) == PMU_PS_STORAGE_ERROR && p.revision == 1 && pmu_params_unsaved(&p));
}

/* Access to a stored blob: 16 bytes head, 10 bytes per entry (id, value, start value), 4 bytes CRC-32. */
static uint8_t *entry(mem_t *m, uint16_t id)
{
    for (size_t k = 0; k < (m->len - 20) / 10; k++)
        if ((m->buf[16 + 10 * k] | m->buf[17 + 10 * k] << 8) == id) return m->buf + 16 + 10 * k;
    return NULL;
}
static void w32(uint8_t *b, int32_t v) { for (int i = 0; i < 4; i++) b[i] = (uint8_t)((uint32_t)v >> (8 * i)); }
static void set_entry(mem_t *m, uint16_t id, int32_t v) { w32(entry(m, id) + 2, v); }
static void reseal(mem_t *m, bool other_table)
{
    if (other_table) m->buf[4] ^= 0xFF;
    w32(m->buf + m->len - 4, (int32_t)pmu_crc32(m->buf, m->len - 4));
}

static void test_migration(void)
{
    /* A blob written by an older table. Known values within limits are kept, the rest take start values. */
    mem_t m = {0};
    pmu_params_t p;
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(pmu_param_write(&p, 0x0701, 70, true, 0) == PMU_PS_OK);
    CHECK(pmu_params_save(&p) == PMU_PS_OK);
    mem_t saved = m;
    set_entry(&m, 0x0702, 1000);                                /* led_count above the new limit 300 */
    set_entry(&m, 0x0801, 250);                                 /* status_period_ms: old start value 250, ... */
    w32(entry(&m, 0x0801) + 6, 250);                            /* ... never changed by hand */
    size_t n = (m.len - 20) / 10;
    memmove(m.buf + 16 + 10 * (n - 1), m.buf + 16 + 10 * n, 4); /* the newest parameter did not exist yet */
    m.len -= 10;
    m.buf[12] = (uint8_t)(n - 1); m.buf[13] = (uint8_t)((n - 1) >> 8);
    reseal(&m, true);
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(pmu_params_set_valid(&p) && p.migrated_count == 1 && p.replaced[0] == 0x0702 && p.updated_count == 1);
    CHECK(pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 70 && pmu_param_get(&p, PMU_P_LED_COUNT) == 60);
    CHECK(pmu_param_get(&p, PMU_P_STATUS_PERIOD_MS) == 100);    /* follows the new start value */

    /* The combination breaks a rule of the new table: only the parameters of that rule are replaced. */
    m = saved;
    set_entry(&m, 0x0101, 34000);                               /* warning ... */
    set_entry(&m, 0x0103, 36000);                               /* ... below "to the station" */
    set_entry(&m, 0x0203, 40000);
    set_entry(&m, 0x0201, 38000);
    reseal(&m, true);
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(pmu_params_set_valid(&p) && p.migrated_count == 2);
    CHECK(pmu_param_get(&p, PMU_P_UV_WARN_MV) == 35000 && pmu_param_get(&p, PMU_P_UV_DOCK_MV) == 34500);
    CHECK(pmu_param_get(&p, PMU_P_I_STOP_MA) == 40000 && pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 70);

    /* A calibration that no longer fits must be redone: the set counts as invalid, motion stays inhibited. */
    m = saved;
    set_entry(&m, 0x0601, 1200000);                             /* sys_adc_gain_ppm outside its limits */
    reseal(&m, true);
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(p.set_state == PMU_SET_CALIBRATION_LOST && !pmu_params_set_valid(&p));
    CHECK(pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 70);   /* everything else is still there */
    CHECK(pmu_params_save(&p) == PMU_PS_OK && pmu_params_set_valid(&p));

    /* With the same table none of this can happen without damage. */
    m = saved;
    set_entry(&m, 0x0702, 1000);
    reseal(&m, false);
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(p.set_state == PMU_SET_CORRUPT);
}

static void test_revert_restore(void)
{
    mem_t m = {0};
    logrec_t l = {0};
    pmu_params_t p;
    uint16_t n;
    pmu_params_init(&p, st(&m), rec, &l);
    pmu_param_write(&p, 0x0701, 90, true, 0);
    CHECK(pmu_params_save(&p) == PMU_PS_OK);
    pmu_param_write(&p, 0x0701, 20, true, 0);
    pmu_param_write(&p, 0x0702, 120, true, 0);
    CHECK(pmu_params_revert(&p) == 2 && pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 90 && l.src == PMU_SRC_RESTORE);
    pmu_param_write(&p, 0x0109, 120, true, 0);                  /* calibration: source resistance */
    pmu_param_write(&p, 0x040C, 1, true, 0);                    /* protection only with motion off */
    CHECK(pmu_params_restore_start(&p, &n) == PMU_PS_OK && n == 1 && pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 40);
    CHECK(pmu_param_get(&p, PMU_P_SOURCE_RESISTANCE_MOHM) == 120);          /* both are kept */
    CHECK(pmu_param_get(&p, PMU_P_PROTECTION_CHANGE_MOTION_OFF) == 1);
    CHECK(pmu_params_unsaved(&p));

    /* Start values that do not fit the calibration kept: refused, nothing changes. */
    CHECK(pmu_param_write(&p, 0x010C, 42000, true, 0) == PMU_PS_OK);        /* soc_full_mv (calibration) */
    CHECK(pmu_param_write(&p, 0x0103, 31400, true, 0) == PMU_PS_RULE_VIOLATION);
    p.active[PMU_P_HALL_ZERO_MV] = 100;                                     /* below hall_valid_min_mv start 150 */
    p.active[PMU_P_HALL_VALID_MIN_MV] = 90;
    CHECK(pmu_params_restore_start(&p, &n) == PMU_PS_RULE_VIOLATION && n == 0 && p.active[PMU_P_HALL_VALID_MIN_MV] == 90);
}

static void test_param_service(void)
{
    mem_t m = {0};
    logrec_t l = {0};
    pmu_params_t p;
    pmu_param_service_t s;
    uint8_t r[8], q[8];
    pmu_params_init(&p, st(&m), rec, &l);
    pmu_param_service_init(&s, 0);

    req(q, PMU_POP_READ, 1, 0x0303, 0);
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[0] == q[0] && r[1] == PMU_PS_OK && r[2] == 0x03 && r[3] == 0x03 && val(r) == 800);

    req(q, PMU_POP_WRITE, 2, 0x0303, 780);
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[1] == PMU_PS_OK && val(r) == 780 && l.n == 1);
    pmu_param_service_handle(&s, &p, q, true, 0, r);                               /* repeated: not executed again */
    CHECK(r[1] == PMU_PS_OK && l.n == 1);

    req(q, PMU_POP_WRITE, 3, 0x0303, 650);                                      /* below t_stop 700: rule */
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[1] == PMU_PS_RULE_VIOLATION && val(r) == 780);

    req(q, PMU_POP_WRITE, 4, 0x0602, (uint32_t)-200);                           /* s32 on the wire */
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[1] == PMU_PS_OK && val(r) == -200);

    req(q, PMU_POP_READ, 5, 0x0002, 0);                                         /* u32 read-only */
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[1] == PMU_PS_OK && (uint32_t)val(r) == PMU_PARAM_TABLE_CRC32);

    req(q, PMU_POP_SAVE_ALL, 6, 0, 0);
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[1] == PMU_PS_OK && val(r) == 1 && m.saves == 1);
    req(q, PMU_POP_READ_STORED, 7, 0x0303, 0);
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(val(r) == 780);
    req(q, PMU_POP_READ_START, 8, 0x0303, 0);
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(val(r) == 800);
    req(q, 5, 9, 0, 0);
    pmu_param_service_handle(&s, &p, q, true, 0, r);
    CHECK(r[1] == PMU_PS_BAD_OPERATION);
}

static uint8_t ask(pmu_param_service_t *s, pmu_params_t *p, uint8_t op, uint16_t id, uint32_t v, bool locked, uint32_t t)
{
    static uint8_t seq;
    uint8_t q[8], r[8];
    req(q, op, ++seq, id, v);
    pmu_param_service_handle(s, p, q, locked, t, r);
    return r[1];
}

static void test_param_service_limits(void)
{
    mem_t m = {0};
    logrec_t l = {0};
    pmu_params_t p;
    pmu_param_service_t s;
    pmu_params_init(&p, st(&m), rec, &l);
    pmu_param_service_init(&s, 0);

    /* Saving erases flash and holds up the control task: only with motion locked and once per second. */
    CHECK(ask(&s, &p, PMU_POP_SAVE_ALL, 0, 0, false, 10) == PMU_PS_MOTION_ACTIVE && m.saves == 0);
    CHECK(ask(&s, &p, PMU_POP_SAVE_ALL, 0, 0, true, 20) == PMU_PS_OK);
    for (uint32_t t = 30; t < 1000; t += 40) CHECK(ask(&s, &p, PMU_POP_SAVE_ALL, 0, 0, true, t) == PMU_PS_BUSY);
    CHECK(m.saves == 1 && ask(&s, &p, PMU_POP_SAVE_ALL, 0, 0, true, 1020) == PMU_PS_OK && m.saves == 2);
    uint8_t q[8], r[8];                                         /* after BUSY the same frame may be repeated */
    req(q, PMU_POP_SAVE_ALL, 9, 0, 0);
    pmu_param_service_handle(&s, &p, q, true, 1500, r);
    CHECK(r[1] == PMU_PS_BUSY);
    pmu_param_service_handle(&s, &p, q, true, 2100, r);
    CHECK(r[1] == PMU_PS_OK && m.saves == 3);

    /* 5000 writes per second: about 100 at once, then 10 per second are carried out. */
    int done = 0;
    l.n = 0;
    for (uint32_t i = 0; i < 10000; i++)
        done += ask(&s, &p, PMU_POP_WRITE, 0x0701, 10 + i % 80, true, 3000 + i / 5) == PMU_PS_OK;
    CHECK(done >= 115 && done <= 125 && l.n <= done);
    CHECK(ask(&s, &p, PMU_POP_READ, 0x0701, 0, true, 5000) == PMU_PS_OK);    /* reading is not limited */

    /* protection_change_motion_off = 1: no detour while motion runs. */
    CHECK(pmu_param_write(&p, 0x0203, 30000, true, 0) == PMU_PS_RULE_VIOLATION);
    CHECK(pmu_param_write(&p, 0x0201, 25000, true, 0) == PMU_PS_OK && pmu_param_write(&p, 0x0203, 30000, true, 0) == PMU_PS_OK);
    CHECK(pmu_param_write(&p, 0x040C, 1, true, 0) == PMU_PS_OK);
    CHECK(ask(&s, &p, PMU_POP_RESTORE_START, 0, 0, false, 9000) == PMU_PS_MOTION_ACTIVE);
    CHECK(ask(&s, &p, PMU_POP_REVERT_ALL, 0, 0, false, 9000) == PMU_PS_MOTION_ACTIVE);
    CHECK(ask(&s, &p, PMU_POP_WRITE, 0x040C, 0, false, 9000) == PMU_PS_MOTION_ACTIVE);
    CHECK(pmu_param_get(&p, PMU_P_I_STOP_MA) == 30000);
    CHECK(ask(&s, &p, PMU_POP_RESTORE_START, 0, 0, true, 9000) == PMU_PS_OK && pmu_param_get(&p, PMU_P_I_STOP_MA) == 50000);

    /* Whether a charging sensor is fitted: only with motion locked, whatever the other switch says. */
    CHECK(pmu_param_write(&p, 0x040C, 0, true, 0) == PMU_PS_OK);
    CHECK(ask(&s, &p, PMU_POP_WRITE, 0x0508, 0, false, 20000) == PMU_PS_MOTION_ACTIVE);
    CHECK(ask(&s, &p, PMU_POP_REVERT_ALL, 0, 0, false, 20000) == PMU_PS_OK);
    CHECK(ask(&s, &p, PMU_POP_WRITE, 0x0508, 0, true, 20000) == PMU_PS_OK);
    CHECK(ask(&s, &p, PMU_POP_REVERT_ALL, 0, 0, false, 20000) == PMU_PS_MOTION_ACTIVE);
    CHECK(ask(&s, &p, PMU_POP_RESTORE_START, 0, 0, false, 20000) == PMU_PS_MOTION_ACTIVE);
    CHECK(pmu_param_get(&p, PMU_P_CHARGE_SENSOR_PRESENT) == 0);
    CHECK(ask(&s, &p, PMU_POP_RESTORE_START, 0, 0, true, 20000) == PMU_PS_OK && pmu_param_get(&p, PMU_P_CHARGE_SENSOR_PRESENT) == 1);
}

static void test_heartbeat(void)
{
    pmu_heartbeat_t hb;
    uint8_t f[8] = {7, PMU_LC_READY, PMU_HB_ARMS_PARKED, 0, 0, 0, 0, 0};
    pmu_hb_init(&hb);
    CHECK(!pmu_hb_valid(&hb, 0, 500));
    CHECK(pmu_hb_on_frame(&hb, f, 1000) && pmu_hb_valid(&hb, 1500, 500) && !pmu_hb_valid(&hb, 1501, 500));
    CHECK(pmu_hb_linux_ready(&hb) && (hb.last.flags & PMU_HB_ARMS_PARKED));
    CHECK(!pmu_hb_on_frame(&hb, f, 1400));                                      /* frozen counter */
    CHECK(!pmu_hb_valid(&hb, 1600, 500));
    f[0] = 8;
    f[1] = PMU_LC_SELF_TEST;
    CHECK(pmu_hb_on_frame(&hb, f, 0xFFFFFF00u) && pmu_hb_valid(&hb, 0x000000F0u, 500)); /* timer wrap */
    CHECK(!pmu_hb_linux_ready(&hb));
}

static void test_frames(void)
{
    uint8_t o[8];
    pmu_status_frame_t s = {.counter = 9, .pmu_state = PMU_ST_RUN, .led_state = PMU_LC_READY,
                            .motion_state = PMU_MS_ENABLED, .requests = PMU_RQ_GO_TO_DOCK,
                            .inhibit = 1u << PMU_INH_CHARGING | 1u << PMU_INH_FAULT_ACTIVE, .uv_stage = 2,
                            .temp_stage = 1, .current_stage = 0, .ov_warning = true, .unsaved = true,
                            .active_events = 3};
    pmu_encode_status(&s, o);
    const uint8_t es[8] = {9, 0x32, 3, 0x04, 0x08, 0x40, 0xC6, 3};
    CHECK(memcmp(o, es, 8) == 0);

    pmu_encode_hold_status(PMU_HOLD_HOLDING, PMU_DP_OFF, pmu_sat_u16(1234), 598, o);
    const uint8_t eh[8] = {2, 1, 0xD2, 0x04, 0x56, 0x02, 0, 0};
    CHECK(memcmp(o, eh, 8) == 0);

    pmu_encode_event(0x0202, 2, 0x1234, -5, o);
    const uint8_t ee[8] = {0x02, 0x02, 2, 0x34, 0xFB, 0xFF, 0xFF, 0xFF};
    CHECK(memcmp(o, ee, 8) == 0);

    pmu_encode_meas_battery(pmu_sat_u16(41250), pmu_sat_s16(-1234), pmu_sat_s16(40000), pmu_sat_u16(-1), o);
    const uint8_t eb[8] = {0x22, 0xA1, 0x2E, 0xFB, 0xFF, 0x7F, 0xFF, 0xFF};
    CHECK(memcmp(o, eb, 8) == 0);

    pmu_command_frame_t c;
    const uint8_t ci[8] = {PMU_CMD_FAULT_ACKNOWLEDGE, 17, 0x02, 0x02, 0, 0, 0, 0};
    pmu_decode_command(ci, &c);
    CHECK(c.command == PMU_CMD_FAULT_ACKNOWLEDGE && c.sequence == 17 && c.args[0] == 2 && c.args[1] == 2);

    const uint8_t ts[8] = {0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11};
    CHECK(pmu_decode_time_sync(ts) == 0x1122334455667788ull);
}

int main(void)
{
    test_table();
    test_init_and_write();
    test_save_load_and_corruption();
    test_migration();
    test_revert_restore();
    test_param_service();
    test_param_service_limits();
    test_heartbeat();
    test_frames();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
