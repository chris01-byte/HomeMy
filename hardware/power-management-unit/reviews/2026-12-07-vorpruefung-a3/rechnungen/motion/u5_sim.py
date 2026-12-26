#!/usr/bin/env python3
"""U5-Filter A3-11 (15 uF an MOTION_LATCH_UV_SENSE) zusammen mit der nativen UVLO von U2 (R35/R36, ungefiltert).
Aufruf: python3 u5_sim.py  (schreibt u5_ergebnisse.json, u5_*.cir; braucht ngspice)
Modell: Teiler 226k/10k, C=15 uF, Komparator 1.242 V mit 6 mV Hysterese (TLV3011B typ.), Open-Drain an 10k/3.3 V;
U2 EN/UVLO 1.18 V steigend / 1.11 V fallend ohne Filter; Latch U27 = geloescht sobald MOTION_FLT_N low war.
Nicht modelliert: Toleranzen (siehe Tabelle unten), Laufzeiten im us-Bereich, Ladungspumpe."""
import subprocess,re,json,os
from math import log
HERE=os.path.dirname(os.path.abspath(__file__))
T="""* U5-Filter: {name}
Vsys sys 0 pwl({pwl})
R62 sys inp 226k
R63 inp 0 10k
Cf inp 0 {c} ic={ic}
R35 sys en 226k
R36 en 0 10k
Bcmp cmp 0 V = (v(inp) - 1.242 + 0.003*(2*v(cmps)-1)) > 0 ? 1 : 0
Rc cmp cmps 1k
Cc cmps 0 10n ic={c0}
Bflt flt 0 V = v(cmps) > 0.5 ? 3.3 : 0.03
Buv uv 0 V = (v(en) - 1.145 + 0.035*(2*v(uvs)-1)) > 0 ? 1 : 0
Ru uv uvs 1k
Cu uvs 0 1n ic={c0}
Blat 0 lat I = v(flt) < 1.0 ? 1m : 0
Cl lat 0 1n ic=0
Rl lat 0 1g
Dl lat lc DC1
Vlc lc 0 1
.model DC1 D(IS=1e-12)
Bgate gate 0 V = (v(uvs) > 0.5 && v(lat) < 0.5) ? 1 : 0
.tran 50u {tstop} uic
.control
run
meas tran fltmin min v(flt)
meas tran t_flt_low when v(flt)=1.0 fall=1
meas tran t_flt_high when v(flt)=1.0 rise=1
meas tran t_uv_off when v(uvs)=0.5 fall=1
meas tran t_uv_on when v(uvs)=0.5 rise=1
meas tran gate_end find v(gate) at={tend}
meas tran inp_min min v(inp)
.endc
.end
"""
def dip(v0,v1,td): return f"0 {v0} 10m {v0} 10.05m {v1} {10+td}m {v1} {10.05+td}m {v0}"
cases={
 "einbruch_36_24V_50ms": dict(pwl=dip(36,24,50),ic=36/23.6,c0=1,tstop="400m",tend="390m"),
 "einbruch_36_24V_200ms": dict(pwl=dip(36,24,200),ic=36/23.6,c0=1,tstop="600m",tend="590m"),
 "einbruch_33_25V_50ms": dict(pwl=dip(33,25,50),ic=33/23.6,c0=1,tstop="400m",tend="390m"),
 "einbruch_42_20V_100ms": dict(pwl=dip(42,20,100),ic=42/23.6,c0=1,tstop="500m",tend="490m"),
 "einbruch_36_27V_500ms_nur_U5": dict(pwl=dip(36,27,500),ic=36/23.6,c0=1,tstop="900m",tend="890m"),
 "start_42V": dict(pwl="0 0 1m 42",ic=0,c0=0,tstop="900m",tend="890m"),
 "start_31V": dict(pwl="0 0 1m 31",ic=0,c0=0,tstop="900m",tend="890m"),
}
res={}
for n,d in cases.items():
    f=os.path.join(HERE,f"u5_{n}.cir"); open(f,"w").write(T.format(name=n,c="15u",**d))
    out=subprocess.run(["ngspice","-b",f],capture_output=True,text=True,cwd=HERE).stdout
    r={m.group(1):float(m.group(2)) for m in re.finditer(r"^(\w+)\s*=\s*([-+0-9.eE]+)",out,re.M)}
    res[n]=r or {"fehler":out[-400:]}
    lat = r.get("fltmin",9)<1.0
    print(f"{n:32s} U5 meldet: {'ja, nach %.0f ms'%((r['t_flt_low']-0.01)*1e3) if 't_flt_low' in r and not n.startswith('start') else ('Freigabe nach %.0f ms'%(r.get('t_flt_high',0)*1e3) if n.startswith('start') else 'nein')}"
          f" | native UVLO aus: {'%.2f ms'%((r['t_uv_off']-0.01)*1e3) if 't_uv_off' in r else '-'}, wieder ein: {'%.2f ms'%((r['t_uv_on']-0.01)*1e3) if 't_uv_on' in r else '-'} | Gate am Ende: {r.get('gate_end')}")
json.dump(res,open(os.path.join(HERE,"u5_ergebnisse.json"),"w"),indent=1)
print("\nLaengster Einbruch OHNE Ansprechen von U5 (ms), Einbruch tiefer als native UVLO fallend 25.96..26.67 V -> Gate schaltet aus und selbsttaetig wieder ein:")
k=23.6; R=226e3*10e3/236e3
print("  V0 -> V1     tau min 98 ms   nominal 144 ms   max 198 ms")
for v0 in (42,36,33,31):
    for v1 in (25.9,24,20,10,0):
        a,b=v0/k,v1/k; f=log((a-b)/(1.242-b))
        print(f"  {v0:>2} -> {v1:>4} V   {0.098*f*1e3:6.0f}        {0.1436*f*1e3:6.0f}        {0.198*f*1e3:6.0f}")
print("\nRueckspeisung in V3V3 ueber die Eingangsdiode von U5, I = C*dU/dt bei abfallender V3V3 (abs. max. 10 mA):")
for dv,txt in ((150,"5-V-Wandler aus, C246 1000 uF stuetzt (0.15 V/ms)"),(667,"Grenze 10 mA"),(4000,"V5V kurz/abgezogen, 25 uF an V3V3 bei 0.1 A (4 V/ms)")):
    print(f"  dU/dt={dv:5d} V/s: {15e-6*dv*1e3:5.1f} mA  ({txt})")
