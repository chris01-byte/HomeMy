#pragma once
/*
 * CAN frames of contracts/hardware/pmu-can-interface.md: identifiers, byte layouts and the heartbeat monitor.
 * Every frame has 8 data bytes, little endian. Functions only pack and unpack; they have no side effects.
 */
#include <stdbool.h>
#include <stdint.h>

#define PMU_CAN_DLC 8

enum pmu_can_id {
    PMU_ID_EVENT = 0x300,
    PMU_ID_HEARTBEAT = 0x301,
    PMU_ID_STATUS = 0x302,
    PMU_ID_COMMAND = 0x303,
    PMU_ID_COMMAND_REPLY = 0x304,
    PMU_ID_HOLD_STATUS = 0x305,
    PMU_ID_TIME_SYNC = 0x308,
    PMU_ID_MEAS_BATTERY = 0x310,
    PMU_ID_MEAS_BUSES = 0x311,
    PMU_ID_MEAS_TEMPERATURES = 0x312,
    PMU_ID_MEAS_ENERGY = 0x313,
    PMU_ID_MEAS_IO = 0x314,
    PMU_ID_PARAM_REQUEST = 0x320,
    PMU_ID_PARAM_REPLY = 0x321,
    PMU_ID_ISOTP_REQUEST = 0x330,
    PMU_ID_ISOTP_RESPONSE = 0x331,
};

#define PMU_INVALID_U16 0xFFFFu
#define PMU_INVALID_S16 0x7FFF

/* Lifecycle / LED state codes (heartbeat byte 1, status byte 1 bits 4-7). */
enum { PMU_LC_UNKNOWN = 0, PMU_LC_BOOTING, PMU_LC_SELF_TEST, PMU_LC_READY, PMU_LC_READY_LIMITED, PMU_LC_OPERATING,
       PMU_LC_FAULT, PMU_LC_SHUTTING_DOWN };
/* Displayed LED states of the PMU alone: switching on was refused (FW-16); something is about to move (FW-69); the
 * button is being held (FW-15). */
enum { PMU_LED_BATTERY_EMPTY = 8, PMU_LED_MOTION_WARNING = 9, PMU_LED_BUTTON_HELD = 10 };
/* PMU state (status byte 1 bits 0-3). */
enum { PMU_ST_STARTING = 0, PMU_ST_WAIT_LINUX, PMU_ST_RUN, PMU_ST_SHUTTING_DOWN, PMU_ST_FAULT, PMU_ST_UPDATING,
       PMU_ST_OFF };
/* Motion state (status byte 2). */
enum { PMU_MS_LOCKED = 0, PMU_MS_CHECKING, PMU_MS_ARMING, PMU_MS_ENABLED, PMU_MS_STOPPING_PLANNED, PMU_MS_HOLDING,
       PMU_MS_ARMS_ONLY };
/* HOLD_STATUS byte 0 (contracts/hardware/pmu-arms-hold.md) and byte 1: do wheels and lift have power, as measured? */
enum { PMU_HOLD_NONE = 0, PMU_HOLD_COVERED, PMU_HOLD_HOLDING };
enum { PMU_DP_UNKNOWN = 0, PMU_DP_OFF, PMU_DP_ON };
/* Heartbeat flags (byte 2). */
enum { PMU_HB_MOTION_IDLE = 1u << 0, PMU_HB_ARMS_PARKED = 1u << 1, PMU_HB_DRIVES_OFF = 1u << 2,
       PMU_HB_SERVICE_SESSION = 1u << 3, PMU_HB_ARMS_FREE = 1u << 4 };
/* Requests to Linux (status byte 3). */
enum { PMU_RQ_PARK_ARMS = 1u << 0, PMU_RQ_DRIVES_OFF = 1u << 1, PMU_RQ_GO_TO_DOCK = 1u << 2,
       PMU_RQ_SHUTDOWN_PENDING = 1u << 3, PMU_RQ_REDUCE_LOAD = 1u << 4, PMU_RQ_CHARGING = 1u << 5,
       PMU_RQ_STATION_SUPPLY = 1u << 6 };
/* Motion inhibit bits (status bytes 4-5). */
enum { PMU_INH_NO_HEARTBEAT = 0, PMU_INH_LINUX_NOT_READY, PMU_INH_FAULT_ACK, PMU_INH_CHARGING, PMU_INH_CHOPPER,
       PMU_INH_PERMIT_LOOP, PMU_INH_UNDERVOLTAGE, PMU_INH_OVERVOLTAGE, PMU_INH_TEMPERATURE, PMU_INH_SWITCH_DEFECT,
       PMU_INH_START_DELAY, PMU_INH_PARAM_SET, PMU_INH_UPDATE, PMU_INH_SHUTDOWN, PMU_INH_FAULT_ACTIVE,
       PMU_INH_STATION };
