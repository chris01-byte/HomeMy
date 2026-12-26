#pragma once
/* SHA-256 (FIPS 180-4) for the update image check (FW-82, E13: checksum, no signature). Portable, no tables in flash. */
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t h[8];
    uint64_t length;      /* bytes processed */
    uint8_t block[64];
    uint32_t used;        /* bytes in block */
} pmu_sha256_t;

void pmu_sha256_init(pmu_sha256_t *s);
void pmu_sha256_update(pmu_sha256_t *s, const uint8_t *data, size_t len);
void pmu_sha256_final(pmu_sha256_t *s, uint8_t out[32]);
