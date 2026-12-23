/* ZT4 zu T03-05: Freigabe unmittelbar nach Rueckkehr des Lebenszeichens. Unveraenderte Firmware, U51 (TPS3431) nach Datenblatt
 * SNVSB66A S. 3 und 6: WDO low fuer tRST, WDI waehrenddessen ohne Wirkung, danach neue Frist tWD.
 * Aufruf: <tWD_ms> <tRST_ms> <Ausfall_ms> <Verzug_ms>   Ausgabe: 0 frei, 1 LATCH_CLEARED(1), 2 abgelehnt */
#include <stdlib.h>

#include "ZT4_welt/linux.h"
static int ausfall, verzug;
enum { T0 = 1, STUFE, TR, EV1, ACK };
#define X L->x
void szenario_start(int slot, const char *v, const char *k) { (void)slot; (void)v; (void)k; X[T0] = (int32_t)welt_ms(); }
void szenario_tx(uint16_t id, const uint8_t d[8])
{
    linux_tx(id, d);
    if (id == PMU_ID_EVENT && (d[0] | d[1] << 8) == PMU_EV_LATCH_CLEARED && X[STUFE] >= 4) X[EV1] = d[4];
}
void szenario_ms(void)
{
    linux_ms();
    uint32_t t = welt_ms(), dt = t - (uint32_t)X[T0];
    if (X[STUFE] == 0 && dt == 1500) { linux_param(PMU_POP_SAVE_ALL, 0, 0); X[STUFE] = 1; }
    if (X[STUFE] == 1 && dt == 12000) { linux_befehl(PMU_CMD_MOTION_ENABLE, 0, 0); X[STUFE] = 2; }
    if (X[STUFE] == 2 && dt == 13000) { X[STUFE] = 3; L->lebt = false; }
    if (X[STUFE] == 3 && dt == 13000 + (uint32_t)ausfall) { L->lebt = true; L->naechstes_hb = t; X[STUFE] = 4; X[TR] = (int32_t)t; }
    if (X[STUFE] == 4 && t - (uint32_t)X[TR] == (uint32_t)verzug) { linux_befehl(PMU_CMD_MOTION_ENABLE, 0, 0); X[STUFE] = 5; }
    if (X[STUFE] == 5 && t - (uint32_t)X[TR] == (uint32_t)verzug + 1500) {
        int r = X[EV1] == 1 ? 1 : (Z->armed && Z->request) ? 0 : 2;
        char b[4] = {(char)('0' + r), 0};
        fputs(b, stdout);
        ende(ENDE_FERTIG);
    }
}
int main(int c, char **v)
{
    if (c < 5) return 1;
    T_WD_US = (uint32_t)atoi(v[1]) * 1000; T_RST_US = (uint32_t)atoi(v[2]) * 1000; ausfall = atoi(v[3]); verzug = atoi(v[4]);
    LOG_AN = false;
    programm_schreiben(0x10000, "0.1.0", "alt", 20000);
    welt_lauf(2);
    return 0;
}
