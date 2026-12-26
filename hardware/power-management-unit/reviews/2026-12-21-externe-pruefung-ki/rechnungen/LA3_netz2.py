import sys; sys.dont_write_bytecode=True
import pcbnew as p
b=p.LoadBoard(sys.argv[1]); T=p.ToMM; F=p.FromMM; q=lambda v:(round(T(v.x),2),round(T(v.y),2))
print('MOTION_BUS_P um U30')
for t in b.GetTracks():
    if t.GetNetname()=='MOTION_BUS_P' and any(205<T(v.x)<245 and 125<T(v.y)<185 for v in (t.GetStart(),t.GetEnd())): print(b.GetLayerName(t.GetLayer()) if t.Type()!=p.PCB_VIA_T else 'V',q(t.GetStart()),q(t.GetEnd()),t.GetParentGroup().GetName() if t.GetParentGroup() else None)
def feld(r):
    print('FELD',r)
    B=p.BOX2I(p.VECTOR2I(F(r[0]),F(r[1])),p.VECTOR2I(F(r[2]-r[0]),F(r[3]-r[1])))
    for f in b.GetFootprints():
        for a in f.Pads():
            if B.Intersects(a.GetBoundingBox()): print('  P',f.GetReference(),a.GetNumber(),a.GetNetname(),q(a.GetPosition()))
    for t in b.GetTracks():
        if B.Intersects(t.GetBoundingBox()): print('  ',b.GetLayerName(t.GetLayer()) if t.Type()!=p.PCB_VIA_T else 'V',t.GetNetname(),q(t.GetStart()),q(t.GetEnd()),T(t.GetWidth(p.F_Cu)) if t.Type()==p.PCB_VIA_T else T(t.GetWidth()))
for r in ((54,88.5,62,101),(78,89,83,99),(29.5,158,36.5,168),(89.5,158.5,97.5,169),(92,96,104,112),(180.3,91,185,101.6),(219,157,228,170)): feld(r)
for g in b.Groups(): print('Gruppe',g.GetName(),len(g.GetItems()))
