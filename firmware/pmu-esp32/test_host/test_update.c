/* Host tests: SHA-256 (FIPS 180-4 test vectors) and ISO-TP segmentation, flow control and timeouts. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/isotp.h"
#include "pmu/sha256.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

static void hex(const uint8_t *h, char *out)
{
    for (int i = 0; i < 32; i++) sprintf(out + 2 * i, "%02x", h[i]);
}

static void test_sha256(void)
{
    pmu_sha256_t s;
    uint8_t h[32];
    char x[65];
    pmu_sha256_init(&s);
    pmu_sha256_final(&s, h);
    hex(h, x);
    CHECK(!strcmp(x, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"));
    pmu_sha256_init(&s);
    pmu_sha256_update(&s, (const uint8_t *)"abc", 3);
    pmu_sha256_final(&s, h);
    hex(h, x);
    CHECK(!strcmp(x, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"));
    const char *m = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";     /* 56 bytes: padding edge */
    pmu_sha256_init(&s);
    pmu_sha256_update(&s, (const uint8_t *)m, strlen(m));
    pmu_sha256_final(&s, h);
    hex(h, x);
    CHECK(!strcmp(x, "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"));
    static uint8_t a[1000];
    memset(a, 'a', sizeof a);
    pmu_sha256_init(&s);
    static const size_t chunk[] = {1, 63, 64, 65, 999, 1000};                /* odd pieces across block edges */
    for (size_t done = 0, i = 0; done < 1000000; i++) {
        size_t n = chunk[i % 6] < 1000000 - done ? chunk[i % 6] : 1000000 - done;
        pmu_sha256_update(&s, a, n);
        done += n;
    }
    pmu_sha256_final(&s, h);
    hex(h, x);
    CHECK(!strcmp(x, "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"));   /* one million 'a' */
}

/* ---- ISO-TP ---------------------------------------------------------------------------------------------------- */
typedef struct { uint8_t f[700][8]; int n; } cap_t;
static void capture(void *c, const uint8_t f[8]) { cap_t *k = c; if (k->n < 700) memcpy(k->f[k->n++], f, 8); }

static void test_isotp_receive(void)
{
    static pmu_isotp_t t;
    static cap_t k;
    memset(&k, 0, sizeof k);
    pmu_isotp_init(&t, capture, &k);
    uint8_t sf[8] = {0x03, 0x02, 0xAA, 0xBB, 0xCC, 0xCC, 0xCC, 0xCC};
    CHECK(pmu_isotp_on_frame(&t, sf, 1, 0) && t.rx_len == 3 && t.rx[0] == 0x02 && t.rx[2] == 0xBB);
    CHECK(!pmu_isotp_on_frame(&t, sf, 1, 0) && t.errors == 1);            /* previous request not handled */
    pmu_isotp_request_done(&t);

    /* 20 bytes: first frame, flow control from the PMU, two consecutive frames. */
    uint8_t ff[8] = {0x10, 20, 0, 1, 2, 3, 4, 5};
    CHECK(!pmu_isotp_on_frame(&t, ff, 2, 10));
    CHECK(k.n == 1 && k.f[0][0] == 0x30 && k.f[0][1] == 0 && k.f[0][2] == 2 && k.f[0][3] == 0xCC);
    uint8_t cf1[8] = {0x21, 6, 7, 8, 9, 10, 11, 12};
    uint8_t cf2[8] = {0x22, 13, 14, 15, 16, 17, 18, 19};
    CHECK(!pmu_isotp_on_frame(&t, cf1, 2, 11));
    CHECK(pmu_isotp_on_frame(&t, cf2, 2, 12) && t.rx_len == 20);
    bool ok = true;
    for (int i = 0; i < 20; i++) ok = ok && t.rx[i] == i;
    CHECK(ok);
    pmu_isotp_request_done(&t);

    /* Wrong sequence number aborts; a stalled transfer times out. */
    pmu_isotp_on_frame(&t, ff, 2, 100);
    uint8_t bad[8] = {0x22, 0, 0, 0, 0, 0, 0, 0};
    CHECK(!pmu_isotp_on_frame(&t, bad, 2, 101) && !t.rx_active);
    pmu_isotp_on_frame(&t, ff, 2, 200);
    pmu_isotp_poll(&t, 1200);
    CHECK(t.rx_active);
    pmu_isotp_poll(&t, 1201);
    CHECK(!t.rx_active);

    /* 4095 bytes with sequence numbers wrapping 15 -> 0. */
    uint8_t big[8] = {0x1F, 0xFF, 0, 0, 0, 0, 0, 0};
    pmu_isotp_on_frame(&t, big, 1, 2000);
    bool done = false;
    for (int i = 1, got = 6; got < 4095; i++, got += 7) {
        uint8_t cf[8] = {(uint8_t)(0x20 | (i & 15)), (uint8_t)i, 0, 0, 0, 0, 0, 0};
        done = pmu_isotp_on_frame(&t, cf, 1, 2000);
    }
    CHECK(done && t.rx_len == 4095);
}

