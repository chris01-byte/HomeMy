/* ZP5: eigene Nachstellung zu F04-02. Unveränderter Kern pmu_core, eigener Flash (2048 Protokolleinträge in 4-KiB-Sektoren,
 * 16 Aufzeichnungen zu 64 KiB), eigenes Platinenmodell. Ablauf: Freigabe, echter Fehler (55 A -> I_STOP), quittiert nach 60 s,
 * danach flattert eine Meldung. Gemessen wird, wann Aufzeichnung und Protokolleintrag des echten Fehlers weg sind. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pmu/app.h"
#define NLOG 2048
#define NREC 16
#define SLOT 65536
static uint8_t logm[NLOG][32], trend[32768][32], bat[256][32], *rec[NREC];
static uint32_t log_erase, rec_count;
static uint8_t par[PMU_PARAM_BLOB_MAX]; static size_t par_len;
static bool pl(void*c,uint8_t*b,size_t cap,size_t*l){(void)c;if(!par_len||par_len>cap)return false;memcpy(b,par,par_len);*l=par_len;return true;}
static bool ps(void*c,const uint8_t*b,size_t l){(void)c;memcpy(par,b,l);par_len=l;return true;}
/* wie storage.c: beim ersten Eintrag eines Sektors wird der Sektor (128 Einträge) gelöscht */
static bool lw(void*c,uint32_t s,const uint8_t e[32]){(void)c;if(s%128==0){memset(logm[s],0xFF,128*32);log_erase++;}memcpy(logm[s],e,32);return true;}
static bool lr(void*c,uint32_t s,uint8_t e[32]){(void)c;memcpy(e,logm[s],32);return true;}
static bool tw(void*c,uint32_t s,const uint8_t e[32]){(void)c;memcpy(trend[s],e,32);return true;}
static bool tr(void*c,uint32_t s,uint8_t e[32]){(void)c;memcpy(e,trend[s],32);return true;}
static bool bw(void*c,uint32_t s,const uint8_t e[32]){(void)c;memcpy(bat[s],e,32);return true;}
static bool br(void*c,uint32_t s,uint8_t e[32]){(void)c;memcpy(e,bat[s],32);return true;}
static bool re(void*c,uint16_t s){(void)c;memset(rec[s],0xFF,SLOT);rec_count++;return true;}
static bool rw(void*c,uint16_t s,uint32_t o,const uint8_t*d,uint32_t n){(void)c;memcpy(rec[s]+o,d,n);return true;}
static bool rr(void*c,uint16_t s,uint32_t o,uint8_t*d,uint32_t n){(void)c;memcpy(d,rec[s]+o,n);return true;}
static const pmu_rec_storage_t RS={NREC,SLOT,re,rw,rr,NULL};
static void onsend(void*c,uint16_t id,const uint8_t d[8]){(void)c;(void)id;(void)d;}
static pmu_app_t A; static uint32_t t; static pmu_pins_t pins; static double bus; static bool armed,prst; static uint8_t hbc,seq; static uint32_t next_hb;
static bool hb_on,permit; static double amp; static uint16_t extra_low; static uint32_t rec_done_at; static bool writing;
static int32_t ntc(double c){double r=1e4*exp(3380.0*(1/(c+273.15)-1/298.15));return (int32_t)lround(3300*r/(r+1e4));}
static void step(void){
  t+=10;
  if(t>=next_hb){next_hb=t+100;if(hb_on){uint8_t h[8]={hbc++,PMU_LC_READY,0,0,0,0,0,0};pmu_app_can_rx(&A,PMU_ID_HEARTBEAT,8,h,t);}}
  uint16_t in=PMU_IN_IDLE; if(armed)in|=PMU_IN_MOTION_ARMED; if(!permit)in&=(uint16_t)~PMU_IN_PERMIT; if(bus>25)in&=(uint16_t)~PMU_IN_CHOP_READY_N; in&=(uint16_t)~extra_low;
  bool gate=pins.motion_request&&armed; double i=gate?amp:0;
  pmu_raw_t r={.ina_mv=40000,.ina_ma=(int32_t)(1500+1000*i),.ina_dc=400,.adc_sys_mv=(int32_t)(40000/23),.adc_motion_mv=(int32_t)(1000*bus/23),.adc_imon_mv=(int32_t)(i*10.465),
    .adc_hall_mv=1650,.adc_th20_mv=ntc(35),.adc_th21_mv=ntc(35),.adc_j15_mv=ntc(30),.inputs=in};
  pmu_app_step(&A,&r,t,&pins);
  bool ok=permit&&pins.main_hold; if(!ok)armed=false; if(pins.motion_reset&&!prst&&ok)armed=true; prst=pins.motion_reset;
  gate=pins.motion_request&&armed; if(gate)bus+=(40-bus)*0.5;else bus-=fmin(bus,0.2);
  /* Schreiben einer Aufzeichnung dauert rund 0,7 s (B20-08) */
  if(pins.rec_pending&&!writing){writing=true;rec_done_at=t+700;}
  if(writing&&t>=rec_done_at){writing=false;int s=pmu_app_rec_write(&A,&RS);pmu_app_rec_done(&A,s,t);}
}
static void run(uint32_t ms){for(uint32_t e=t+ms;t<e;)step();}
static void cmd(uint8_t c){uint8_t d[8]={c,++seq,0,0,0,0,0,0};pmu_app_can_rx(&A,PMU_ID_COMMAND,8,d,t);}
static uint32_t g32(const uint8_t*b){return b[0]|b[1]<<8|b[2]<<16|(uint32_t)b[3]<<24;}
static bool rec_da(uint32_t s){uint8_t h[PMU_REC_HEADER_SIZE];for(int k=0;k<NREC;k++)if(pmu_rec_read_header(&RS,(uint16_t)k,h)&&g32(h+8)==s)return true;return false;}
static bool log_da(uint32_t s){uint8_t e[32];return pmu_log_read(&A.ev,s,e);}
static void fall(const char*name,int art){
  memset(logm,0xFF,sizeof logm);memset(trend,0xFF,sizeof trend);memset(bat,0xFF,sizeof bat);for(int k=0;k<NREC;k++)memset(rec[k],0xFF,SLOT);
  par_len=0;t=0;bus=0;armed=prst=false;hbc=seq=0;next_hb=0;hb_on=permit=true;amp=10;extra_low=0;writing=false;log_erase=rec_count=0;memset(&pins,0,sizeof pins);
  pmu_app_init(&A,(pmu_param_storage_t){pl,ps,NULL},(pmu_log_storage_t){NLOG,lw,lr,NULL},(pmu_log_storage_t){32768,tw,tr,NULL},(pmu_log_storage_t){256,bw,br,NULL},onsend,NULL,0x000100,0);
  pmu_app_set_recordings(&A,&RS);
  step();uint8_t sv[8]={PMU_POP_SAVE_ALL<<4|15,0,0,0,0,0,0,0};pmu_app_can_rx(&A,PMU_ID_PARAM_REQUEST,8,sv,t);
  run(10000);cmd(PMU_CMD_MOTION_ENABLE);run(1500);
  bool frei=pmu_mo_open(&A.mo);
  amp=55;uint32_t vor=pmu_log_newest(&A.ev);run(2600);
  uint32_t s0=0;for(uint32_t q=vor+1;q<=pmu_log_newest(&A.ev);q++){uint8_t e[32];if(pmu_log_read(&A.ev,q,e)&&(e[12]|e[13]<<8)==PMU_EV_I_STOP)s0=q;}
  amp=10;run(57400);cmd(PMU_CMD_FAULT_ACKNOWLEDGE);
  printf("\n%s\n   Freigabe vorher: %s, I_STOP Eintrag %u, Aufzeichnung gespeichert: %s\n",name,frei?"ja":"nein",s0,rec_da(s0)?"ja":"nein");
  uint32_t t0=t,n0=pmu_log_newest(&A.ev),r0=rec_count;uint32_t trec=0,tlog=0;
  while(t-t0<6*3600000u){
    uint32_t p=t-t0;
    if(art==1){hb_on=(p/100)%7==0;}                        /* nur jedes siebte Lebenszeichen kommt an (Lücke 700 ms > 500 ms) */
    if(art==2){permit=(p%2000)>=20;}                        /* J22: alle 2 s für 20 ms offen */
    if(art==3){extra_low=(p/500)%2?PMU_IN_PC_EFUSE_FAULT_N:0;}
    if(art==4){extra_low=(p/10)%2?PMU_IN_INA_ALERT_N:0;}
    if(art==5){permit=(p%60000)>=20;}                        /* J22: einmal je Minute */
    step();
    if(!trec&&!rec_da(s0))trec=t-t0;
    if(!tlog&&!log_da(s0))tlog=t-t0;
    if(p==3600000u)printf("   nach 1 h: %u Protokolleinträge, %u Sektorlöschungen, %u Aufzeichnungen\n",pmu_log_newest(&A.ev)-n0,log_erase,rec_count-r0);
    if(trec&&tlog&&p>3600000u)break;
  }
  if(trec)printf("   Aufzeichnung des echten Fehlers überschrieben nach %.0f s\n",trec/1000.0);else printf("   Aufzeichnung nach 6 h noch da\n");
  if(tlog)printf("   Protokolleintrag überschrieben nach %.0f s = %.1f min\n",tlog/1000.0,tlog/60000.0);else printf("   Protokolleintrag nach 6 h noch da\n");
}
int main(void){for(int k=0;k<NREC;k++)rec[k]=malloc(SLOT);
  fall("1 Lebenszeichen nur zeitweise (Sendeweg U13 oder CAN-Stecker)",1);
  fall("2 Wackelkontakt J22 alle 2 s für 20 ms",2);
  fall("3 PC_EFUSE_FAULT im Halbsekundentakt",3);
  fall("4 INA_ALERT_N wechselt in jedem Regeltakt",4);
  fall("5 Wackelkontakt J22 einmal je Minute",5);
  printf("\nBegrenzung auf einen Eintrag je Meldung in 10 s: Ring mit 2048 Einträgen (nutzbar 1921..2048) reicht %.1f..%.1f h bei einer, %.1f h bei drei flatternden Meldungen\n",1921*10/3600.0,2048*10/3600.0,1921*10/3/3600.0);
  return 0;}
