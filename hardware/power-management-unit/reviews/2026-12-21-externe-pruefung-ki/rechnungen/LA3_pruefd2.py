import sys; sys.dont_write_bytecode=True
import pcbnew as p
A='SCRATCH/pruefung/'
b=p.LoadBoard(A+'arbeit/kopie/LA3/kicad/HomeMy_PMU_RevA.kicad_pcb'); T=p.ToMM; b.BuildConnectivity(); c=b.GetConnectivity()
print('dünne Bahn noch da:',[1 for t in b.GetTracks() if t.GetNetname()=='BATT_N' and t.Type()!=p.PCB_VIA_T and t.GetLayer()==p.In1_Cu and 109.9<T(t.GetStart().x)<111.4 and 83.5<T(t.GetStart().y)<116.5])
def gruppe(ref,nr):
    st=[a for a in b.FindFootprintByReference(ref).Pads() if a.GetNumber()==nr]; ge={a.m_Uuid.AsString():a for a in st}
    while st:
        for y in c.GetConnectedItems(st.pop()):
            k=y.m_Uuid.AsString()
            if k not in ge: ge[k]=y; st.append(y)
    return ge
g=gruppe('D2','2'); j={a.m_Uuid.AsString() for f in ('J2',) for a in b.FindFootprintByReference(f).Pads()}
print('Gruppe von D2.2:',len(g),'Elemente; J2 dabei:',bool(j&set(g))); n=[a for f in b.GetFootprints() for a in f.Pads() if a.GetNetname()=='BATT_N']; print('BATT_N-Anschlüsse',len(n),'davon verbunden',sum(a.m_Uuid.AsString() in g for a in n))
for r,k in (('C501','2'),('D501','2'),('D502','2'),('C504','2'),('C502','2')): print(r,k,'mit J2 verbunden:',b.FindFootprintByReference(r).FindPadByNumber(k).m_Uuid.AsString() in g)
z=[z for z in b.Zones() if z.GetZoneName()=='LA3/D2_BATT_N'][0]; print('Fläche D2 auf In2 %.1f mm2'%(z.GetFilledPolysList(p.In2_Cu).Area()/1e12),'Teile',z.GetFilledPolysList(p.In2_Cu).OutlineCount())
al=p.LoadBoard(A+'paket/hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb'); f=lambda B,x:sum(1 for t in B.GetTracks() if t.Type()==p.PCB_VIA_T and T(t.GetDrillValue())==x); print('Vias 0,3/0,4 mm vorher',f(al,.3),f(al,.4),'nachher',f(b,.3),f(b,.4))
for B in (al,b):
    for n_ in ('SYS_BUS_P','BATT_N','V3V3'):
        print(n_,{B.GetLayerName(l):round(sum(z.GetFilledPolysList(l).Area() for z in B.Zones() if z.GetNetname()==n_ and l in z.GetLayerSet().Seq())/1e12) for l in (p.F_Cu,p.In1_Cu,p.In2_Cu,p.B_Cu)})
al.SetFileName('x'); p.ZONE_FILLER(al).Fill(al.Zones()); import os,shutil; d=A+'arbeit/kopie/LA3/nurfuellen'; shutil.copytree(A+'paket/hardware/power-management-unit/rev-a3-layout-280x260/kicad',d,dirs_exist_ok=True); os.chmod(d+'/HomeMy_PMU_RevA.kicad_pcb',0o644); p.SaveBoard(d+'/HomeMy_PMU_RevA.kicad_pcb',al)
