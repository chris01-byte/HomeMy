/* ZT2: eigener Versuchsaufbau mit dem unveränderten Firmware-Kern pmu_core.
 * Physik im 1-ms-Takt, Kern im 10-ms-Takt wie main.c. Bauen: siehe ZT2_firmware.sh
 * Quellen: Netzliste A3 (U27/U29/U28/U50/U54), Bus 4,34 mF (3921 uF gemessen + 416 uF Lift, ENTSCHEIDUNGEN E2a, externe Stückliste),
 * Grundlast Platine 8,6 mA (R332 22k + Chopper-Steuerung), Antriebe schalten unter 12 V ab (RobStride Handbuch). */
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pmu/app.h"

enum { GESUND, KURZ, GD };
typedef struct {
    double voc, ri, bus, c, i_last, i_ruhe, i_leer;    /* Last bei freigegebenen / gesperrten Antrieben, Grundlast */
    double r_kurz, r7;                    /* KURZ: Kanalwiderstand; GD: r7<0 = durchgebrannt */
    int fehler; bool haupt, armed, prev_reset, permit, chop_flt_low;
    double wdt_ms; bool weiter;           /* weiter: Antriebe ziehen i_last, solange der Bus >12 V hat */
    double chop_ms, i_ist, regen_ms, regen_w;
    double adc_fehler; int wechsel; double i_last2; bool ina_weg;                    /* Verstärkungsfehler des Motion-Bus-Kanals */
} platine_t;
typedef struct { bool lebt; uint8_t st, fl, z, seq; uint32_t next; bool antwortet_drives_off; } lx_t;
typedef struct { pmu_app_t app; platine_t b; lx_t lx; pmu_pins_t p; uint32_t t; bool laut; uint32_t defekt_ms, aus_ms; int n_ev; uint8_t last_reply[8];
    uint8_t fl[PMU_PARAM_BLOB_MAX]; size_t fln; uint8_t lg[512][32]; } welt_t;
static welt_t W;
static bool sl(void *c, uint8_t *b, size_t cap, size_t *n){(void)c; if(!W.fln||W.fln>cap)return false; memcpy(b,W.fl,W.fln); *n=W.fln; return true;}
static bool ss(void *c,const uint8_t *b,size_t n){(void)c; memcpy(W.fl,b,n); W.fln=n; return true;}
static bool lw(void *c,uint32_t s,const uint8_t e[32]){(void)c; memcpy(W.lg[s],e,32); return true;}
static bool lr(void *c,uint32_t s,uint8_t e[32]){(void)c; memcpy(e,W.lg[s],32); return true;}
static bool nw(void *c,uint32_t s,const uint8_t e[32]){(void)c;(void)s;(void)e; return true;}
static bool nr(void *c,uint32_t s,uint8_t e[32]){(void)c;(void)s;(void)e; return false;}
static const char *evname(uint16_t c){int i=pmu_ev_index(c); return i<0?"?":pmu_event_defs[i].name;}
static void out(void *c,uint16_t id,const uint8_t d[8]){(void)c;
    if(id==PMU_ID_EVENT){ uint16_t e=(uint16_t)(d[0]|d[1]<<8); int32_t v=(int32_t)(d[4]|d[5]<<8|d[6]<<16|(uint32_t)d[7]<<24); W.n_ev++;
        if(e==PMU_EV_MOTION_SWITCH_DEFECT&&!W.defekt_ms) W.defekt_ms=W.t;
        if(W.laut) printf("      %8.2f s  Ereignis %04X %s (%d)\n",W.t/1000.0,e,evname(e),v); }
    if(id==PMU_ID_COMMAND_REPLY) memcpy(W.last_reply,d,8); }
/* Gate-Drain-Schluss: Abfall aus ZT2_gd_schluss.txt, 25 Grad, typisch, R7 heil */
static double gd_abfall(double i){ static const double I[]={0,.05,.1,.2,.25,.3,.5,1,2,5,10,20,50}, V[]={0,1.01,1.58,2.68,3.21,3.49,3.70,3.84,3.95,4.25,4.51,4.87,5.77};
    static const double Vo[]={3.0,3.47,3.56,3.66,3.69,3.71,3.78,3.88,3.97,4.27,4.53,4.88,5.78}; const double *v=W.b.r7<0?Vo:V;
    for(int k=1;k<13;k++) if(i<=I[k]) return v[k-1]+(v[k]-v[k-1])*(i-I[k-1])/(I[k]-I[k-1]); return v[12]; }
