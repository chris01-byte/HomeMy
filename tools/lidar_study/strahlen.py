"""Strahlen gegen Netze: Open3D RaycastingScene."""
import numpy as np
import open3d as o3d


class Szene:
    def __init__(self, meshes):
        self.scene = o3d.t.geometry.RaycastingScene()
        self.names = []
        for name, m in meshes:
            t = o3d.t.geometry.TriangleMesh()
            t.vertex.positions = o3d.core.Tensor(np.asarray(m.vertices, np.float32))
            t.triangle.indices = o3d.core.Tensor(np.asarray(m.faces, np.int32))
            self.scene.add_triangles(t)
            self.names.append(name)

    def cast(self, origins, dirs):
        """Abstand bis zum ersten Treffer (inf: frei) und welches Netz."""
        o = np.broadcast_to(np.asarray(origins, np.float32), np.shape(dirs))
        rays = o3d.core.Tensor(np.hstack([o, np.asarray(dirs, np.float32)]).astype(np.float32))
        ans = self.scene.cast_rays(rays)
        return ans['t_hit'].numpy(), ans['geometry_ids'].numpy()


class Zwei:
    """Fester Roboter plus wechselnde Umgebung: zwei Suchbäume, der nähere Treffer zählt."""

    def __init__(self, robot, env):
        self.a = robot if isinstance(robot, Szene) else Szene(robot)
        self.b = Szene(env)
        self.names = self.a.names + self.b.names

    def cast(self, origins, dirs):
        ta, ga = self.a.cast(origins, dirs)
        tb, gb = self.b.cast(origins, dirs)
        use_b = tb < ta
        t = np.where(use_b, tb, ta)
        g = np.where(use_b, gb.astype(np.int64) + len(self.a.names), ga.astype(np.int64))
        g = np.where(np.isfinite(t), g, -1)
        return t, g
