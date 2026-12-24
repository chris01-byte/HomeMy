#pragma once
/* Types of the generated parameter and event tables (contracts/hardware/pmu-parameters.yaml, pmu-events.yaml). */
#include <stdint.h>

typedef enum { PMU_T_S32 = 0, PMU_T_U32 = 1, PMU_T_BOOL = 2 } pmu_ptype_t;
typedef enum { PMU_A_RW = 0, PMU_A_RO = 1 } pmu_access_t;

/* Order as in gen_params.py CLASSES. */
enum { PMU_CLASS_INFO = 0, PMU_CLASS_SCHUTZ = 1, PMU_CLASS_BETRIEB = 2, PMU_CLASS_KALIBRIERUNG = 3,
       PMU_CLASS_ANZEIGE = 4, PMU_CLASS_KOMMUNIKATION = 5 };
/* Event severity (byte 2 of PMU_EVENT), clearing and stop kind, order as in gen_params.py. */
enum { PMU_SEV_INFO = 0, PMU_SEV_WARNING = 1, PMU_SEV_STOP = 2, PMU_SEV_FAULT = 3, PMU_SEV_SHUTDOWN = 4 };
enum { PMU_CLEAR_AUTO = 0, PMU_CLEAR_ACK = 1, PMU_CLEAR_RESTART = 2, PMU_CLEAR_SERVICE = 3 };
enum { PMU_STOP_NONE = 0, PMU_STOP_PLANNED = 1, PMU_STOP_NOW = 2 };

typedef struct {
    uint16_t id;
    const char *name;
    pmu_ptype_t type;
    pmu_access_t access;
    uint8_t cls;
    int64_t min, max, start;
} pmu_param_def_t;

typedef struct {
    uint16_t code;
    const char *name;
    uint8_t severity;
    uint8_t clearing;
    uint8_t stop;            /* PMU_STOP_* while the event is active */
} pmu_event_def_t;
