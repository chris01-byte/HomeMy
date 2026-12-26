/* ZT4 zu T03-06: Versorgung faellt waehrend einer Sektorloeschung des Ereignisprotokolls weg. Unveraenderter Kern (events.c, recorder.c).
 * Modell 1: Loeschen setzt einzelne 0-Bit unabhaengig auf 1 (Annahme des Finders). Modell 2: NOR-Flash programmiert vor dem
 * Loeschen alle Zellen auf 0 (uebliches Verfahren), danach gehen die Zellen mit Anteil p auf 1. Modell 3: Abbruch in dieser
 * Vorprogrammierung (Anteil p der Bit schon 0). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pmu/app.h"
#define CAP 2048u
#define TCAP 32768u
static uint8_t F[TCAP][32];
static uint32_t cap, lesen;
static bool w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; if (s % 128 == 0) memset(F[s], 0xFF, 128 * 32); for (int i = 0; i < 32; i++) F[s][i] &= e[i]; return true; }
static bool r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, F[s], 32); lesen++; return true; }
static double rnd(void) { return rand() / (RAND_MAX + 1.0); }
static uint32_t get32(const uint8_t *b) { return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24; }
static void sektor_stoeren(uint32_t s0, int modell, double p)
{
    for (uint32_t s = s0; s < s0 + 128; s++)
        for (int i = 0; i < 32; i++)
            for (int b = 0; b < 8; b++) {
                uint8_t m = (uint8_t)(1u << b);
                bool eins = F[s][i] & m;
                if (modell == 1) eins = eins || rnd() < p;
                else if (modell == 2) eins = rnd() < p;
                else eins = eins && rnd() >= p;
                F[s][i] = (uint8_t)(eins ? F[s][i] | m : F[s][i] & ~m);
            }
}
/* Startsuche mit Abhilfe: Nummer nur gueltig, wenn einer der 'weit' Vorgaengerplaetze die passende kleinere Nummer traegt */
static uint32_t neueste(int weit)
{
    uint32_t best = 0;
    for (uint32_t s = 0; s < CAP; s++) {
        uint32_t q = get32(F[s]);
        if (q == 0xFFFFFFFFu || q % CAP != s || q <= best) continue;
        bool ok = q == 1;
        for (int k = 1; k <= weit && !ok && q > (uint32_t)k; k++) ok = get32(F[(q - (uint32_t)k) % CAP]) == q - (uint32_t)k;
        if (ok) best = q;
    }
    return best;
}
/* Gegenvorschlag: groesste Nummer, in deren Fenster (2048) mindestens die Haelfte aller plausiblen Eintraege liegt */
static uint32_t neueste_mehrheit(void)
{
    uint32_t best = 0, n = 0;
    static uint32_t q[CAP];
    for (uint32_t s = 0; s < CAP; s++) { uint32_t v = get32(F[s]); if (v != 0xFFFFFFFFu && v && v % CAP == s) q[n++] = v; }
    for (uint32_t i = 0; i < n; i++) {
        if (q[i] <= best) continue;
        uint32_t k = 0;
        for (uint32_t j = 0; j < n; j++) if (q[j] <= q[i] && q[i] - q[j] < CAP) k++;
        if (2 * k >= n) best = q[i];
    }
    return best;
}
int main(void)
{
    pmu_events_t e;
    pmu_log_storage_t st = {CAP, w, r, NULL};
    cap = CAP;
    printf("Ereignisprotokoll 2048 Plaetze, 300 Versuche je Zeile; 'springt' = naechste Nummer liegt mehr als 2048 zu hoch\n");
    for (int m = 1; m <= 3; m++)
        for (int k = 0; k < 7; k++) {
            static const double P[] = {0.02, 0.05, 0.1, 0.3, 0.5, 0.7, 0.9};
            int springt = 0, ab1 = 0, ab128 = 0, abm = 0; double les = 0, weg = 0; int nles = 0;
            for (int v = 0; v < 300; v++) {
                srand((unsigned)(v * 97 + k * 13 + m));
                memset(F, 0xFF, CAP * 32);
                pmu_ev_init(&e, st, NULL, NULL);
                uint32_t n = 3000 + (uint32_t)(rnd() * 20000);
                n = n / 128 * 128 + 127;                                   /* naechster Eintrag loescht einen Sektor */
                e.next_seq = n > 2100 ? n - 2100 : 1;
                for (uint32_t i = e.next_seq; i <= n; i++) pmu_ev_log(&e, PMU_EV_POWER_ON, 0, i);
                uint32_t wahr = pmu_log_newest(&e);
                sektor_stoeren((wahr + 1) % CAP / 128 * 128, m, P[k]);
                pmu_ev_init(&e, st, NULL, NULL);
                uint32_t neu = pmu_log_newest(&e);
                if (neu > wahr + 2048) {
                    springt++; lesen = 0; pmu_log_oldest(&e); les += lesen; nles++;
                    uint8_t b[32]; uint32_t da = 0;
                    for (uint32_t q = wahr - 1919; q <= wahr; q++) da += pmu_log_read(&e, q, b);
                    weg += 1920 - da;
                }
                if (neueste(1) != wahr) ab1++;
                if (neueste(128) != wahr) ab128++;
                if (neueste_mehrheit() != wahr) abm++;
            }
            printf("Modell %d, p = %.2f: springt in %3d von 300 (%5.1f %%), danach unlesbar im Mittel %5.0f von 1920 alten Eintraegen, Lesezugriffe je LOG_INFO %5.0f; "
                   "mit Pruefung des direkten Vorgaengers falsch %d, der 128 Vorgaenger falsch %d, der Mehrheit im Fenster falsch %d\n",
                   m, P[k], springt, springt / 3.0, nles ? weg / nles : 0.0, nles ? les / nles : 0.0, ab1, ab128, abm);
        }
    /* Was wird aus den naechsten Eintraegen nach einem Sprung? Sie gehen auf Plaetze im halb geloeschten Sektor (kein neues Loeschen). */
    for (int m = 1; m <= 2; m++) {
        int faelle = 0, gelesen = 0;
        for (int v = 0; v < 6000 && faelle < 200; v++) {
            srand((unsigned)(v + 77 * m)); memset(F, 0xFF, CAP * 32); pmu_ev_init(&e, st, NULL, NULL);
            uint32_t n = (3000 + (uint32_t)(rnd() * 20000)) / 128 * 128 + 127; e.next_seq = n - 2100;
            for (uint32_t i = e.next_seq; i <= n; i++) pmu_ev_log(&e, PMU_EV_POWER_ON, 0, i);
            sektor_stoeren((n + 1) % CAP / 128 * 128, m, 0.3); pmu_ev_init(&e, st, NULL, NULL);
            uint32_t q = pmu_log_newest(&e); if (q <= n + 2048 || q % 128 > 117) continue;
            faelle++; uint8_t b[32];
            for (int k = 1; k <= 10; k++) pmu_ev_log(&e, PMU_EV_DIP_STOP, 0, 1);
            for (uint32_t k = 1; k <= 10; k++) gelesen += pmu_log_read(&e, q + k, b);
        }
        printf("Modell %d: nach einem Sprung sind von den naechsten 10 Eintraegen im Mittel %.1f lesbar (%d Faelle)\n", m, faelle ? gelesen / (double)faelle : 0.0, faelle);
    }
    /* Luecke durch einen fehlgeschlagenen Schreibvorgang: Abhilfe mit nur einem Vorgaenger */
    memset(F, 0xFF, CAP * 32);
    pmu_ev_init(&e, st, NULL, NULL);
    for (uint32_t i = 1; i <= 500; i++) { if (i == 498) { e.next_seq++; continue; } pmu_ev_log(&e, PMU_EV_POWER_ON, 0, i); }
    for (uint32_t i = 0; i < 2; i++) { }
    printf("Luecke bei 498 (Schreibfehler), neueste 500: Abhilfe mit einem Vorgaenger liefert %u, mit 128 liefert %u\n", neueste(1), neueste(128));
    memset(F, 0xFF, CAP * 32);
    pmu_ev_init(&e, st, NULL, NULL);
    for (uint32_t i = 1; i <= 500; i++) { if (i == 499) { e.next_seq++; continue; } pmu_ev_log(&e, PMU_EV_POWER_ON, 0, i); }
    printf("Luecke bei 499 (vorletzter), neueste 500: Abhilfe mit einem Vorgaenger liefert %u (naechster Eintrag ginge auf belegten Platz), mit 128 liefert %u\n", neueste(1), neueste(128));
    return 0;
}
