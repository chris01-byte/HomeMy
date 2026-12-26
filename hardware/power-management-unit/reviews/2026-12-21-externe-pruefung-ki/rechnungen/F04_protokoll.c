/* F04: Wie lange überleben Ereignisprotokoll (2048 Einträge) und Fehleraufzeichnungen (16 Plätze) eine flatternde Meldung?
 * Echter Firmware-Kern (pmu_core unverändert). Ablauf: ein echter Fehler (I_STOP bei 55 A) wird aufgezeichnet; 60 s später beginnt ein
 * Bauteilfehler, der eine Meldung flattern lässt. Gemessen wird, wann Aufzeichnung und Protokolleintrag des echten Fehlers überschrieben sind.
 * Bauen: F04_protokoll.sh
 */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "pmu/app.h"

static pmu_app_t A; static pmu_pins_t pins; static uint32_t T;
static uint8_t blob[PMU_PARAM_BLOB_MAX]; static size_t bl;
static uint8_t lg[2048][32], tr[32768][32], bt[256][32], rec[16][65536];
static unsigned long erases_log, erases_rec, writes_log;
static bool pl(void *c, uint8_t *b, size_t cap, size_t *n) { (void)c; if (!bl || bl > cap) return false; memcpy(b, blob, bl); *n = bl; return true; }
static bool ps(void *c, const uint8_t *b, size_t n) { (void)c; memcpy(blob, b, n); bl = n; return true; }
static bool lw(void *c, uint32_t s, const uint8_t e[32]) { (void)c; if (s % 128 == 0) { memset(lg[s], 0xFF, 128 * 32); erases_log++; } memcpy(lg[s], e, 32); writes_log++; return true; }
static bool lr(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, lg[s], 32); return true; }
static bool tw(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(tr[s], e, 32); return true; }
static bool trd(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, tr[s], 32); return true; }
static bool bw(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(bt[s], e, 32); return true; }
static bool br(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, bt[s], 32); return true; }
static bool re(void *c, uint16_t s) { (void)c; memset(rec[s], 0xFF, 65536); erases_rec++; return true; }
static bool rw(void *c, uint16_t s, uint32_t o, const uint8_t *d, uint32_t n) { (void)c; memcpy(rec[s] + o, d, n); return true; }
static bool rr(void *c, uint16_t s, uint32_t o, uint8_t *d, uint32_t n) { (void)c; memcpy(d, rec[s] + o, n); return true; }
static const pmu_rec_storage_t ST = {16, 65536, re, rw, rr, NULL};
static void snd(void *c, uint16_t id, const uint8_t d[8]) { (void)c; (void)id; (void)d; }

static double amps; static int modus; static bool armed, prev; static double bus; static uint32_t up; static uint8_t hbc, seq; static uint32_t nhb;
static void step(void)
{
    T += 10;
    if (T >= nhb) {
        nhb = T + 100;
        uint8_t hb[8] = {hbc++, PMU_LC_OPERATING, 0, 0, 0, 0, 0, 0};
        if (modus != 1 || (T % 230) < 30) pmu_app_can_rx(&A, PMU_ID_HEARTBEAT, 8, hb, T);
    }
    double i = 3 + (pins.motion_request && armed ? amps : 0), v = 38.5 - 0.08 * i;
    pmu_raw_t r = {.ina_mv = (int32_t)(v * 1000), .ina_ma = (int32_t)(i * 1000), .ina_dc = 400, .adc_sys_mv = (int32_t)(v * 1000 / 23), .adc_motion_mv = (int32_t)(bus * 1000 / 23),
                   .adc_imon_mv = (int32_t)((i - 3) * 10.465), .adc_hall_mv = 1650, .adc_th20_mv = 1100, .adc_th21_mv = 1100, .adc_j15_mv = 1650, .inputs = PMU_IN_IDLE};
    if (armed) r.inputs |= PMU_IN_MOTION_ARMED;
    if (up >= 50) r.inputs &= (uint16_t)~PMU_IN_CHOP_READY_N;
    if (modus == 2 && (T / 10) % 2) r.inputs &= (uint16_t)~PMU_IN_INA_ALERT_N;
    if (modus == 3 && (T / 500) % 2) r.inputs &= (uint16_t)~PMU_IN_PC_EFUSE_FAULT_N;
    if (modus == 4 && T % 2000 < 20) r.inputs &= (uint16_t)~PMU_IN_PERMIT;
    pmu_app_step(&A, &r, T, &pins);
    if (pins.rec_pending) pmu_app_rec_flush(&A, &ST, T);
    if (!pins.main_hold) armed = false;
    if (pins.motion_reset && !prev) armed = true;
    prev = pins.motion_reset;
    if (pins.motion_request && armed) bus += (v - bus) * 0.6; else bus -= fmin(bus, 0.2);
    up = bus > 20 ? up + 10 : 0;
}
static void cmd(uint8_t c) { uint8_t d[8] = {c, ++seq, 0, 0, 0, 0, 0, 0}; pmu_app_can_rx(&A, PMU_ID_COMMAND, 8, d, T); }
static uint32_t g32(const uint8_t *b) { return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24; }
static bool rec_da(uint32_t s) { for (int k = 0; k < 16; k++) if (g32(rec[k]) == PMU_REC_MAGIC && g32(rec[k] + 8) == s) return true; return false; }
static bool log_da(uint32_t s) { return g32(lg[s % 2048]) == s; }