static double diode(double i){ return i<=1e-4?0.35:0.642+0.045*log(fmax(i/2,1e-4)); }
static void physik(void){ platine_t *b=&W.b; const double dt=1e-3;
    bool gate=W.p.motion_request&&b->armed;
    double sys=b->haupt?b->voc:0;
    double last=b->i_leer*(b->bus>8?1:b->bus/8);
    if(b->bus>12) last+= (gate||b->weiter)?((b->wechsel>0&&(W.t/(uint32_t)b->wechsel)%2)?b->i_last2:b->i_last):b->i_ruhe;
    if(b->regen_ms>0&&!gate){ last-=b->regen_w/fmax(b->bus,5); b->regen_ms-=1; }
    double zu=0;                              /* Strom vom Systembus in den Motion-Bus */
    if(gate&&b->fehler!=GD){ double ziel=sys; double steig=1.0; /* V/ms Rampe */
        double nv=fmin(ziel,b->bus+steig); zu=(nv-b->bus)*b->c/dt+last; b->bus=nv; }
    else { double vmax=-1e9;                 /* Gleichgewicht: Bus = SYS - Abfall(I) */
        if(b->fehler!=GESUND&&b->haupt){ double lo=0,hi=400; for(int k=0;k<50;k++){ double i=(lo+hi)/2;
                double v=sys-i*b->ri-(b->fehler==KURZ?i*b->r_kurz+diode(i):gd_abfall(i)+0*i);
                double frei=b->bus+(i-last)*dt/b->c; if(v>frei) lo=i; else hi=i; } zu=(lo+hi)/2; vmax=0; }
        (void)vmax; b->bus+=(zu-last)*dt/b->c; if(b->bus<0)b->bus=0; }
    if(b->bus>43.0&&b->chop_ms>=50&&b->bus>b->voc) b->bus=43.0;   /* Bremschopper; ohne ihn klemmt D60 */
    if(b->bus>50.0) b->bus=50.0;
    b->i_ist=zu; b->chop_ms=b->bus>12?b->chop_ms+1:0; b->wdt_ms+=1;
    bool wd=b->wdt_ms<1600; bool klar=b->permit&&wd&&!b->chop_flt_low&&b->haupt;
    if(!klar) b->armed=false; if(W.p.motion_reset&&!b->prev_reset&&klar) b->armed=true; b->prev_reset=W.p.motion_reset; }
static int32_t ntc(double t){double r=1e4*exp(3380*(1/(t+273.15)-1/298.15)); return (int32_t)lround(3300*r/(r+1e4));}
static void schritt(void){ platine_t *b=&W.b; double sys=b->haupt?b->voc-(b->i_ist+1.0)*b->ri:0;
    pmu_raw_t r={.ina_mv=(int32_t)lround((b->voc-(b->i_ist+1)*b->ri)*1000),.ina_ma=(int32_t)lround((b->i_ist+1)*1000),.ina_dc=400,
        .adc_sys_mv=(int32_t)lround(sys*1000/23),.adc_motion_mv=(int32_t)lround(b->bus*1000/23*(1+b->adc_fehler)),.adc_imon_mv=(int32_t)lround(b->i_ist*10.465),
        .adc_hall_mv=1650,.adc_th20_mv=ntc(35),.adc_th21_mv=ntc(35),.adc_j15_mv=ntc(30),.inputs=PMU_IN_IDLE};
    if(b->armed) r.inputs|=PMU_IN_MOTION_ARMED; if(!b->permit) r.inputs&=(uint16_t)~PMU_IN_PERMIT;
    if(b->chop_ms>=50) r.inputs&=(uint16_t)~PMU_IN_CHOP_READY_N; if(b->chop_flt_low) r.inputs&=(uint16_t)~PMU_IN_CHOP_FAULT_N;
    if(b->ina_weg) r.ina_mv=r.ina_ma=r.ina_dc=PMU_MEAS_INVALID;
    pmu_app_step(&W.app,&r,W.t,&W.p); if(W.p.wdi_enable) b->wdt_ms=0;
    if(!W.p.main_hold&&b->haupt){ b->haupt=false; W.aus_ms=W.t; if(W.laut) printf("      %8.2f s  Hauptschalter AUS\n",W.t/1000.0);} }
