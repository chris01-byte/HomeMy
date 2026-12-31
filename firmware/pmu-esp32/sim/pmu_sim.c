/*
 * Simulated PMU: the real firmware core (pmu_core) with a model of the A5 board, running in real time on Linux.
 *
 *   pmu_sim [--port 5710] [--peer-port 5711] [--state DIR]
 *
 * The ports lie below those that Linux (32768 to 60999) and ROS (from 7400) hand out to other programs.
 * CAN frames travel as UDP datagrams on 127.0.0.1: the simulator receives on --port and sends to --peer-port.
 * Datagram: u16 id (little endian), u8 dlc, 8 data bytes.
 * Simulation control: UDP text commands on --port + 2, for example "battery 32.5", "permit 0", "button",
 * "temp 75", "chopper 0", "stuck 1" (motion switch), "drive_stuck 1" (switch for wheels and lift does not open),
 * "drive_short 1" (short circuit in their cables), "drive_fall 20" (their branch loses so many V/s while off), "current 15", "short 60" (short circuit on the motion bus), "charger 2" (charge
 * current in A), "hall 0" (sensor cable pulled), "ina 0" (battery measurement does not answer), "ntc 0" (wire of the
 * board sensor TH20 broken), "fault motion_flt 1", "status".
 * "button" switches a robot that is off on again; with an empty battery the PMU refuses that. "button 6" holds the
 * button for 6 s; the hard cut by the push-button controller is not modelled.
 * Flash is emulated by files in --state DIR (default ~/.local/state/homemy-pmu-sim), so settings, event log,
 * trend, recordings, the battery record and the second program area survive a restart of the simulator.
 * Firmware update: the image goes into ota.bin; it is "valid" if it starts with the ESP32 image byte 0xE9. Its
 * version comes from the ESP-IDF app description inside the image (offset 32: magic 0xABCD5432, offset 48: version
 * text "a.b.c"), otherwise from UPDATE_BEGIN. After PMU_RESTART the simulator runs as that version, pending
 * verification, like the ESP-IDF boot loader with rollback enabled. Nothing here touches real hardware.
 */
#define _POSIX_C_SOURCE 200809L
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "pmu/app.h"

#define LOG_CAP 2048u
#define TREND_CAP 32768u
#define BAT_CAP 256u
#define REC_SLOTS 16u
#define REC_SLOT_SIZE 65536u
#define FW_VERSION 0x000100u          /* 0.1.0, simulation, until an update installs another version */
#define OTA_SLOT_SIZE (2u * 1024u * 1024u)

/* ---- board model ------------------------------------------------------------------------------------------ */
typedef struct {
    double batt_v, load_a, motion_a, bus_v, temp_main, temp_motion, temp_bank, charge_a, short_a;
    bool armed, prev_reset, permit, chopper_works, switch_stuck, hall_off, ina_off, ntc_open;
    bool motion_flt, motion_temp_flt, chop_fault, main_fault, pc_efuse_fault, chop_active;
    uint32_t bus_up_ms, button_until, wdi_ms, window_until;
    bool powered, tripped;
    double gate_v, drive_gate_v, drive_v, drive_fall;                /* the switch for wheels and lift: branch, its fall per ms while off */
    bool drive_stuck, drive_short, drive_trip;
} board_t;

static board_t B = {.batt_v = 40.0, .load_a = 3.0, .temp_main = 32, .temp_motion = 33, .temp_bank = 28,
                    .permit = true, .chopper_works = true, .powered = true, .drive_fall = 0.05};

static int32_t ntc_adc(double t_c, double beta)               /* 47 kOhm to 3.3 V, range up to about 1250 mV */
{
    double r = 10000.0 * exp(beta * (1.0 / (t_c + 273.15) - 1.0 / 298.15)), mv = 3300.0 * r / (r + 47000.0);
    return mv > 1250.0 ? PMU_ADC_OVERRANGE : (int32_t)lround(mv);
}
static int32_t bus_adc(double v) { return (int32_t)lround(v * 1000 / 31.653); }

