"""Einfacher Strahlverfolgungs-Renderer mit Open3D: Netze mit Farben, Kamera, PNG."""
import numpy as np
import open3d as o3d
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def render(meshes, eye, target, path, size=(900, 1100), fov=30.0, up=(0, 0, 1), bg=(1, 1, 1), extra=None):
    """meshes: list of (trimesh, rgb). Writes an image, returns the array."""
    scene = o3d.t.geometry.RaycastingScene()
    colours = []
    for m, rgb in meshes:
        t = o3d.t.geometry.TriangleMesh()
        t.vertex.positions = o3d.core.Tensor(np.asarray(m.vertices, np.float32))
        t.triangle.indices = o3d.core.Tensor(np.asarray(m.faces, np.int32))
        scene.add_triangles(t)
        colours.append(rgb)
    w, h = size
    rays = o3d.t.geometry.RaycastingScene.create_rays_pinhole(fov_deg=fov, center=list(target), eye=list(eye),
                                                             up=list(up), width_px=w, height_px=h)
    ans = scene.cast_rays(rays)
    hit = np.isfinite(ans['t_hit'].numpy())
    n = ans['primitive_normals'].numpy()
    gid = ans['geometry_ids'].numpy()
    d = rays.numpy()[..., 3:]
    d = d / np.linalg.norm(d, axis=-1, keepdims=True)
    light = np.array([0.4, 0.3, 0.85]); light /= np.linalg.norm(light)
    lam = np.abs((n * light).sum(-1)) * 0.55 + np.abs((n * d).sum(-1)) * 0.35 + 0.15
    img = np.ones((h, w, 3)) * np.array(bg)
    cols = np.array(colours)
    g = np.clip(gid, 0, len(colours) - 1)
    img[hit] = np.clip(cols[g[hit]] * lam[hit, None], 0, 1)
    if extra is not None:
        extra(img, rays, ans)
    img = img[::-1, ::-1]    # Open3D: Zeilen von unten, Spalten von rechts
    plt.imsave(path, img)
    return img
