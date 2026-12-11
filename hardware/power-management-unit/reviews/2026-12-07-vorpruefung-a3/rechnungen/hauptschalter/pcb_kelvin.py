#!/usr/bin/python3
"""Liest die KOPIE der A2-Leiterplatte (nur lesend) und gibt Lage und Leitungslaengen der
Kelvin-Netze, der I2C-Leitungen und einiger Bauteile der Hauptschalter-Baugruppe aus.
Aufruf: /usr/bin/python3 pcb_kelvin.py   (schreibt ergebnisse/pcb_kelvin.json)"""
import pcbnew, json, os, math, collections
here=os.path.dirname(os.path.abspath(__file__))
b=pcbnew.LoadBoard(os.path.join(here,'pcb_kopie','HomeMy_PMU_RevA.kicad_pcb'))
mm=lambda v: round(pcbnew.ToMM(v),3)
res={}
refs=['U1','U11','RSH1','R21','R23','R223','R224','R225','C4','C5','C6','C7','C3','R25','R26','R27','R28','R22','R64','D1','D2','NT9','U10','Q1','Q2','Q3','Q4','Q5','Q6','C1','C2','C241','C8','C21','C26','R29','R216','U25','J23','R226','R227']
pos={}
for fp in b.GetFootprints():
    r=fp.GetReference()
    if r in refs:
        p=fp.GetPosition(); pos[r]=(mm(p.x),mm(p.y),fp.GetLayerName())
res['positionen_mm']=pos
def netinfo(name):
    segs=[];vias=0;length=0;bylayer=collections.Counter();widths=collections.Counter()
    for t in b.GetTracks():
        if t.GetNetname()!=name: continue
        if t.GetClass()=='PCB_VIA': vias+=1; continue
        l=pcbnew.ToMM(t.GetLength()); length+=l; bylayer[t.GetLayerName()]+=l; widths[mm(t.GetWidth())]+=l
        s=t.GetStart(); e=t.GetEnd(); segs.append(((mm(s.x),mm(s.y)),(mm(e.x),mm(e.y)),t.GetLayerName(),mm(t.GetWidth())))
    pads=[]
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname()==name:
                p=pad.GetPosition(); pads.append((fp.GetReference(),pad.GetNumber(),mm(p.x),mm(p.y)))
    return dict(laenge_mm=round(length,1),vias=vias,je_lage={k:round(v,1) for k,v in bylayer.items()},breiten={str(k):round(v,1) for k,v in widths.items()},pads=pads,segs=segs)
for n in ['MAIN_KELVIN_P','MAIN_KELVIN_N','MAIN_CS_P','MAIN_ISCP','INA_IN_P','INA_IN_N','I2C_SDA','I2C_SCL','MAIN_UVLO','MAIN_OV','AON_WAKE_EN','MAIN_FAULT_N','MAIN_HGATE','MAIN_DGATE']:
    res[n]=netinfo(n)
os.makedirs(os.path.join(here,'ergebnisse'),exist_ok=True)
json.dump(res,open(os.path.join(here,'ergebnisse','pcb_kelvin.json'),'w'),indent=1)
for k,v in pos.items(): print(k,v)
for n in res:
    if n=='positionen_mm': continue
    v=res[n]; print(n,v['laenge_mm'],'mm vias',v['vias'],v['je_lage'],v['breiten']); print('   pads',v['pads'])
