import sys,pcbnew as p
b=p.LoadBoard(sys.argv[1])
for s in sys.argv[2:]:
    n,x,y=s.split(','); v=p.VECTOR2I(p.FromMM(float(x)),p.FromMM(float(y)))
    print(s,[(b.GetLayerName(l),z.GetZoneName()) for z in b.Zones() if z.GetNetname()==n and not z.GetIsRuleArea() for l in z.GetLayerSet().Seq() if z.GetFilledPolysList(l).Contains(v)])
print([ (z.GetNetname(),b.GetLayerName(l),[round(p.ToMM(q),1) for q in (z.GetBoundingBox().GetLeft(),z.GetBoundingBox().GetTop(),z.GetBoundingBox().GetRight(),z.GetBoundingBox().GetBottom())]) for z in b.Zones() if z.GetNetname()=='MOTION_BUS_P' for l in z.GetLayerSet().Seq()])
