/* ZV2: Aussetzer der Gate-Ansteuerung im freigegebenen Zustand, gegen den unveraenderten Firmware-Kern (pmu_core).
   Eigene Nachbildung der Platine: Latch U27, Motion-Gate mit Rampe R34/C400, Bus mit Antriebsleistung, Chopper-Bereitmeldung (U36: 12..28 ms nach Wiederkehr der Referenz).
   Aufruf: ZV2_fw <Dauer ms> <Last W> <Bus uF> <Fall>   Fall 0: Unterbrechung zwischen U54.4 und U2.3; 1: BST gegen SRC kurz, PD zieht nicht */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pmu/app.h"
static uint16_t ev[256]; static uint32_t evt[256]; static int nev; static uint8_t last[0x40][8]; static uint32_t T;
static void on_send(void *c, uint16_t id, const uint8_t d[8]) { (void)c; if (id < 0x300 || id > 0x33F) return; memcpy(last[id - 0x300], d, 8); if (id == PMU_ID_EVENT && nev < 256) { ev[nev] = (uint16_t)(d[0] | d[1] << 8); evt[nev++] = T; } }
static uint8_t fl[PMU_PARAM_BLOB_MAX]; static size_t fln;
static bool sl(void *c, uint8_t *b, size_t cap, size_t *n) { (void)c; if (!fln || fln > cap) return false; memcpy(b, fl, fln); *n = fln; return true; }
static bool ss(void *c, const uint8_t *b, size_t n) { (void)c; memcpy(fl, b, n); fln = n; return true; }
static uint8_t lg[3][64][32]; static bool w0(void *c, uint32_t s, const uint8_t e[32]) { memcpy(lg[(intptr_t)c][s], e, 32); return true; } static bool r0(void *c, uint32_t s, uint8_t e[32]) { memcpy(e, lg[(intptr_t)c][s], 32); return true; }
static int32_t ntc(double t) { double r = 10000 * exp(3380.0 * (1 / (t + 273.15) - 1 / 298.15)); return (int32_t)lround(3300 * r / (r + 10000)); }
int main(int argc, char **argv) {
    double dauer = argc > 1 ? atof(argv[1]) : 100, last_w = argc > 2 ? atof(argv[2]) : 160, cb = (argc > 3 ? atof(argv[3]) : 4331) * 1e-6; int fall = argc > 4 ? atoi(argv[4]) : 0; int regel = argc > 5 ? atoi(argv[5]) : 0; double fehl = argc > 6 ? atof(argv[6]) : 0; uint32_t rz = 0; int rt = -1; /* Regel: SYS - MOTION > regel mV, 20 ms lang, im freigegebenen Zustand oder PARKING -> pmu_mo_stop_now */
    static pmu_app_t a; pmu_pins_t o; memset(lg, 0xFF, sizeof lg); memset(&o, 0, sizeof o);
    pmu_app_init(&a, (pmu_param_storage_t){sl, ss, NULL}, (pmu_log_storage_t){64, w0, r0, (void *)0}, (pmu_log_storage_t){64, w0, r0, (void *)1}, (pmu_log_storage_t){16, w0, r0, (void *)2}, on_send, NULL, 0x000100, 0);
    double vb = 40, bus = 0, vg = 0, ready_t = -1; bool armed = false, pr = false; uint8_t hbc = 0, seq = 0; uint32_t hb = 0; double tstart = 3000, bmin = 99; bool wieder = false; int zust = -1; uint32_t weg = 0, wegt = 0; double t18 = 0, twied = -1; bool drv_an = false;
    for (T = 0; T < 20000; T += 10) {
        for (int k = 0; k < 100; k++) {                                   /* 0,1-ms-Schritte Hardware */
            double t = T + k * .1, dt = 1e-4; bool unt = t >= tstart && t < tstart + dauer;
            bool en = o.motion_request && armed; if (fall == 0 && unt) en = false; if (fall == 1 && t >= tstart) en = en;
            if (fall == 1 && t >= tstart && o.motion_request && armed) { /* Gate folgt C400: vg gegen Masse faellt mit Rate aus 12 V/180k */ double vgs = vg - bus; if (vgs > 0) vg -= vgs / 180e3 / (47e-9 + 90e-9) * dt; }
            else if (en) { double vgs = vg - bus, i = (12.3 - vgs) / 180e3; if (vgs < 12.3) vg += (vgs < 4.2 ? i / (47e-9 + 80e-9 * .05) : i / (47e-9 + 80e-9)) * dt; if (vg > vb + 12.3) vg = vb + 12.3; }
            else vg = bus;
            double vz = fmin(vb - .1, vg - 4.0); double il = (drv_an && bus > 1) ? last_w / fmax(bus, 10) : bus / 800.; bus -= il / cb * dt; if (bus < 0) bus = 0; if (vz > bus) bus = vz;
            if (bus > 18 && !drv_an) { drv_an = true; if (T > tstart) twied = t; } if (bus < 12 && drv_an) { drv_an = false; if (T >= tstart && !t18) t18 = t; }
            if (t >= tstart && bus < bmin) bmin = bus;
            /* Bereitmeldung: 10-V-Regler ab rund 12 V Bus, U36 12..28 ms (20) */
            if (bus > 12) { if (ready_t < 0) ready_t = t + 20; } else ready_t = -1;
        }
        if (T >= hb) { uint8_t h[8] = {hbc++, PMU_LC_READY, 0, 0, 0, 0, 0, 0}; pmu_app_can_rx(&a, PMU_ID_HEARTBEAT, 8, h, T); hb = T + 100; }
        if (T == 0) { uint8_t s[8] = {PMU_POP_SAVE_ALL << 4 | 15, 0, 0, 0, 0, 0, 0, 0}; pmu_app_can_rx(&a, PMU_ID_PARAM_REQUEST, 8, s, 0); }
        if (T == 1500) { uint8_t d[8] = {PMU_CMD_MOTION_ENABLE, ++seq, 0, 0, 0, 0, 0, 0}; pmu_app_can_rx(&a, PMU_ID_COMMAND, 8, d, T); }
        pmu_raw_t r = {.ina_mv = (int32_t)(vb * 1000), .ina_ma = 4000, .ina_dc = 400, .adc_sys_mv = (int32_t)(vb * 1000 / 23), .adc_motion_mv = (int32_t)((bus - fehl) * 1000 / 23), .adc_imon_mv = (int32_t)(last_w / 40 * 10.465), .adc_hall_mv = 1650, .adc_th20_mv = ntc(35), .adc_th21_mv = ntc(36), .adc_j15_mv = ntc(30), .inputs = PMU_IN_IDLE};
        if (armed) r.inputs |= PMU_IN_MOTION_ARMED; if (ready_t >= 0 && T >= ready_t) r.inputs &= (uint16_t)~PMU_IN_CHOP_READY_N;
        pmu_app_step(&a, &r, T, &o); if (o.update_work) pmu_app_update_work(&a);
        if (regel && pmu_mo_open(&a.mo)) { if ((r.adc_sys_mv - r.adc_motion_mv) * 23 > regel) { if (!rz) rz = T; if (T - rz >= 20 && rt < 0) { rt = (int)T - 3000; pmu_mo_stop_now(&a.mo, T); o.motion_request = false; } } else rz = 0; }
        if (!o.main_hold) armed = false; if (o.motion_reset && !pr && o.main_hold) armed = true; pr = o.motion_reset;
        if (T == 2990) { zust = last[PMU_ID_STATUS - 0x300][2]; nev = 0; }
        if (T > 3000 && !o.motion_request && !weg) { weg = 1; wegt = T; }
        (void)wieder;
    }
    printf("Dauer %6.0f ms, %4.0f W, %4.0f uF: vorher %s; Bus min %4.1f V", dauer, last_w, cb * 1e6, zust == PMU_MS_ENABLED ? "ENABLED" : "?", bmin);
    if (t18) printf("; Antriebe aus nach %.0f ms", t18 - tstart); else printf("; Antriebe laufen durch");
    if (twied > 0) printf(", wieder ueber 18 V nach %.0f ms", twied - tstart);
    printf("; Ereignisse:"); for (int i = 0; i < nev; i++) printf(" 0x%04X@%d", ev[i], (int)evt[i] - 3000); if (!nev) printf(" keine");
    if (weg) printf("; Gate-Befehl weg nach %d ms", (int)wegt - 3000); else printf("; Gate-Befehl bleibt");
    if (regel) { if (rt >= 0) printf("; REGEL sperrt nach %d ms", rt); else printf("; REGEL spricht nicht an"); }
    printf("; Zustand am Ende %d (%s)\n", last[PMU_ID_STATUS - 0x300][2], last[PMU_ID_STATUS - 0x300][2] == PMU_MS_ENABLED ? "ENABLED" : last[PMU_ID_STATUS - 0x300][2] == PMU_MS_LOCKED ? "LOCKED" : "anderer"); return 0; }
