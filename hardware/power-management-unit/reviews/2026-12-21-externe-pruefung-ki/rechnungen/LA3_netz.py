import sys; sys.dont_write_bytecode=True
import pcbnew as p
b=p.LoadBoard(sys.argv[1]); T=p.ToMM; q=lambda v:(round(T(v.x),2),round(T(v.y),2))
def netz(n,r=None):
    print('##',n)
    for t in b.GetTracks():
        if t.GetNetname()==n and (not r or (r[0]<T(t.GetPosition().x)<r[2] and r[1]<T(t.GetPosition().y)<r[3])):
            print('  V' if t.Type()==p.PCB_VIA_T else '  '+b.GetLayerName(t.GetLayer()),q(t.GetStart()),q(t.GetEnd()) if t.Type()!=p.PCB_VIA_T else '',T(t.GetWidth(p.F_Cu)) if t.Type()==p.PCB_VIA_T else T(t.GetWidth()))
netz('BATT_SENSED_P',(60,80,90,115)); netz('MOTION_KELVIN_N'); netz('MOTION_KELVIN_P'); netz('MOTION_BUS_P',(205,150,235,180)); netz('CHOP_10V',(205,150,235,180)); netz('CHOP_GND',(214,155,228,178)); netz('MOTION_COMMON',(168,80,190,110))
def fp(r):
    f=b.FindFootprintByReference(r); print(r,f.GetFPIDAsString(),q(f.GetPosition()),f.GetOrientationDegrees(),[(a.GetNumber(),a.GetNetname(),q(a.GetPosition()),round(T(a.GetSize().x),2),round(T(a.GetSize().y),2),a.GetAttribute(),T(a.GetDrillSize().x)) for a in f.Pads()])
for r in ('D2','C312','C408','C300','D405','R418','C400','TP6','D64'): fp(r)
