"""HomeMy-STEP einlesen: Baugruppe mit Namen, Lagen und Netzen. Schreibt teile.json und netz.npz."""
import json, sys, time
import numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_Label
from OCP.OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TopLoc import TopLoc_Location
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE
from OCP.BRep import BRep_Tool
from OCP.TopoDS import TopoDS
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

path, out = sys.argv[1], sys.argv[2]
t0 = time.time()
doc = TDocStd_Document(TCollection_ExtendedString("doc"))
reader = STEPCAFControl_Reader()
reader.SetNameMode(True)
assert reader.ReadFile(path) == 1
reader.Transfer(doc)
print('gelesen', round(time.time() - t0), 's', flush=True)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())

def name(label):
    attr = TDataStd_Name()
    if label.FindAttribute(TDataStd_Name.GetID_s(), attr):
        return attr.Get().ToExtString()
    return ''

parts, verts, faces, ids = [], [], [], []
nv = 0
def walk(label, loc, path):
    global nv
    if st.IsReference_s(label):
        ref = TDF_Label(); st.GetReferredShape_s(label, ref)
        loc = loc * st.GetLocation_s(label)
        walk(ref, loc, path + [name(label) or name(ref)])
        return
    if st.IsAssembly_s(label):
        comps = TDF_LabelSequence(); st.GetComponents_s(label, comps)
        for i in range(1, comps.Length() + 1):
            walk(comps.Value(i), loc, path)
        return
    shape = st.GetShape_s(label).Moved(loc)
    BRepMesh_IncrementalMesh(shape, 1.5, False, 0.5, True)
    box = Bnd_Box(); BRepBndLib.Add_s(shape, box)
    if box.IsVoid():
        return
    lo, hi = box.CornerMin(), box.CornerMax()
    b = [lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()]
    pid = len(parts)
    parts.append(dict(id=pid, name=path[-1] if path else name(label), pfad='/'.join(path), box=[round(v, 1) for v in b]))
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face(exp.Current())
        l = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, l)
        if tri is not None:
            tr = l.Transformation()
            pts = np.array([[*tri.Node(i).Transformed(tr).Coord()] for i in range(1, tri.NbNodes() + 1)])
            tris = np.array([[*tri.Triangle(i).Get()] for i in range(1, tri.NbTriangles() + 1)]) - 1
            verts.append(pts); faces.append(tris + nv); ids.append(np.full(len(tris), pid)); nv += len(pts)
        exp.Next()

roots = TDF_LabelSequence(); st.GetFreeShapes(roots)
for i in range(1, roots.Length() + 1):
    walk(roots.Value(i), TopLoc_Location(), [name(roots.Value(i))])
V = np.concatenate(verts); F = np.concatenate(faces); I = np.concatenate(ids)
np.savez_compressed(out + '/netz.npz', v=V.astype(np.float32), f=F.astype(np.int32), id=I.astype(np.int32))
json.dump(parts, open(out + '/teile.json', 'w'), indent=0, ensure_ascii=False)
print(len(parts), 'Teile', len(V), 'Punkte', len(F), 'Dreiecke', 'Gesamt', V.min(0).round(1), V.max(0).round(1), round(time.time() - t0), 's')
