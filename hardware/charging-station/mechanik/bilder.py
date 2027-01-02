"""Bilder der Station und des Kontaktfelds aus teile.py.   python3 bilder.py   (braucht cadquery mit VTK)"""
import os

import vtk
from teile import HIER, MITTE_Y, OBEN_Z, STIFT_Y, UNTEN_Z, bauen, kontakt, prisma, schale


def flaechen(t, farbe, durchsichtig=1.0):
    punkte, dreiecke = t.val().tessellate(0.1, 0.2)
    p, c = vtk.vtkPoints(), vtk.vtkCellArray()
    for v in punkte:
        p.InsertNextPoint(v.x, v.y, v.z)
    for d in dreiecke:
        c.InsertNextCell(3, d)
    netz = vtk.vtkPolyData()
    netz.SetPoints(p)
    netz.SetPolys(c)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(netz)
    n.SetFeatureAngle(25)
    n.SplittingOn()
    k = vtk.vtkFeatureEdges()
    k.SetInputConnection(n.GetOutputPort())
    k.SetFeatureAngle(25)
    k.ColoringOff()
    teile = []
    for quelle, f, kante in ((n, farbe, False), (k, (0.12, 0.12, 0.14), True)):
        m = vtk.vtkPolyDataMapper()
        m.SetInputConnection(quelle.GetOutputPort())
        m.ScalarVisibilityOff()
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*f)
        a.GetProperty().SetOpacity(durchsichtig)
        if kante:
            a.GetProperty().SetLineWidth(1.6)
            a.GetProperty().LightingOff()
        else:
            a.GetProperty().SetAmbient(0.35)
            a.GetProperty().SetDiffuse(0.7)
        teile.append(a)
    return teile


def bild(datei, koerper, von, auf, breit=1600, hoch=1000, winkel=24):
    f = vtk.vtkRenderWindow()
    f.SetOffScreenRendering(1)
    f.SetMultiSamples(8)
    f.SetSize(breit, hoch)
    r = vtk.vtkRenderer()
    r.SetBackground(1, 1, 1)
    f.AddRenderer(r)
    for t, farbe, durch in koerper:
        for a in flaechen(t, farbe, durch):
            r.AddActor(a)
    k = r.GetActiveCamera()
    k.SetPosition(*von)
    k.SetFocalPoint(*auf)
    k.SetViewUp(0, 0, 1)
    k.SetViewAngle(winkel)
    licht = vtk.vtkLightKit()
    licht.SetKeyLightIntensity(0.9)
    licht.AddLightsToRenderer(r)
    r.ResetCameraClippingRange()
    f.Render()
    b = vtk.vtkWindowToImageFilter()
    b.SetInput(f)
    b.ReadFrontBufferOff()
    p = vtk.vtkPNGWriter()
    p.SetFileName(os.path.join(HIER, datei))
    p.SetInputConnection(b.GetOutputPort())
    p.Write()


if __name__ == '__main__':
    station, roboter = bauen()
    a = lambda *ohne: [(t, f, 1.0) for n, (t, f) in station.items() if not n.startswith(ohne)]
    bild('station.png', a('platz', 'netzteil', 'platine'), (900, 620, 620), (-50, 0, 108), winkel=16)
    bild('innen.png', a('rueckwand'), (-1000, 420, 560), (-50, 0, 105), winkel=17)
    # Angedockt, von der Seite gesehen und in der Mitte eines Kontaktfelds aufgeschnitten
    halb = lambda t: t.intersect(prisma([(-300, -400), (300, -400), (300, 83), (-300, 83)], -10, 400))
    schnitt = []
    for n, (t, f) in station.items():
        if n.startswith('schlitten_r'):
            t = t.translate((-12.5, 0, 0))                          # so weit weicht er zurück, den Rest geben die Kontakte nach
        if not n.startswith(('platz', 'netzteil', 'gehaeuse_rechts', 'schlitten_b', 'kontakt', 'fuehrung_rechts')):
            u = halb(t)
            if u.vals() and u.val().Volume() > 1:
                schnitt.append((u, f, 1.0))
    for z in (UNTEN_Z, OBEN_Z):
        oben = z == OBEN_Z
        schnitt.append((halb(kontakt(MITTE_Y + STIFT_Y, z, 2.0 * oben, 3.5 - 2.0 * oben).translate((-12.5, 0, 0))), (0.85, 0.68, 0.25), 1.0))
    schnitt += [(halb(t), f, 1.0) for n, (t, f) in roboter.items() if 'links' in n] + [(halb(schale()), (0.55, 0.70, 0.85), 1.0)]
    bild('angedockt.png', schnitt, (-60, 900, 150), (-35, 0, 100), winkel=17)
    auseinander = []
    for n, (t, f) in roboter.items():
        if 'links' in n:
            auseinander.append((t.translate(({'feld': 0, 'haube': 60, 'streifen': -35}[n.split('_')[0]], 0, 0)), f, 1.0))
    auseinander.append((schale().translate((28, 0, 0)), (0.55, 0.70, 0.85), 1.0))
    bild('kontaktfeld.png', auseinander, (-420, -230, 260), (18, 75, 88), winkel=17)
