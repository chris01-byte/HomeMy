import sys; sys.dont_write_bytecode=True
import pcbnew as p
b=p.LoadBoard(sys.argv[1]); F=p.FromMM; T=p.ToMM
R={'Elko':(86,86,122,114),'U3kl':(30,158,46,172),'U4kl':(80,158,96,172),'U2':(168,88,192,108),'U1':(62,86,86,112),'U30':(214,158,228,174)}
for n in sys.argv[2].split(','):
    r=R[n]; bx=p.BOX2I(p.VECTOR2I(F(r[0]),F(r[1])),p.VECTOR2I(F(r[2]-r[0]),F(r[3]-r[1]))); print('##',n)
    for t in b.GetTracks():
        if bx.Intersects(t.GetBoundingBox()) :
            if t.Type()==p.PCB_VIA_T: print('V',t.GetNetname(),round(T(t.GetPosition().x),2),round(T(t.GetPosition().y),2),T(t.GetWidth(p.F_Cu)),T(t.GetDrillValue()))
            elif t.GetLayer() in (p.F_Cu,p.B_Cu) or n=='Elko': print('T',b.GetLayerName(t.GetLayer()),t.GetNetname(),*[round(T(q),2) for q in (t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y)],T(t.GetWidth()))
    for z in b.Zones():
        if z.GetIsRuleArea(): continue
        for l in z.GetLayerSet().Seq():
            f=z.GetFilledPolysList(l) if z.HasFilledPolysForLayer(l) else None
            if f and f.Collide(bx.GetCenter(),max(bx.GetWidth(),bx.GetHeight())//2):
                bb=z.Outline().BBox(); print('Z',b.GetLayerName(l),z.GetNetname(),'prio',z.GetAssignedPriority(),'min',T(z.GetMinThickness()),'abst',T(z.GetLocalClearance() or 0),'Umriss-BB',[round(T(q),1) for q in (bb.GetLeft(),bb.GetTop(),bb.GetRight(),bb.GetBottom())],'Pkt',z.Outline().TotalVertices(),z.GetZoneName(),z.GetPadConnection())
