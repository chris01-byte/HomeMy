#!/usr/bin/env python3
"""Motion-Gate A3 (TPS48110 + 2x2 PSMN1R4-100ASE, C1 47 nF + 10 Ohm nach BATT_N): Ein-/Ausschalten, Kurzschluss.
Aufruf: python3 run_gate_sims.py   (schreibt gate_ergebnisse.json, Netzlisten gate_*.cir; braucht ngspice)
Vereinfachungen: VDMOS-Modell auf typ. Datenblattwerte abgeglichen (fet.inc); je Bank ein Ersatz-FET mit doppelten Werten (ideale
Aufteilung); Treiber = ideale 12-V-Quelle BST-SRC, PU 3.2 Ohm, PD als Widerstand (0.69 typ / 1.34 max, keine 4-A-Grenze);
Quelle 42 V, 70 mOhm, 2 uH (Projektannahme); SYS-Bus 0.3 uF + TVS 50.5 V/5.5 mOhm; Bus 940 uF/12.5 mOhm/10 nH;
SCP: Schwelle 100 A hinter RC 2.74 us, Laufzeit 4 us; kein Layout, keine Temperatur."""
import subprocess, json, re, os
HERE=os.path.dirname(os.path.abspath(__file__))
BASE="""* Motion-Gate A3: {title}
.include fet.inc
Vbat bat 0 42
Rsrc bat n1 70m
Lsrc n1 sys 2u
Csys sys 0 0.3u
D2 0 sys DTVS
.model DTVS D(BV=50.5 IBV=1m RS=5.5m IS=1e-9 N=1.5)
Rsh sys sns 0.5m
Vm78 sns d78 0
M78 d78 g78 com {fet}
Rg78 gd g78 5
M910 bus g910 com {fet}
Rg910 gd g910 5
Rgs gd com 2.5meg
Rcom com bus 10meg
Vbst bst com 12
Spu bst pu on 0 SWPU
R34 pu gd 180k
Spd gd com off 0 SWPD
.model SWPU SW(vt=0.5 vh=0.1 ron=3.2 roff=1g)
.model SWPD SW(vt=0.5 vh=0.1 ron={rpd} roff=1g)
C1 gd c1m {c1}
R2 c1m 0 {r2}
{zener}
Cbus bus cb1 940u
Resr cb1 cb2 12.5m
Lesl cb2 0 10n
C300 bus 0 1u
D60 0 bus DSMCJ
.model DSMCJ D(BV=50 IBV=1m RS=20m IS=1e-9 N=1.5)
Rbleed bus 0 6.9k
{extra}
Vcmd cmd 0 {cmd}
Bis israw 0 V = i(Vm78)
Rf israw isf 2.74k
Cf isf 0 1n
Btrip trip 0 V = v(isf) > 100 ? 1 : 0
T1 trip 0 tripd 0 Z0=50 TD=4u
Rt tripd 0 50
Blat 0 lat I = v(tripd) > 0.5 ? 10m : 0
Clat lat 0 1n
Rlat lat 0 1g
Dlat lat latc DCL
Vlatc latc 0 1
.model DCL D(IS=1e-12)
{uvlo}
Bon on 0 V = (v(cmd) > 0.5 && v(lat) < 0.5 && v(uvok) > 0.5) ? 1 : 0
Boff off 0 V = (v(cmd) > 0.5 && v(lat) < 0.5 && v(uvok) > 0.5) ? 0 : 1
.options reltol=2e-3 abstol=1e-8 vntol=1e-4 method=gear
.tran {tstep} {tstop}
.control
run
let vgs = v(g78)-v(com)
let vpd = v(gd)-v(com)
let vds = v(sns)-v(com)
let p78 = vds*i(vm78)
let dvs = deriv(v(sys))/1e6
let vc1 = v(gd)-v(c1m)
meas tran ipk max i(vm78)
meas tran vgsmax max vgs
meas tran vpdmax max vpd
meas tran vpdmin min vpd
meas tran vsysmax max v(sys)
meas tran vsysmin min v(sys)
meas tran dvdtmax max dvs
meas tran dvdtmin min dvs
meas tran vcommin min v(com)
meas tran vc1max max vc1
meas tran pmax max p78
meas tran e78 integ p78
{meas}
.endc
.end
"""
SHORT="""Ssh bus sh1 shc 0 SWSH
Lsh sh1 sh2 {lsh}
Rshx sh2 0 {rsh}
Vshc shc 0 pulse(0 1 20u 10n 10n 1 2)
.model SWSH SW(vt=0.5 vh=0.1 ron=1m roff=1g)
Rload bus 0 2.1
"""
ZEN="Dz com gd DZ15\n.model DZ15 D(BV=15 IBV=1m RS=1 IS=1e-12)"
EXT="Lcab bus bx 1u\nRcab bx by 10m\nCext by 0 {cext}\n"
cases={}
def case(name,**k):
    d=dict(title=name,uvlo="Vuvok uvok 0 1",fet="ASE14B",rpd=0.69,r2="10",c1="47n",zener="",extra="",cmd="dc 1",tstep="5n",tstop="150u",meas="")
    d.update(k); cases[name]=d
