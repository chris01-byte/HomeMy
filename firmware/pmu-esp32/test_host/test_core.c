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
typedef struct { uint8_t buf[PMU_PARAM_BLOB_MAX]; size_t len; bool present, fail_save; int saves; } mem_t;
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
typedef struct { int n; uint16_t id; int64_t old_v, new_v; uint8_t src; } logrec_t;
static void rec(void *ctx, uint16_t id, int64_t o, int64_t n, uint8_t src)
{
    logrec_t *l = ctx;
    l->n++; l->id = id; l->old_v = o; l->new_v = n; l->src = src;
}
static pmu_param_storage_t st(mem_t *m) { return (pmu_param_storage_t){mem_load, mem_save, m}; }

static void req(uint8_t out[8], uint8_t op, uint8_t seq, uint16_t id, uint32_t v)
{
    out[0] = (uint8_t)(op << 4 | (seq & 15)); out[1] = 0; out[2] = (uint8_t)id; out[3] = (uint8_t)(id >> 8);
    for (int i = 0; i < 4; i++) out[4 + i] = (uint8_t)(v >> (8 * i));
}
static int32_t val(const uint8_t r[8]) { return (int32_t)(r[4] | r[5] << 8 | r[6] << 16 | (uint32_t)r[7] << 24); }

/* ---- tests ---------------------------------------------------------------------------------------------- */
static void test_table(void)
{
    CHECK(PMU_PARAM_COUNT == 79);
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
    CHECK(pmu_param_get(&p, PMU_P_UV_WARN_MV) == 33500);
    CHECK(pmu_param_get(&p, PMU_P_PARAM_TABLE_CRC32) == PMU_PARAM_TABLE_CRC32);

    CHECK(pmu_param_write(&p, 0x0101, 34000, true, 0) == PMU_PS_OK);
    CHECK(l.n == 1 && l.id == 0x0101 && l.old_v == 33500 && l.new_v == 34000);
    CHECK(pmu_params_unsaved(&p));
    CHECK(pmu_param_write(&p, 0x0101, 30000, true, 0) == PMU_PS_BELOW_MIN);
    CHECK(pmu_param_write(&p, 0x0111, 45800, true, 0) == PMU_PS_ABOVE_MAX);       /* hardware bound 45.5 V */
    CHECK(pmu_param_write(&p, 0x0103, 34500, true, 0) == PMU_PS_RULE_VIOLATION);  /* dock above warning */
    CHECK(pmu_param_get(&p, PMU_P_UV_DOCK_MV) == 33000);                          /* refused write: no change */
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

static void test_migration(void)
{
    /* A blob written by an older table: different table CRC, one value outside the new limits, one parameter
     * missing. Known values within limits are kept, the rest take start values, the set stays valid. */
    mem_t m = {0};
    pmu_params_t p;
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(pmu_param_write(&p, 0x0701, 70, true, 0) == PMU_PS_OK);
    CHECK(pmu_params_save(&p) == PMU_PS_OK);
    size_t n = (m.len - 20) / 6;
    for (size_t k = 0; k < n; k++) {
        uint8_t *e = m.buf + 16 + 6 * k;
        uint16_t id = (uint16_t)(e[0] | e[1] << 8);
        if (id == 0x0702) { e[2] = 0xE8; e[3] = 0x03; e[4] = 0; e[5] = 0; }   /* led_count 1000 > max 300 */
    }
    memmove(m.buf + 16 + 6 * (n - 1), m.buf + 16 + 6 * n, 4);                  /* drop the last entry */
    m.len -= 6;
    m.buf[12] = (uint8_t)(n - 1); m.buf[13] = (uint8_t)((n - 1) >> 8);
    m.buf[4] ^= 0xFF;                                                           /* older table checksum */
    uint32_t crc = pmu_crc32(m.buf, m.len - 4);
    for (int i = 0; i < 4; i++) m.buf[m.len - 4 + i] = (uint8_t)(crc >> (8 * i));
    pmu_params_init(&p, st(&m), NULL, NULL);
    CHECK(pmu_params_set_valid(&p) && p.migrated_count == 2);
    CHECK(pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 70);
    CHECK(pmu_param_get(&p, PMU_P_LED_COUNT) == 60);
}

static void test_revert_restore(void)
{
    mem_t m = {0};
    logrec_t l = {0};
    pmu_params_t p;
    pmu_params_init(&p, st(&m), rec, &l);
    pmu_param_write(&p, 0x0701, 90, true, 0);
    CHECK(pmu_params_save(&p) == PMU_PS_OK);
    pmu_param_write(&p, 0x0701, 20, true, 0);
    pmu_param_write(&p, 0x0702, 120, true, 0);
    CHECK(pmu_params_revert(&p) == 2 && pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 90 && l.src == PMU_SRC_RESTORE);
    CHECK(pmu_params_restore_start(&p) == 1 && pmu_param_get(&p, PMU_P_LED_BRIGHTNESS_PCT) == 40);
    CHECK(pmu_params_unsaved(&p));
}

static void test_param_service(void)
{
    mem_t m = {0};
    logrec_t l = {0};
    pmu_params_t p;
    pmu_param_service_t s;
    uint8_t r[8], q[8];
    pmu_params_init(&p, st(&m), rec, &l);
    pmu_param_service_init(&s);

    req(q, PMU_POP_READ, 1, 0x0303, 0);
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[0] == q[0] && r[1] == PMU_PS_OK && r[2] == 0x03 && r[3] == 0x03 && val(r) == 800);

    req(q, PMU_POP_WRITE, 2, 0x0303, 780);
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[1] == PMU_PS_OK && val(r) == 780 && l.n == 1);
    pmu_param_service_handle(&s, &p, q, true, r);                               /* repeated: not executed again */
    CHECK(r[1] == PMU_PS_OK && l.n == 1);

    req(q, PMU_POP_WRITE, 3, 0x0303, 650);                                      /* below t_stop 700: rule */
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[1] == PMU_PS_RULE_VIOLATION && val(r) == 780);

    req(q, PMU_POP_WRITE, 4, 0x0602, (uint32_t)-200);                           /* s32 on the wire */
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[1] == PMU_PS_OK && val(r) == -200);

    req(q, PMU_POP_READ, 5, 0x0002, 0);                                         /* u32 read-only */
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[1] == PMU_PS_OK && (uint32_t)val(r) == PMU_PARAM_TABLE_CRC32);

    req(q, PMU_POP_SAVE_ALL, 6, 0, 0);
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[1] == PMU_PS_OK && val(r) == 1 && m.saves == 1);
    req(q, PMU_POP_READ_STORED, 7, 0x0303, 0);
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(val(r) == 780);
    req(q, PMU_POP_READ_START, 8, 0x0303, 0);
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(val(r) == 800);
    req(q, 5, 9, 0, 0);
    pmu_param_service_handle(&s, &p, q, true, r);
    CHECK(r[1] == PMU_PS_BAD_OPERATION);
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
    test_heartbeat();
    test_frames();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
