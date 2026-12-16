"""Offscreen-Renderings der Greifer-Baugruppe (VTK)."""
import sys
import cadquery as cq
import greifer_modell as g  # vor vtk importieren (sonst OCC-Vernetzung ~12x langsamer)
import vtk

RGB = {k: (c.toTuple()[0], c.toTuple()[1], c.toTuple()[2]) for k, c in g.COL.items()}


def polydata(shape, tol=0.3):
    import numpy as np
    from vtk.util import numpy_support as ns
    verts, tris = shape.tessellate(tol, 0.25)
    xyz = np.array([v.toTuple() for v in verts], dtype=np.float64).reshape(-1, 3)
    tri = np.asarray(tris, dtype=np.int64).reshape(-1, 3)
    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(xyz, deep=True))
    conn = np.hstack([np.full((len(tri), 1), 3, dtype=np.int64), tri]).ravel()
    cells = vtk.vtkCellArray()
    cells.SetCells(len(tri), ns.numpy_to_vtkIdTypeArray(conn, deep=True))
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.SetFeatureAngle(35)
    n.SplittingOn()
    n.Update()
    return n.GetOutput()


def edges_actor(pd):
    fe = vtk.vtkFeatureEdges()
    fe.SetInputData(pd)
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOn()
    fe.SetFeatureAngle(35)
    fe.ManifoldEdgesOff()
    fe.NonManifoldEdgesOff()
    fe.Update()
    m = vtk.vtkPolyDataMapper()
    m.SetInputData(fe.GetOutput())
    m.ScalarVisibilityOff()
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(0.15, 0.15, 0.18)
    a.GetProperty().SetLineWidth(1.2)
    return a


def render(parts, out, view="iso", size=(1400, 1100), cut_front=(), hide=(), zoom=1.0, focal=None):
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    cutter = g.box(-200, 200, -200, 0.0, -400, 400)
    for name, (shp, col) in parts.items():
        if any(name.startswith(h) for h in hide):
            continue
        if any(name.startswith(c) for c in cut_front):
            shp = shp.cut(cutter)
        val = shp.val()
        pd = polydata(val)
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(pd)
        a = vtk.vtkActor()
        a.SetMapper(m)
        p = a.GetProperty()
        p.SetColor(*RGB[col])
        p.SetAmbient(0.25)
        p.SetDiffuse(0.75)
        p.SetSpecular(0.15)
        ren.AddActor(a)
        ren.AddActor(edges_actor(pd))
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.AddRenderer(ren)
    win.SetSize(*size)
    cam = ren.GetActiveCamera()
    fx, fy, fz = focal if focal else (0, 0, 10)
    cam.SetFocalPoint(fx, fy, fz)
    if view == "front":
        cam.SetPosition(fx, fy - 1000, fz)
        cam.SetViewUp(0, 0, 1)
    elif view == "side":
        cam.SetPosition(fx + 1000, fy, fz)
        cam.SetViewUp(0, 0, 1)
    elif view == "iso":
        cam.SetPosition(fx + 520, fy - 760, fz + 380)
        cam.SetViewUp(0, 0, 1)
    elif view == "iso_low":
        cam.SetPosition(fx + 520, fy - 760, fz - 300)
        cam.SetViewUp(0, 0, 1)
    elif view == "top":
        cam.SetPosition(fx, fy, fz + 1000)
        cam.SetViewUp(0, 1, 0)
    ren.ResetCamera()
    cam.Zoom(zoom)
    light = vtk.vtkLight()
    light.SetPosition(300, -600, 800)
    light.SetFocalPoint(0, 0, 0)
    ren.AddLight(light)
    win.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(out)
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    print("wrote", out)


if __name__ == "__main__":
    outdir = sys.argv[1] if len(sys.argv) > 1 else "."
    for s, tag in ((0.0, "zu"), (g.TRAVEL / 2, "halb"), (g.TRAVEL, "auf")):
        parts = g.build_parts(s)
        render(parts, f"{outdir}/front_cut_{tag}.png", view="front",
               cut_front=("Grundkoerper", "Motorplatte", "Motorhaube", "M4x45_Zug"), zoom=1.15)
    parts = g.build_parts(g.TRAVEL / 2)
    render(parts, f"{outdir}/iso_halb.png", view="iso", zoom=1.1)
    render(parts, f"{outdir}/iso_low_halb.png", view="iso_low", zoom=1.1)
