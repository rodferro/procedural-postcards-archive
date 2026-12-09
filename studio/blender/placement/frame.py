"""Screen <-> world conversion for a level pinhole camera with vertical lens shift (pure Python).

Composition is easiest to author in screen terms ("a tree at 5% from the left, its top at 66% of the height"), while
generators work in metres. Screen x and y run 0..1 from the bottom-left; `distance` is depth along the view axis."""


class Frame:
    def __init__(self, cam):
        self.cam = cam
        self.pos = cam["position"]
        self.k = cam["sensor_mm"] / cam["lens_mm"]            # frame width / depth
        self.aspect = cam["resolution_aspect"]
        self.kh = self.k / self.aspect                           # frame height / depth
        self.h0 = cam["horizon_from_bottom"]

    @property
    def shift_y(self):
        return (0.5 - self.h0) / self.aspect

    def x(self, sx, D):
        return self.pos[0] + (sx - 0.5) * self.k * D

    def z(self, sy, D):
        return self.pos[2] + (sy - self.h0) * self.kh * D

    def sx(self, x, D):
        return 0.5 + (x - self.pos[0]) / (self.k * D)

    def sy(self, z, D):
        return self.h0 + (z - self.pos[2]) / (self.kh * D)