M_ON="meas tran t10 when v(bus)=4.2 rise=1\nmeas tran t90 when v(bus)=37.8 rise=1\nmeas tran tp when p78=pmax\nmeas tran vds_pk find vds when p78=pmax\nmeas tran i_pk find i(vm78) when p78=pmax"
on=dict(cmd="pulse(0 1 1m 1u 1u 1 2)",tstep="20u",tstop="140m",meas=M_ON)
case("ein_3921uF_ohne_Last",extra=EXT.format(cext="2981u"),**on)
case("ein_8621uF_5A",extra=EXT.format(cext="7681u")+"Rload bus 0 8.4\n",**on)
case("ein_3921uF_20A_Wiederanlauf",extra=EXT.format(cext="2981u")+"Rload bus 0 2.1\n",**on)
case("ein_3921uF_ohne_C1",c1="1p",extra=EXT.format(cext="2981u"),**dict(on,tstep="2u",tstop="40m"))
M_OFF="meas tran toff when i(vm78)=3 fall=last\nmeas tran e_ab integ p78 from=50u to=80u"
off=dict(cmd="pulse(1 0 50u 10n 10n 1 2)",tstop="80u",meas=M_OFF,extra="Rload bus 0 0.7\n")
case("aus_60A_mit_C1",**off); case("aus_60A_ohne_C1",c1="1p",**off); case("aus_60A_mit_C1_RPDmax",rpd=1.34,**off)
M_SC="meas tran tvgs when vgs=vgsmax\nmeas tran com_a find v(com) at=20.2u\nmeas tran vgs_a find vgs at=20.2u\nmeas tran com_b find v(com) at=22u\nmeas tran vgs_b find vgs at=22u\nmeas tran com_c find v(com) at=30u\nmeas tran vgs_c find vgs at=30u\nmeas tran ttrip when v(lat)=0.5 rise=1\nmeas tran toff when i(vm78)=3 fall=last\nmeas tran e_sc integ p78 from=20u to=150u\nmeas tran i_trip find i(vm78) when v(lat)=0.5 rise=1"
for nm,l,r in (("Klemme",100e-9,5e-3),("Kabel",2e-6,20e-3)):
    for cn,c1,z,rpd in (("mit_C1","47n","",0.69),("ohne_C1","1p","",0.69),("mit_C1_Zener15V","47n",ZEN,0.69),("mit_C1_RPDmax","47n","",1.34)):
        case(f"kurzschluss_{nm}_{cn}",c1=c1,zener=z,rpd=rpd,extra=SHORT.format(lsh=l,rsh=r),meas=M_SC)
for nm,l,r in (("Klemme",100e-9,5e-3),("Kabel",2e-6,20e-3)):
    for r2 in ("470","2.2k"):
        case(f"kurzschluss_{nm}_mit_C1_R2_{r2}",r2=r2,extra=SHORT.format(lsh=l,rsh=r),meas=M_SC)
    case(f"kurzschluss_{nm}_mit_C1_R2_470_Zener15V",r2="470",zener=ZEN,extra=SHORT.format(lsh=l,rsh=r),meas=M_SC)
for fm in ("ASE14BMIN","ASE14BMAX"):
    case(f"kurzschluss_Klemme_mit_C1_{fm}",fet=fm,extra=SHORT.format(lsh=100e-9,rsh=5e-3),meas=M_SC)
case("ein_3921uF_R2_2.2k",r2="2.2k",extra=EXT.format(cext="2981u"),**on)
case("aus_60A_mit_C1_R2_2.2k",r2="2.2k",**off)
UV="""Buvr uvraw 0 V = (v(sys)/23.6 - 1.145 + 0.035*(2*v(uvok)-1)) > 0 ? 1 : 0
T2 uvraw 0 uvd 0 Z0=50 TD=3.5u
Rt2 uvd 0 50
Ruv uvd uvok 100
Cuv uvok 0 100p"""
M_UV=M_SC+"\nmeas tran t_uv_off when v(uvok)=0.5 fall=1\nmeas tran t_uv_on when v(uvok)=0.5 rise=1\nmeas tran i_uv_off find i(vm78) when v(uvok)=0.5 fall=1\nmeas tran e_neu integ p78 from=1m to=14m\nmeas tran p_neu max p78 from=1m to=14m\nmeas tran i_neu max i(vm78) from=1m to=14m"
case("kurzschluss_Klemme_mit_C1_native_UVLO",uvlo=UV,extra=SHORT.format(lsh=100e-9,rsh=5e-3),meas=M_UV,tstep="50n",tstop="14m")
case("kurzschluss_Kabel_mit_C1_native_UVLO",uvlo=UV,extra=SHORT.format(lsh=2e-6,rsh=20e-3),meas=M_UV,tstep="50n",tstop="14m")
case("ein_auf_Fehler_0.45Ohm",extra="Rload bus 0 0.45\n",**dict(on,tstop="80m"))
case("ein_auf_Fehler_0.1Ohm",extra="Rload bus 0 0.1\n",**dict(on,tstop="80m",meas=M_ON+"\nmeas tran ttrip when v(lat)=0.5 rise=1"))
import sys
if len(sys.argv)>1: cases={k:v for k,v in cases.items() if sys.argv[1] in k}
res={}
for n,d in cases.items():
    f=os.path.join(HERE,f"gate_{n}.cir"); open(f,"w").write(BASE.format(**d))
    out=subprocess.run(["ngspice","-b",f],capture_output=True,text=True,cwd=HERE).stdout
    r={}
    for m in re.finditer(r"^(\w+)\s*=\s*([-+0-9.eE]+)",out,re.M): r[m.group(1)]=float(m.group(2))
    if not r: r={"fehler":out[-600:]}
    res[n]=r
json.dump(res,open(os.path.join(HERE,"gate_ergebnisse.json" if len(sys.argv)<2 else "gate_teil.json"),"w"),indent=1)
for n,r in res.items():
    print(n); print("   "+"  ".join(f"{k}={v:.4g}" if isinstance(v,float) else f"{k}={v}" for k,v in r.items()))