static void board_step(const pmu_pins_t *o, uint32_t dt)
{
    B.wdi_ms = o->wdi_enable ? 0 : B.wdi_ms + dt;                  /* TPS3431: clears the latch without service */
    bool wdo_low = B.wdi_ms >= 1600 && (B.wdi_ms - 1600) % 1800 < 200;
    bool clear_ok = B.permit && !B.motion_flt && !B.motion_temp_flt && !B.chop_fault && o->main_hold && !wdo_low;
    if (!clear_ok) B.armed = false;
    if (o->motion_reset && !B.prev_reset && clear_ok) B.armed = true;
    B.prev_reset = o->motion_reset;
    bool gate = (o->motion_request && B.armed) || B.switch_stuck;
    if (!o->motion_request) B.tripped = false;
    if (gate && o->fast_watch == PMU_FW_RAMP_CURRENT && 17 + B.short_a * 9.995 > o->fast_limit_mv) B.tripped = true;   /* 0.2 ms current watch */
    if (B.tripped) gate = false;
    B.gate_v = gate ? fmin(B.gate_v + 0.9 * dt, 60) : 0;            /* ramp of about 47 ms */
    if (gate) B.bus_v = fmin(B.batt_v, fmax(B.bus_v, B.gate_v));
    else B.bus_v -= fmin(B.bus_v, 0.02 * dt);
    B.bus_up_ms = B.bus_v > 20.0 ? B.bus_up_ms + dt : 0;
    bool want = o->drive_request && B.armed && B.permit && B.bus_up_ms >= 360;   /* U602; bootstrap capacitor of U601 */
    B.drive_trip = want && (B.drive_trip || B.drive_short);
    bool on = B.drive_stuck || (want && !B.drive_trip);
    B.drive_gate_v = B.drive_stuck ? 60 : on ? fmin(B.drive_gate_v + 1.4 * dt, 60) : 0;                 /* about 30 ms */
    B.drive_v = on ? fmax(B.drive_v, B.drive_gate_v) : fmax(B.drive_v - B.drive_fall * dt, 0);
    B.drive_v = fmin(B.drive_v, B.bus_v + (on ? 0 : 0.7));                                             /* diode of Q601 */
}

static pmu_raw_t board_raw(uint32_t now)
{
    bool ready = B.chopper_works && B.bus_up_ms >= 50;
    double motion_a = B.bus_v > 20.0 ? B.motion_a : 0.0;
    double sag = (B.load_a + motion_a) * 0.08;                     /* 80 mOhm source resistance */
    pmu_raw_t r = {.ina_mv = (int32_t)lround((B.batt_v - sag) * 1000), .ina_ma = (int32_t)lround((B.load_a + motion_a) * 1000),
                   .ina_dc = (int32_t)lround(B.temp_main * 10 + 50), .adc_sys_mv = bus_adc(B.batt_v - sag),
                   .adc_motion_mv = bus_adc(fmin(B.bus_v, B.batt_v - sag)), .adc_drive_mv = bus_adc(fmin(B.drive_v, B.batt_v - sag)),
                   .adc_imon_mv = (int32_t)lround(17 + motion_a * 9.995),
                   .fast_trip = B.tripped ? PMU_FW_RAMP_CURRENT : PMU_FW_NONE, .fast_trip_mv = (int32_t)lround(17 + B.short_a * 9.995),
                   /* Pololu 5240 with 47 kOhm in the signal line and R403 */
                   .adc_hall_mv = B.hall_off ? 0 : (int32_t)lround((1650 + 132 * B.charge_a) * 100 / 147),
                   .adc_th20_mv = B.ntc_open ? PMU_ADC_OVERRANGE : ntc_adc(B.temp_main, 3380), .adc_th21_mv = ntc_adc(B.temp_motion, 3380),
                   .adc_j15_mv = ntc_adc(B.temp_bank, 3977),
                   .inputs = PMU_IN_IDLE};
    if (B.ina_off) r.ina_mv = r.ina_ma = r.ina_dc = PMU_MEAS_INVALID;
    if (B.armed) r.inputs |= PMU_IN_MOTION_ARMED;
    if (!B.permit) r.inputs &= (uint16_t)~PMU_IN_PERMIT;
    if (ready) r.inputs &= (uint16_t)~PMU_IN_CHOP_READY_N;
    if (B.motion_flt) r.inputs &= (uint16_t)~PMU_IN_MOTION_FLT_N;
    if (B.motion_temp_flt) r.inputs &= (uint16_t)~PMU_IN_MOTION_TEMP_FLT_N;
    if (B.chop_fault) r.inputs &= (uint16_t)~PMU_IN_CHOP_FAULT_N;
    if (B.main_fault) r.inputs &= (uint16_t)~PMU_IN_MAIN_FAULT_N;
    if (B.pc_efuse_fault) r.inputs &= (uint16_t)~PMU_IN_PC_EFUSE_FAULT_N;
    if (B.chop_active) r.inputs &= (uint16_t)~PMU_IN_CHOP_ACTIVE_N;
    if (B.drive_trip) r.inputs &= (uint16_t)~PMU_IN_DRIVE_FLT_N;
    if ((int32_t)(B.button_until - now) > 0) r.inputs &= (uint16_t)~PMU_IN_BUTTON_INT_N;
    return r;
}