int main(void)
{
    static const char *name[] = {"", "U13 Sendeweg defekt oder Wackelkontakt am CAN-Stecker: Lebenszeichen kommt nur zeitweise (HEARTBEAT_LOST, Stufe stopp)",
                                 "R228 offen: INA_ALERT_N wechselt im ungünstigsten Fall jeden Zyklus (INA_ALERT, Stufe warnung)", "U3 Pin 14-15 verbunden: PC_EFUSE_FAULT wechselt jede halbe Sekunde (Stufe warnung)",
                                 "Wackelkontakt an J22: alle 2 s für 20 ms offen (PERMIT_LOOP_OPEN, Stufe stopp)"};
    for (modus = 1; modus <= 4; modus++) {
        int m = modus; modus = 0;
        memset(&A, 0, sizeof A); memset(&pins, 0, sizeof pins); memset(lg, 0xFF, sizeof lg); memset(tr, 0xFF, sizeof tr); memset(bt, 0xFF, sizeof bt); memset(rec, 0xFF, sizeof rec);
        bl = 0; T = 0; nhb = 0; armed = prev = false; bus = 0; up = 0; amps = 20; erases_log = erases_rec = writes_log = 0;
        pmu_app_init(&A, (pmu_param_storage_t){pl, ps, NULL}, (pmu_log_storage_t){2048, lw, lr, NULL}, (pmu_log_storage_t){32768, tw, trd, NULL}, (pmu_log_storage_t){256, bw, br, NULL}, snd, NULL, 0x100, 0);
        for (int k = 0; k < 2; k++) step();
        uint8_t sv[8] = {PMU_POP_SAVE_ALL << 4 | 15, 0, 0, 0, 0, 0, 0, 0}; pmu_app_can_rx(&A, PMU_ID_PARAM_REQUEST, 8, sv, T);
        while (T < 20000) step();
        cmd(PMU_CMD_MOTION_ENABLE);
        while (T < 25000) step();
        amps = 52;                                   /* echter Fehler: 55 A Akkustrom -> I_STOP */
        uint32_t s0 = 0;
        while (T < 40000) { step(); if (!s0 && pmu_ev_active(&A.ev, PMU_EV_I_STOP)) s0 = pmu_log_newest(&A.ev); }
        while (T < 100000) step();
        printf("\n%s\n   echter Fehler: I_STOP, Protokollnummer %u, Aufzeichnung vorhanden: %s\n", name[m], s0, rec_da(s0) ? "ja" : "NEIN");
        unsigned long e0 = erases_rec, l0 = erases_log, w0 = writes_log;
        modus = m;
        uint32_t t0 = T, trec = 0, tlog = 0;
        while (T < t0 + 3600000u) { step(); if (!trec && !rec_da(s0)) trec = T; if (!tlog && !log_da(s0)) tlog = T; }
        if (trec) printf("   Aufzeichnung des echten Fehlers überschrieben nach %.0f s\n", (trec - t0) / 1000.0); else printf("   Aufzeichnung des echten Fehlers nach 1 h noch vorhanden\n");
        if (tlog) printf("   Protokolleintrag des echten Fehlers überschrieben nach %.0f s (%.1f min)\n", (tlog - t0) / 1000.0, (tlog - t0) / 60000.0); else printf("   Protokolleintrag nach 1 h noch vorhanden\n");
        printf("   in 1 h: %lu Protokolleinträge, %lu Sektorlöschungen im Protokoll (16 Sektoren), %lu Aufzeichnungen (je 16 Sektoren); 100000 Löschzyklen je Sektor erreicht nach %.0f Tagen (Protokoll)", writes_log - w0, erases_log - l0, erases_rec - e0, 100000.0 * 16 / (erases_log - l0 + 1e-9) / 24);
        if (erases_rec > e0) printf(" und %.0f Tagen (Aufzeichnungen)", 100000.0 * 16 / (erases_rec - e0) / 24);
        printf("\n");
        modus = m;
    }
    return 0;
}
