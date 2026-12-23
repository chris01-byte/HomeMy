/* ZT4 zu N28-02: Steht der Ereigniswert im Flash-Protokoll? Unveraenderter Kern (events.c, app.c, lifecycle.c). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pmu/app.h"
static uint8_t LOG[256][32], PAR[4096]; static size_t PL; static bool SCHREIBFEHLER;
static bool w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; if (SCHREIBFEHLER) return false; memcpy(LOG[s], e, 32); return true; }
static bool r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, LOG[s], 32); return true; }
static bool nw(void *c, uint32_t s, const uint8_t e[32]) { (void)c; (void)s; (void)e; return true; }
static bool nr(void *c, uint32_t s, uint8_t e[32]) { (void)c; (void)s; memset(e, 0xFF, 32); return true; }
static bool pl(void *c, uint8_t *b, size_t cap, size_t *l) { (void)c; if (!PL || PL > cap) return false; memcpy(b, PAR, PL); *l = PL; return true; }
static bool ps(void *c, const uint8_t *b, size_t l) { (void)c; memcpy(PAR, b, l); PL = l; return true; }
static struct { uint16_t c; int32_t v; } EV[400]; static int nev;
static void tx(void *c, uint16_t id, const uint8_t d[8]) { (void)c; if (id == PMU_ID_EVENT && nev < 400) { EV[nev].c = (uint16_t)(d[0] | d[1] << 8); memcpy(&EV[nev++].v, d + 4, 4); } }
static pmu_app_t A;
static const char *N(uint16_t c) { int i = pmu_ev_index(c); return i < 0 ? "?" : pmu_event_defs[i].name; }
static int32_t ntc(double t) { double R = 10000.0 * exp(3380.0 * (1.0 / (t + 273.15) - 1.0 / 298.15)); return (int32_t)(3300.0 * R / (R + 10000.0)); }
static void schritt(uint32_t *t, uint32_t ms)
{
    for (uint32_t k = 0; k < ms; k += 10) {
        static uint8_t h; *t += 10;
        if (*t % 100 == 0) { uint8_t f[8] = {++h, PMU_LC_READY, 3}; pmu_app_can_rx(&A, PMU_ID_HEARTBEAT, 8, f, *t); }
        pmu_raw_t x = {38000, 3000, 300, 1652, 0, 5, 1650, ntc(30), ntc(30), ntc(28), PMU_IN_IDLE}; pmu_pins_t p;
        pmu_app_step(&A, &x, *t, &p);
        if (!p.main_hold) return;
    }
}
static void zeige(uint16_t code, int max)
{
    for (int s = 0, n = 0; s < 256 && n < max; s++) {
        uint32_t q; memcpy(&q, LOG[s], 4);
        if (q == 0xFFFFFFFFu || (LOG[s][12] | LOG[s][13] << 8) != code) continue;
        printf("  Flash %-22s Nr. %3u, Byte 14-31:", N(code), q); for (int i = 14; i < 32; i++) printf(" %02x", LOG[s][i]); printf("\n"); n++;
    }
}
int main(void)
{
    memset(LOG, 0xFF, sizeof LOG);
    pmu_app_init(&A, (pmu_param_storage_t){pl, ps, NULL}, (pmu_log_storage_t){256, w, r, NULL}, (pmu_log_storage_t){256, nw, nr, NULL}, (pmu_log_storage_t){256, nw, nr, NULL}, tx, NULL, 0x100, 0);
    uint32_t t = 0; uint8_t sv[8] = {0x71}; pmu_app_can_rx(&A, PMU_ID_PARAM_REQUEST, 8, sv, t); schritt(&t, 3000);
    nev = 0;
    pmu_ev_log(&A.ev, PMU_EV_UPDATE_FAILED, 5, t); pmu_ev_log(&A.ev, PMU_EV_UPDATE_FAILED, 2, t);
    pmu_ev_log(&A.ev, PMU_EV_UPDATE_ROLLED_BACK, 0x000102, t);
    pmu_ev_log(&A.ev, PMU_EV_LATCH_CLEARED, 1, t); pmu_ev_log(&A.ev, PMU_EV_LATCH_CLEARED, 2, t);
    for (int i = 0; i < nev; i++) printf("  CAN   %-22s Wert %d\n", N(EV[i].c), EV[i].v);
    zeige(PMU_EV_UPDATE_FAILED, 2); zeige(PMU_EV_UPDATE_ROLLED_BACK, 1); zeige(PMU_EV_LATCH_CLEARED, 2);
    uint32_t vor = pmu_log_newest(&A.ev); nev = 0; SCHREIBFEHLER = true;
    pmu_ev_log(&A.ev, PMU_EV_UPDATE_STARTED, 1, t); pmu_ev_log(&A.ev, PMU_EV_UPDATE_STARTED, 2, t); schritt(&t, 500); SCHREIBFEHLER = false;
    uint8_t e[32]; printf("Schreibfehler im Protokoll: log_write_errors %u, lesbar %d und %d, gemeldete Ereignisse ausser den beiden: %d\n",
                          A.ev.log_write_errors, pmu_log_read(&A.ev, vor + 1, e), pmu_log_read(&A.ev, vor + 2, e), nev - 2);
    nev = 0; uint8_t sd[8] = {PMU_CMD_SHUTDOWN_REQUEST, 7, 5}; pmu_app_can_rx(&A, PMU_ID_COMMAND, 8, sd, t); schritt(&t, 200);
    uint8_t pr[8] = {PMU_CMD_POWEROFF_READY, 8}; pmu_app_can_rx(&A, PMU_ID_COMMAND, 8, pr, t); schritt(&t, 11000);
    for (int i = 0; i < nev; i++) printf("  SHUTDOWN_REQUEST mit Grund 5 -> CAN %s Wert %d\n", N(EV[i].c), EV[i].v);
    zeige(PMU_EV_POWER_OFF, 1);
    return 0;
}
