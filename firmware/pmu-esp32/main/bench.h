/* Bench build only (PMU_BENCH), see bench.c. */
#pragma once
void bench_start(void);
void bench_hang_point(void);              /* called in the control task */
