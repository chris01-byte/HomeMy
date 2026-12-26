/* ZT4 zu T03-04: Befehle ueber CAN halten die Regelaufgabe an. Unveraenderte main.c (Zeile 68) und storage.c.
 * Aufruf: <art> <je_s> <loeschen_us> <schreiben_us_fest>
 *   art 1 SAVE_ALL, 2 Parameter-Schreiber mit wechselndem Wert, 3 Lebenszeichen (Gegenprobe), 4 SAVE_ALL ohne Schreiber,
 *   Freigabe steht; ab 0 s Flut fuer 20 s, nach 5 s MOTION_STOP_NOW dazwischen */
#include <stdlib.h>

#include "ZT4_welt/linux.h"
static int art, rate;
enum { T0 = 1, STUFE, TF, N, S0, STOPP, ARMED_AUS, REQ_AUS, TX0 };
#define X L->x
void szenario_start(int slot, const char *v, const char *k) { (void)slot; (void)v; (void)k; X[T0] = (int32_t)welt_ms(); }
void szenario_tx(uint16_t id, const uint8_t d[8]) { linux_tx(id, d); }
static void flut(uint32_t d)
{
    /* genau 'rate' Rahmen je Sekunde, gleichmaessig verteilt (hoechstens 7 je ms) */
    while ((uint64_t)X[N] < (uint64_t)d * (uint64_t)rate / 1000) {
        static uint8_t hb;
        if (art == 1) linux_param(PMU_POP_SAVE_ALL, 0, 0);
        else if (art == 2) linux_param(PMU_POP_WRITE, 0x0701, 40 + (X[N] & 1));          /* led_brightness_pct 40/41 */
        else { uint8_t f[8] = {++hb, L->zustand, L->flags}; bus_an_pmu(PMU_ID_HEARTBEAT, f); }
        X[N]++;
    }
}
void szenario_ms(void)
{
    linux_ms();
    uint32_t t = welt_ms(), dt = t - (uint32_t)X[T0];
    if (X[STUFE] == 0 && dt == 1500) { linux_param(PMU_POP_SAVE_ALL, 0, 0); X[STUFE] = 1; }
    if (X[STUFE] == 1 && dt == 12000) { linux_befehl(PMU_CMD_MOTION_ENABLE, 0, 0); X[STUFE] = 2; }
    if (X[STUFE] == 2 && dt == 14000) {
        if (!Z->armed || !Z->request) { printf("Freigabe kam nicht zustande\n"); ende(ENDE_FERTIG); }
        X[STUFE] = 3; X[TF] = (int32_t)t; X[S0] = (int32_t)Z->schritte; Z->max_abstand_us = 0; Z->letzter_schritt_us = Z->t_us;
        X[TX0] = (int32_t)Z->tx_n;
        Z->rx_verloren_fifo = Z->rx_verloren_q = Z->rx_ok = 0; Z->flash_us = 0; Z->loeschungen = 0;
    }
    if (X[STUFE] != 3) return;
    uint32_t d = t - (uint32_t)X[TF];
    if (!X[ARMED_AUS] && !Z->armed) X[ARMED_AUS] = (int32_t)d + 1;
    if (X[STOPP] && !X[REQ_AUS] && !Z->request) X[REQ_AUS] = (int32_t)d - 5000 + 1;
    if (d < 20000) flut(d);
    if (d == 5000) { X[STOPP] = 1; linux_befehl(PMU_CMD_MOTION_STOP_NOW, 0, 0); }
    if (d == 20000) {
        uint32_t s = Z->schritte - (uint32_t)X[S0];
        uint64_t off = Z->t_us - Z->letzter_schritt_us, m = Z->max_abstand_us > off ? Z->max_abstand_us : off;
        printf("%s %5d/s: Schritte in 20 s %5u, groesster Abstand %8.1f ms, U51 nimmt Freigabe %s%.2f s, STOP_NOW an ESP_MOTION_REQUEST %s, "
               "Loeschungen %4u, Flash %4.1f s, verloren FIFO %5u Schlange %6u, Rahmen der PMU %u/s\n",
               art == 1 ? "SAVE_ALL " : art == 2 ? "Schreiber" : "Lebensz. ", rate, s, m / 1000.0,
               X[ARMED_AUS] ? "nach " : "nicht ", X[ARMED_AUS] ? (X[ARMED_AUS] - 1) / 1000.0 : 0.0,
               X[REQ_AUS] ? ({ static char b[40]; snprintf(b, sizeof b, "nach %d ms", X[REQ_AUS] - 1); b; }) : "nie",
               Z->loeschungen, Z->flash_us / 1e6, Z->rx_verloren_fifo, Z->rx_verloren_q, (Z->tx_n - (uint32_t)X[TX0]) / 20);
        ende(ENDE_FERTIG);
    }
}
int main(int c, char **v)
{
    if (c < 3) return 1;
    art = atoi(v[1]); rate = atoi(v[2]);
    if (c > 3) ZEIT_LOESCHEN = (uint32_t)atoi(v[3]);
    if (c > 4) ZEIT_SCHREIBEN_FEST = (uint32_t)atoi(v[4]);
    LOG_AN = false;
    programm_schreiben(0x10000, "0.1.0", "alt", 20000);
    welt_lauf(3);
    return 0;
}