/* Commands (COMMAND byte 0) and results (COMMAND_REPLY byte 2). */
enum { PMU_CMD_MOTION_ENABLE = 0x01, PMU_CMD_MOTION_STOP_PLANNED = 0x02, PMU_CMD_MOTION_STOP_NOW = 0x03, PMU_CMD_DRIVE_STOP_NOW = 0x04,
       PMU_CMD_SHUTDOWN_REQUEST = 0x10, PMU_CMD_POWEROFF_READY = 0x11, PMU_CMD_FAULT_ACKNOWLEDGE = 0x20, PMU_CMD_SERVICE_CLEAR = 0x21,
       PMU_CMD_CALIBRATE_BUS_ADC = 0x30, PMU_CMD_CALIBRATE_HALL_ZERO = 0x31, PMU_CMD_PMU_RESTART = 0x40,
       PMU_CMD_LED_TEST = 0x41, PMU_CMD_UPDATE_CONFIRM = 0x50 };
enum { PMU_CR_ACCEPTED = 0, PMU_CR_DONE = 1, PMU_CR_REJECTED = 2, PMU_CR_UNKNOWN_COMMAND = 3, PMU_CR_BAD_ARGUMENT = 4 };
enum { PMU_REASON_MOTION_NOT_LOCKED = 0x40, PMU_REASON_STATE = 0x41 };

typedef struct {
    uint8_t counter, linux_state, flags, mode;
} pmu_heartbeat_frame_t;

typedef struct {
    uint8_t counter, pmu_state, led_state, motion_state, requests;
    uint16_t inhibit;
    uint8_t uv_stage, temp_stage, current_stage;
    bool ov_warning, unsaved;
    uint8_t active_events;
} pmu_status_frame_t;

typedef struct {
    uint8_t command, sequence;
    uint8_t args[6];
} pmu_command_frame_t;

typedef struct {
    uint8_t command, sequence, result, reason;
    uint32_t detail;
} pmu_command_reply_t;

void pmu_encode_status(const pmu_status_frame_t *s, uint8_t out[8]);
/* power: PMU_DP_*, drive_mv: voltage for wheels and lift; left_s: until the arms lose their power, PMU_INVALID_U16 while
 * not holding. */
void pmu_encode_hold_status(uint8_t hold, uint8_t power, uint16_t drive_mv, uint16_t left_s, uint8_t out[8]);
void pmu_encode_event(uint16_t code, uint8_t severity, uint32_t log_seq, int32_t value, uint8_t out[8]);
void pmu_encode_command_reply(const pmu_command_reply_t *r, uint8_t out[8]);
/* Measurements: pass PMU_INVALID_U16 / PMU_INVALID_S16 for unavailable values (see pmu_sat_* helpers). */
void pmu_encode_meas_battery(uint16_t batt_mv, int16_t batt_10ma, int16_t charge_10ma, uint16_t soc_permille,
                             uint8_t out[8]);
void pmu_encode_meas_buses(uint16_t sys_mv, uint16_t motion_mv, int16_t motion_10ma, uint16_t rest_mv, uint8_t out[8]);
void pmu_encode_meas_temperatures(int16_t th20_dc, int16_t th21_dc, int16_t j15_dc, int16_t ina_dc, uint8_t out[8]);
void pmu_encode_meas_energy(int32_t charge_mah, int32_t energy_cwh, uint8_t out[8]);
void pmu_encode_meas_io(uint16_t inputs, uint8_t outputs, uint16_t chop_on_ms, uint16_t chop_switch_ons, uint8_t out[8]);

void pmu_decode_heartbeat(const uint8_t in[8], pmu_heartbeat_frame_t *h);
void pmu_decode_command(const uint8_t in[8], pmu_command_frame_t *c);
uint64_t pmu_decode_time_sync(const uint8_t in[8]);

/* Value helpers: clamp to the frame range; values that do not fit are reported as invalid. */
uint16_t pmu_sat_u16(int64_t v);
int16_t pmu_sat_s16(int64_t v);

/* Heartbeat monitor (FW-20, FW-21). A frame refreshes only if its counter differs from the previous one. */
typedef struct {
    bool seen;
    bool ever_valid;
    uint8_t last_counter;
    uint32_t last_ms;
    pmu_heartbeat_frame_t last;
} pmu_heartbeat_t;

void pmu_hb_init(pmu_heartbeat_t *hb);
/* Returns true if the frame was accepted as a fresh heartbeat. */
bool pmu_hb_on_frame(pmu_heartbeat_t *hb, const uint8_t in[8], uint32_t now_ms);
bool pmu_hb_valid(const pmu_heartbeat_t *hb, uint32_t now_ms, uint32_t stale_ms);
/* Linux reports a lifecycle state that allows motion (READY, READY_LIMITED or OPERATING). */
bool pmu_hb_linux_ready(const pmu_heartbeat_t *hb);
/* ... or is shutting down in order: what it says about arms and wheels counts. A computer that has just started knows nothing. */
bool pmu_hb_knows_robot(const pmu_heartbeat_t *hb);