/* ---- flash emulation in files ----------------------------------------------------------------------------- */
static char state_dir[512];

static int open_file(const char *name, size_t size)
{
    char path[640];
    snprintf(path, sizeof path, "%s/%s", state_dir, name);
    int fd = open(path, O_RDWR | O_CREAT, 0600);
    if (fd < 0) { perror(path); exit(1); }
    struct stat st;
    fstat(fd, &st);
    if ((size_t)st.st_size < size) {               /* new file: erased flash reads 0xFF */
        uint8_t ff[4096];
        memset(ff, 0xFF, sizeof ff);
        for (size_t off = (size_t)st.st_size; off < size; off += sizeof ff)
            if (pwrite(fd, ff, size - off < sizeof ff ? size - off : sizeof ff, (off_t)off) < 0) exit(1);
    }
    return fd;
}

static int fd_params, fd_log, fd_trend, fd_rec, fd_bat;

static bool p_load(void *c, uint8_t *buf, size_t cap, size_t *len)
{
    (void)c;
    uint8_t hdr[4];
    if (pread(fd_params, hdr, 4, 0) != 4) return false;
    uint32_t n = (uint32_t)hdr[0] | (uint32_t)hdr[1] << 8 | (uint32_t)hdr[2] << 16 | (uint32_t)hdr[3] << 24;
    if (n == 0 || n > cap) return false;
    if (pread(fd_params, buf, n, 4) != (ssize_t)n) return false;
    *len = n;
    return true;
}
static bool p_save(void *c, const uint8_t *buf, size_t len)
{
    (void)c;
    uint8_t hdr[4] = {(uint8_t)len, (uint8_t)(len >> 8), 0, 0};
    return pwrite(fd_params, buf, len, 4) == (ssize_t)len && pwrite(fd_params, hdr, 4, 0) == 4;
}
static bool l_w(void *c, uint32_t s, const uint8_t e[32]) { return pwrite(*(int *)c, e, 32, (off_t)s * 32) == 32; }
static bool l_r(void *c, uint32_t s, uint8_t e[32]) { return pread(*(int *)c, e, 32, (off_t)s * 32) == 32; }
static bool r_erase(void *c, uint16_t s)
{
    (void)c;
    uint8_t ff[4096];
    memset(ff, 0xFF, sizeof ff);
    for (uint32_t o = 0; o < REC_SLOT_SIZE; o += sizeof ff)
        if (pwrite(fd_rec, ff, sizeof ff, (off_t)s * REC_SLOT_SIZE + o) != (ssize_t)sizeof ff) return false;
    return true;
}
static bool r_write(void *c, uint16_t s, uint32_t o, const uint8_t *d, uint32_t n)
{ (void)c; return pwrite(fd_rec, d, n, (off_t)s * REC_SLOT_SIZE + o) == (ssize_t)n; }
static bool r_read(void *c, uint16_t s, uint32_t o, uint8_t *d, uint32_t n)
{ (void)c; return pread(fd_rec, d, n, (off_t)s * REC_SLOT_SIZE + o) == (ssize_t)n; }

/* ---- UDP ---------------------------------------------------------------------------------------------------- */
static int sock_can, sock_ctl;
static struct sockaddr_in peer;

static void can_send(void *ctx, uint16_t id, const uint8_t d[8])
{
    (void)ctx;
    uint8_t m[11] = {(uint8_t)id, (uint8_t)(id >> 8), 8};
    memcpy(m + 3, d, 8);
    sendto(sock_can, m, sizeof m, 0, (struct sockaddr *)&peer, sizeof peer);
}