static void test_isotp_send(void)
{
    static pmu_isotp_t t;
    static cap_t k;
    memset(&k, 0, sizeof k);
    pmu_isotp_init(&t, capture, &k);
    uint8_t d[100];
    for (int i = 0; i < 100; i++) d[i] = (uint8_t)i;
    CHECK(pmu_isotp_send(&t, d, 5, 0) && k.n == 1 && k.f[0][0] == 5 && k.f[0][5] == 4 && k.f[0][6] == 0xCC);
    CHECK(!pmu_isotp_sending(&t));

    k.n = 0;
    CHECK(pmu_isotp_send(&t, d, 100, 0) && k.n == 1 && k.f[0][0] == 0x10 && k.f[0][1] == 100);
    CHECK(!pmu_isotp_send(&t, d, 10, 0));                                  /* one response at a time */
    pmu_isotp_poll(&t, 5);
    CHECK(k.n == 1);                                                      /* waits for flow control */
    uint8_t fc[8] = {0x30, 3, 0, 0, 0, 0, 0, 0};                          /* block size 3, STmin 0 */
    pmu_isotp_on_frame(&t, fc, 1, 6);
    pmu_isotp_poll(&t, 7);
    CHECK(k.n == 4 && k.f[1][0] == 0x21 && k.f[3][0] == 0x23 && pmu_isotp_sending(&t));
    pmu_isotp_poll(&t, 8);
    CHECK(k.n == 4);                                                      /* block done: waits again */
    uint8_t fc2[8] = {0x30, 0, 5, 0, 0, 0, 0, 0};                         /* no blocks, STmin 5 ms */
    pmu_isotp_on_frame(&t, fc2, 1, 10);
    pmu_isotp_poll(&t, 10);
    CHECK(k.n == 5);
    pmu_isotp_poll(&t, 14);
    CHECK(k.n == 5);
    pmu_isotp_poll(&t, 30);                                               /* 4 frames due after 20 ms */
    CHECK(k.n == 9);
    pmu_isotp_poll(&t, 100);
    CHECK(k.n == 15 && !pmu_isotp_sending(&t));                           /* 6 + 14 x 7 >= 100 */
    uint8_t all[100];
    memcpy(all, k.f[0] + 2, 6);
    for (int i = 1; i < 15; i++) memcpy(all + 6 + 7 * (i - 1), k.f[i] + 1, i < 14 ? 7 : 3);
    CHECK(!memcmp(all, d, 100) && k.f[14][4] == 0xCC);

    /* No flow control: give up after N_Bs. */
    pmu_isotp_send(&t, d, 50, 200);
    pmu_isotp_poll(&t, 1200);
    CHECK(pmu_isotp_sending(&t));
    pmu_isotp_poll(&t, 1201);
    CHECK(!pmu_isotp_sending(&t));
    uint8_t ovf[8] = {0x32, 0, 0, 0, 0, 0, 0, 0};                         /* receiver overflow: give up */
    pmu_isotp_send(&t, d, 50, 2000);
    pmu_isotp_on_frame(&t, ovf, 1, 2001);
    CHECK(!pmu_isotp_sending(&t));
}

int main(void)
{
    test_sha256();
    test_isotp_receive();
    test_isotp_send();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