static void lauf(uint32_t ms){ for(uint32_t k=0;k<ms;k++){ W.t++; physik();
        if(W.lx.lebt&&W.t>=W.lx.next){ W.lx.next=W.t+100; uint8_t fl=W.lx.fl; if(W.lx.antwortet_drives_off&&W.app.mo.switch_defect) fl|=PMU_HB_DRIVES_OFF;
            uint8_t h[8]={++W.lx.z,W.lx.st,fl,0,0,0,0,0}; pmu_app_can_rx(&W.app,PMU_ID_HEARTBEAT,8,h,W.t); }
        if(W.t%10==0&&W.b.haupt) schritt(); } }
static uint8_t befehl(uint8_t c){ uint8_t d[8]={c,++W.lx.seq,0,0,0,0,0,0}; pmu_app_can_rx(&W.app,PMU_ID_COMMAND,8,d,W.t); return W.last_reply[2]; }
static bool param(uint16_t id,int32_t v){ return pmu_param_write(&W.app.params,id,v,false,PMU_SRC_PARAM_ACCESS)==PMU_PS_OK; }
static void neu(void){ platine_t b=W.b; memset(&W,0,sizeof W); memset(W.lg,255,sizeof W.lg); W.b=b; W.b.haupt=true; W.b.permit=true; W.b.armed=false; W.b.wdt_ms=0;
    W.lx=(lx_t){.lebt=true,.st=PMU_LC_READY}; pmu_app_init(&W.app,(pmu_param_storage_t){sl,ss,NULL},(pmu_log_storage_t){512,lw,lr,NULL},(pmu_log_storage_t){16,nw,nr,NULL},(pmu_log_storage_t){16,nw,nr,NULL},out,NULL,0x100,0);
    uint8_t s[8]={PMU_POP_SAVE_ALL<<4|15,0,0,0,0,0,0,0}; pmu_app_can_rx(&W.app,PMU_ID_PARAM_REQUEST,8,s,0); }
static platine_t norm(void){ return (platine_t){.voc=40,.ri=0.08,.c=4.34e-3,.i_last=10,.i_ruhe=0.47,.i_leer=0.0086,.r_kurz=0.002,.r7=10}; }
static const char *zust(void){ static const char *n[]={"LOCKED","CHECKING","ARMING","ENABLED","STOPPING"}; return n[pmu_mo_state(&W.app.mo)]; }
static const char *led(void){ static const char *n[]={"UNKNOWN","BOOTING","SELF_TEST","READY","READY_LTD","OPERATING","FAULT","SHUTTING_DOWN"}; return n[W.p.led_state]; }
static void stand(const char *w){ printf("   %8.2f s  %-46s Bus %5.1f V, %s, LED %s, Haupt %s, Sperre 0x%04X%s\n",W.t/1000.0,w,W.b.bus,zust(),led(),W.b.haupt?"EIN":"AUS",W.app.inhibit,W.app.mo.post_check?", Nachpruefung laeuft":""); }
static bool freigeben(void){ befehl(PMU_CMD_MOTION_ENABLE); lauf(400); return pmu_mo_state(&W.app.mo)==PMU_MS_ENABLED; }
static void start(const char *t,platine_t b){ printf("\n== %s\n",t); W.b=b; W.b.fehler=GESUND; neu(); W.laut=false; lauf(1000); if(!freigeben()) printf("   Freigabe misslungen (%s)\n",zust()); lauf(2000); W.b.fehler=b.fehler; W.b.r_kurz=b.r_kurz; W.b.r7=b.r7; W.b.weiter=b.weiter; lauf(200); W.laut=true; stand("Betrieb, Schalterfehler jetzt vorhanden"); }

#ifndef ZT2_NUR_KERN
#include "ZT2_szenarien.inc"
#endif