static int udp_bind(int port)
{
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port), .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
    if (s < 0 || bind(s, (struct sockaddr *)&a, sizeof a) < 0) { perror("bind"); exit(1); }
    fcntl(s, F_SETFL, O_NONBLOCK);
    return s;
}

static uint32_t now_ms(void)                   /* time since the simulator started, like the ESP32 uptime */
{
    static uint64_t start;
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    uint64_t ms = (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
    if (!start) start = ms - 1;
    return (uint32_t)(ms - start);
}

static pmu_app_t APP;                                   /* static: contains the 57 KB recorder */
static volatile sig_atomic_t stop;
static void on_signal(int s) { (void)s; stop = 1; }

static const pmu_rec_storage_t REC = {REC_SLOTS, REC_SLOT_SIZE, r_erase, r_write, r_read, NULL};

/* ---- second program area and boot loader --------------------------------------------------------------------- */
typedef struct { uint32_t magic, running, previous, selected_version, rejected; uint8_t selected, pending, rolled_back; } boot_t;
static boot_t BOOT = {0x544F4F42u, FW_VERSION, 0, 0, 0, 0, 0, 0};
static int fd_ota, fd_boot;
static uint32_t image_version;

static void boot_save(void) { if (pwrite(fd_boot, &BOOT, sizeof BOOT, 0) != (ssize_t)sizeof BOOT) perror("boot"); }
static bool o_begin(void *c, uint32_t n)
{
    (void)c;
    static uint8_t ff[4096];
    memset(ff, 0xFF, sizeof ff);
    for (uint32_t o = 0; o < n; o += sizeof ff)
        if (pwrite(fd_ota, ff, sizeof ff, o) != (ssize_t)sizeof ff) return false;
    return true;
}
static bool o_write(void *c, uint32_t o, const uint8_t *d, uint32_t n) { (void)c; return pwrite(fd_ota, d, n, o) == (ssize_t)n; }
static bool o_finish(void *c)
{
    (void)c;
    uint8_t h[80];
    if (pread(fd_ota, h, sizeof h, 0) != (ssize_t)sizeof h || h[0] != 0xE9) return false;
    unsigned a, b, v;
    image_version = APP.up.version;
    char text[33] = {0};
    memcpy(text, h + 48, 32);
    if (h[32] == 0x32 && h[33] == 0x54 && h[34] == 0xCD && h[35] == 0xAB && sscanf(text, "%u.%u.%u", &a, &b, &v) == 3)
        image_version = a << 16 | b << 8 | v;
    return true;
}
static bool o_select(void *c) { (void)c; BOOT.selected = 1; BOOT.selected_version = image_version; boot_save(); return true; }
static void o_cancel(void *c) { (void)c; BOOT.selected = 0; boot_save(); }
static bool o_confirm(void *c) { (void)c; BOOT.pending = 0; boot_save(); return true; }
static const pmu_update_port_t OTA_PORT = {OTA_SLOT_SIZE, o_begin, o_write, o_finish, o_select, o_cancel, o_confirm, NULL};

/* What the boot loader starts: a selected new image pending verification; an unconfirmed image that restarted
 * goes back to the previous one. */
static uint8_t boot_decide(void)
{
    uint8_t state = PMU_BOOT_NORMAL;
    if (BOOT.pending) {
        BOOT.rejected = BOOT.running;
        BOOT.running = BOOT.previous;
        BOOT.pending = 0;
        BOOT.rolled_back = 1;
    }
    if (BOOT.selected) {
        BOOT.previous = BOOT.running;
        BOOT.running = BOOT.selected_version;
        BOOT.selected = 0;
        BOOT.pending = 1;
        state = PMU_BOOT_PENDING_VERIFY;
    } else if (BOOT.rolled_back) {
        BOOT.rolled_back = 0;
        state = PMU_BOOT_AFTER_ROLLBACK;
    }
    boot_save();
    return state;
}

static void power_on(uint32_t t, bool cold)                         /* cold: switched on, not a restart of the ESP32 */
{
    uint8_t boot = boot_decide();
    const pmu_app_config_t cfg = {.params = {p_load, p_save, NULL, NULL}, .log = {LOG_CAP, l_w, l_r, &fd_log},
                                  .trend = {TREND_CAP, l_w, l_r, &fd_trend}, .battery = {BAT_CAP, l_w, l_r, &fd_bat},
                                  .send = can_send, .firmware_version = BOOT.running, .reset_reason = cold ? 1 : 3, .cold_start = cold};
    pmu_app_init(&APP, &cfg, t);
    pmu_app_set_update(&APP, &OTA_PORT, boot, BOOT.rejected);
    pmu_app_set_recordings(&APP, &REC);
    if (boot != PMU_BOOT_NORMAL)
        printf("Start Version %u.%u.%u (%s)\n", BOOT.running >> 16, BOOT.running >> 8 & 255, BOOT.running & 255,
               boot == PMU_BOOT_PENDING_VERIFY ? "neu, wartet auf Bestätigung" : "nach Rücknahme des Updates");
    B.powered = true;
    B.armed = false;
    if (cold) B.window_until = t + 5000;                            /* the hardware keeps the main switch closed so long */
    printf("PMU an (Simulation)\n");
    fflush(stdout);
}

static void control(const char *cmd, uint32_t t, struct sockaddr_in *from, socklen_t fl)
{
    char key[32] = {0}, arg2[32] = {0};
    double v = 0;
    int n = sscanf(cmd, "%31s %lf", key, &v);
    char reply[256] = "ok";
    if (!strcmp(key, "battery") && n == 2) B.batt_v = v;
    else if (!strcmp(key, "load") && n == 2) B.load_a = v;
    else if (!strcmp(key, "current") && n == 2) B.motion_a = v;
    else if (!strcmp(key, "short") && n == 2) B.short_a = v;
    else if (!strcmp(key, "temp") && n == 2) B.temp_main = B.temp_motion = v;
    else if (!strcmp(key, "temp_bank") && n == 2) B.temp_bank = v;
    else if (!strcmp(key, "permit") && n == 2) B.permit = v != 0;
    else if (!strcmp(key, "chopper") && n == 2) B.chopper_works = v != 0;
    else if (!strcmp(key, "stuck") && n == 2) B.switch_stuck = v != 0;
    else if (!strcmp(key, "drive_stuck") && n == 2) B.drive_stuck = v != 0;
    else if (!strcmp(key, "drive_short") && n == 2) B.drive_short = v != 0;
    else if (!strcmp(key, "drive_fall") && n == 2) B.drive_fall = v / 1000;
    else if (!strcmp(key, "chop_active") && n == 2) B.chop_active = v != 0;
    else if (!strcmp(key, "charger") && n == 2) B.charge_a = v;
    else if (!strcmp(key, "hall") && n == 2) B.hall_off = v == 0;
    else if (!strcmp(key, "ina") && n == 2) B.ina_off = v == 0;
    else if (!strcmp(key, "ntc") && n == 2) B.ntc_open = v == 0;
    else if (!strcmp(key, "button")) {                             /* "button 6": held for 6 s */
        if (!B.powered) power_on(t, true);
        else B.button_until = t + (n == 2 ? (uint32_t)(v * 1000) : 150);
    } else if (!strcmp(key, "fault") && sscanf(cmd, "%31s %31s %lf", key, arg2, &v) == 3) {
        bool on = v != 0;
        if (!strcmp(arg2, "motion_flt")) B.motion_flt = on;
        else if (!strcmp(arg2, "motion_temp_flt")) B.motion_temp_flt = on;
        else if (!strcmp(arg2, "chop_fault")) B.chop_fault = on;
        else if (!strcmp(arg2, "main_fault")) B.main_fault = on;
        else if (!strcmp(arg2, "pc_efuse")) B.pc_efuse_fault = on;
        else snprintf(reply, sizeof reply, "unbekannter Fehler %s", arg2);
    } else if (!strcmp(key, "status")) {
        snprintf(reply, sizeof reply,
                 "{\"powered\":%s,\"battery\":%.2f,\"load\":%.2f,\"current\":%.2f,\"temp\":%.1f,\"temp_bank\":%.1f,"
                 "\"permit\":%s,\"chopper\":%s,\"stuck\":%s,\"bus\":%.2f,\"drive\":%.2f,\"charger\":%.2f,\"hall\":%s}",
                 B.powered ? "true" : "false", B.batt_v, B.load_a, B.motion_a, B.temp_main, B.temp_bank,
                 B.permit ? "true" : "false", B.chopper_works ? "true" : "false", B.switch_stuck ? "true" : "false", B.bus_v, B.drive_v,
                 B.charge_a, B.hall_off ? "false" : "true");
    } else snprintf(reply, sizeof reply, "unbekannter Befehl");
    sendto(sock_ctl, reply, strlen(reply), 0, (struct sockaddr *)from, fl);
}

int main(int argc, char **argv)
{
    int port = 5710, peer_port = 5711;
    const char *home = getenv("HOME");
    snprintf(state_dir, sizeof state_dir, "%s/.local/state/homemy-pmu-sim", home ? home : ".");
    for (int i = 1; i + 1 < argc; i += 2) {
        if (!strcmp(argv[i], "--port")) port = atoi(argv[i + 1]);
        else if (!strcmp(argv[i], "--peer-port")) peer_port = atoi(argv[i + 1]);
        else if (!strcmp(argv[i], "--state")) snprintf(state_dir, sizeof state_dir, "%s", argv[i + 1]);
    }
    char mk[600];
    snprintf(mk, sizeof mk, "%s", state_dir);
    for (char *p = mk + 1; *p; p++) if (*p == '/') { *p = 0; mkdir(mk, 0700); *p = '/'; }
    mkdir(mk, 0700);
    fd_params = open_file("params.bin", 4096);
    fd_log = open_file("eventlog.bin", LOG_CAP * 32u);
    fd_trend = open_file("trend.bin", TREND_CAP * 32u);
    fd_rec = open_file("recordings.bin", REC_SLOTS * REC_SLOT_SIZE);
    fd_bat = open_file("battery.bin", BAT_CAP * 32u);
    fd_ota = open_file("ota.bin", OTA_SLOT_SIZE);
    fd_boot = open_file("boot.bin", sizeof BOOT);
    boot_t stored;
    if (pread(fd_boot, &stored, sizeof stored, 0) == (ssize_t)sizeof stored && stored.magic == BOOT.magic) BOOT = stored;

    sock_can = udp_bind(port);
    sock_ctl = udp_bind(port + 2);
    peer = (struct sockaddr_in){.sin_family = AF_INET, .sin_port = htons((uint16_t)peer_port),
                                .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);
    printf("PMU-Simulation: CAN über UDP %d -> %d, Steuerung %d, Zustand in %s\n", port, peer_port, port + 2, state_dir);
    uint32_t t = now_ms(), next = t;
    power_on(t, true);
    pmu_pins_t pins = {0};
    while (!stop) {
        t = now_ms();
        if ((int32_t)(t - next) < 0) {
            struct timespec d = {0, (long)(next - t) * 1000000L};
            nanosleep(&d, NULL);
            continue;
        }
        next += 10;
        uint8_t m[64];
        struct sockaddr_in from;
        socklen_t fl = sizeof from;
        ssize_t n;
        while ((n = recvfrom(sock_can, m, sizeof m, 0, NULL, NULL)) == 11)
            if (B.powered) pmu_app_can_rx(&APP, (uint16_t)(m[0] | m[1] << 8), m[2], m + 3, t);
        char cmd[128];
        while ((n = recvfrom(sock_ctl, cmd, sizeof cmd - 1, 0, (struct sockaddr *)&from, &fl)) > 0) {
            cmd[n] = 0;
            control(cmd, t, &from, fl);
        }
        if (!B.powered) { pins = (pmu_pins_t){0}; board_step(&pins, 10); continue; }
        pmu_raw_t raw = board_raw(t);
        pmu_app_step(&APP, &raw, t, &pins);
        board_step(&pins, 10);
        if (pins.rec_pending) {
            int slot = pmu_app_rec_flush(&APP, &REC, t);
            printf("Aufzeichnung gespeichert: Platz %d\n", slot);
            fflush(stdout);
        }
        if (pins.update_work) pmu_app_update_work(&APP);          /* worker task; here between two cycles */
        if (pins.rollback) {
            BOOT.selected = 0;                                      /* pending stays set: boot loader rolls back */
            boot_save();
            printf("Update nicht bestätigt: Neustart mit der vorherigen Version\n");
            power_on(t, false);
        } else if (pins.restart_requested) { printf("Neustart der PMU\n"); power_on(t, false); }
        if (!pins.main_hold && (int32_t)(t - B.window_until) >= 0) {
            B.powered = false;
            printf("PMU aus (Selbsthaltung gelöst). \"button\" schaltet wieder ein.\n");
            fflush(stdout);
        }
    }
    printf("Simulation beendet\n");
    return 0;
}
