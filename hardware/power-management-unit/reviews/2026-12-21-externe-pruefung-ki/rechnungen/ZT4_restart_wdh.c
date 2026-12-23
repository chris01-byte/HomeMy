/* ZT4: Der Dienst wiederholt PMU_RESTART, wenn die Antwort nicht binnen 0,3 s ankommt (bridge.py: timeout 0.3, retries 2, gleicher
 * Rahmen). Der USB-CAN-Adapter sendet einen unquittierten Rahmen weiter, bis die neu startende PMU ihn annimmt. Unveraenderte Firmware.
 * Aufruf: <antwort_verloren 0|1> */
#include <stdlib.h>

#include "ZT4_welt/linux.h"
static int verloren;
enum { T0 = 1, STUFE, TR, NV, OK_, NW, W0 };
#define X L->x
static uint8_t WART[32][10];
void szenario_start(int slot, const char *v, const char *k)
{
    char b[200];
    melde("=== Start %d: ota_%d, Programm %s \"%s\";  %s", Z->starts, slot, v, k, zustand_ota(b, sizeof b));
    X[T0] = (int32_t)welt_ms();
}
static void senden(uint16_t id, const uint8_t d[8])                    /* Adapter: haelt Rahmen, bis jemand quittiert */
{
    if (welt_can_an()) { bus_an_pmu(id, d); return; }
    if (X[NW] < 20) { uint8_t *w = Z->puffer + 10 * X[NW]++; memcpy(w, &id, 2); memcpy(w + 2, d, 8); }
}
void szenario_tx(uint16_t id, const uint8_t d[8])
{
    if (id == PMU_ID_COMMAND_REPLY && d[0] == PMU_CMD_PMU_RESTART) {
        if (verloren && X[NV] == 1) { melde("Antwort auf PMU_RESTART geht verloren oder kommt zu spaet"); return; }
        melde("Antwort auf PMU_RESTART, Ergebnis %d", d[2]); X[OK_] = 1;
    }
    linux_tx(id, d);
    if (id == PMU_ID_EVENT) { uint16_t c = (uint16_t)(d[0] | d[1] << 8); if (c >> 8 == 8) melde("    Ereignis %s", ev_name(c)); }
}
void szenario_ms(void)
{
    if (welt_can_an() && X[NW]) { for (int i = 0; i < X[NW]; i++) { uint16_t id; memcpy(&id, Z->puffer + 10 * i, 2); bus_an_pmu(id, Z->puffer + 10 * i + 2); } melde("    %d wartende Rahmen des Adapters jetzt quittiert", X[NW]); X[NW] = 0; }
    uint32_t t = welt_ms(), dt = t - (uint32_t)X[T0];
    bool hb = L->lebt; L->lebt = false; linux_ms(); L->lebt = hb;
    if ((int32_t)(t - L->naechstes_hb) >= 0) { L->naechstes_hb = t + 100; uint8_t f[8] = {L->zaehler++, L->zustand, L->flags}; senden(PMU_ID_HEARTBEAT, f); }
    if (X[STUFE] == 0 && dt == 1500) { linux_param(PMU_POP_SAVE_ALL, 0, 0); X[STUFE] = 1; }
    if (X[STUFE] == 1 && dt == 12000) { programm_abbild(ABBILD, 20000, "0.1.1", "neu, fehlerfrei"); update_starten(20000, false, false, false); X[STUFE] = 2; }
    if (X[STUFE] == 2 && L->up == 10) { X[STUFE] = 3; X[TR] = (int32_t)t; }
    if (X[STUFE] == 3) {
        uint32_t d = t - (uint32_t)X[TR];
        if (!X[OK_] && X[NV] < 3 && d == 300u * (uint32_t)X[NV]) { X[NV]++; uint8_t f[8] = {PMU_CMD_PMU_RESTART, 1}; melde("Linux: PMU_RESTART, Folge 1, Versuch %d%s", X[NV], welt_can_an() ? "" : " (wartet im Adapter)"); senden(PMU_ID_COMMAND, f); }
        if (d == 8000) { uint32_t v = (uint32_t)welt_app()->params.active[PMU_P_FIRMWARE_VERSION]; melde("8 s spaeter laeuft Version %u.%u.%u, Update-Zustand %u", v >> 16, v >> 8 & 255, v & 255, welt_app()->up.state); ende(ENDE_FERTIG); }
    }
}
int main(int c, char **v)
{
    verloren = c > 1 ? atoi(v[1]) : 1;
    LOG_AN = false;
    printf("######## Antwort auf den ersten PMU_RESTART %s\n", verloren ? "verloren" : "kommt an");
    programm_schreiben(0x10000, "0.1.0", "alt", 20000);
    welt_lauf(10);
    printf("\n");
    return 0;
}
