"""Shared Y-up street kits for the Draco exporter and editable Blender library."""

import math
import sys

IRON = "343942"
BRASS = "bc9155"


class Model:
    def __init__(self):
        self.vertices, self.faces, self.colors = [], [], []

    def solid(self, bottom, top, color):
        n = len(bottom)
        base = len(self.vertices)
        self.vertices.extend(bottom + top)
        self.colors.extend([tuple(bytes.fromhex(color))] * (2 * n))
        for i in range(n):
            a, b = base + i, base + (i + 1) % n
            self.faces.extend([(a, a + n, b), (b, a + n, b + n)])
        for i in range(1, n - 1):
            self.faces.extend(
                [
                    (base, base + i, base + i + 1),
                    (base + n, base + n + i + 1, base + n + i),
                ]
            )

    def box(self, x, y, z, w, h, d, color, taper=1):
        def ring(height, k):
            return [
                (x + a * w * k / 2, height, z + b * d * k / 2)
                for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]

        self.solid(ring(y, 1), ring(y + h, taper), color)

    def round(self, y, h, r, color, taper=1):
        def ring(height, radius):
            return [
                (
                    radius * math.cos(a * math.pi / 4),
                    height,
                    radius * math.sin(a * math.pi / 4),
                )
                for a in range(8)
            ]

        self.solid(ring(y, r), ring(y + h, r * taper), color)


def transit_models():
    signal, parking, stop, shelter, metro, bollard = [Model() for _ in range(6)]
    signal.round(-0.1, 3.65, 0.065, IRON)
    signal.box(0, 2.46, 0.12, 0.44, 1.19, 0.26, "201f29")
    for i, color in enumerate(["152b2b", "30271f", "ff382b"]):
        light = Model()
        light.round(0, 0.07, 0.14, color)
        signal.faces.extend(
            tuple(j + len(signal.vertices) for j in face) for face in light.faces
        )
        signal.vertices.extend(
            (x, 2.7 + 0.35 * i - z, 0.25 + y) for x, y, z in light.vertices
        )
        signal.colors.extend(light.colors)
        signal.box(0, 2.86 + 0.35 * i, 0.34, 0.36, 0.035, 0.3, IRON)
    for sign in [parking, stop]:
        sign.round(-0.1, 3.03, 0.048, "777e84")
        sign.box(0, 2.12, 0, 0.78, 0.9, 0.085, "f2efdc")
        sign.box(0, 2.15, 0.046, 0.72, 0.84, 0.022, "1559a9")
    for x, y, w, h in [
        (-0.16, 2.27, 0.09, 0.6),
        (0, 2.79, 0.32, 0.08),
        (0, 2.52, 0.32, 0.08),
        (0.16, 2.56, 0.08, 0.23),
    ]:
        parking.box(x, y, 0.066, w, h, 0.02, "f6f5ef")
    stop.box(0, 2.4, 0.065, 0.56, 0.5, 0.02, "f2efdc")
    stop.box(0, 2.51, 0.08, 0.43, 0.21, 0.02, IRON)
    for x in [-0.14, 0.14]:
        stop.box(x, 2.47, 0.08, 0.08, 0.08, 0.03, IRON)
    for x in [-1.86, 1.86]:
        for z in [-0.64, 0.64]:
            shelter.box(x, -0.16, z, 0.09, 2.62, 0.09, IRON)
        shelter.box(x, 2.28, 0, 0.11, 0.13, 1.6, IRON)
    shelter.box(0, -0.19, 0, 4.18, 0.32, 1.86, "948f88")
    shelter.box(0, 2.4, 0, 4.1, 0.14, 1.8, "35576b")
    shelter.box(0, 2.32, 0.85, 4.05, 0.09, 0.065, "efb642")
    shelter.box(0, 0.28, -0.67, 3.72, 1.89, 0.045, "608394")
    shelter.box(0, 1.14, -0.62, 3.72, 0.08, 0.05, "d4bc7d")
    shelter.box(0, 0.47, -0.32, 2.65, 0.1, 0.44, "b6754a")
    for x in [-1, 1]:
        shelter.box(x, -0.1, -0.32, 0.09, 0.58, 0.31, IRON)
    shelter.box(1.45, 0.97, -0.59, 0.51, 1.03, 0.06, "f4e6c7")
    for i in range(5):
        shelter.box(1.45, 1.1 + 0.17 * i, -0.55, 0.39, 0.045, 0.02, "235184")
    for x in [-1.46, 1.46]:
        metro.box(x, -0.2, 0, 0.22, 1.12, 3.8, "79767b")
        metro.box(x, 0.92, 0, 0.24, 0.09, 3.86, "bdafa0")
        for z in [-1.76, 1.76]:
            metro.box(x, 1, z, 0.105, 1.67, 0.105, IRON)
        metro.box(x, 1.21, 0, 0.06, 0.07, 3.65, "b5c0b9")
    # Recessed stair treads darken toward the rear without cutting the base terrain.
    for i, shade in enumerate(
        [
            "968f83",
            "77756f",
            "636261",
            "504d51",
            "45424b",
            "383847",
            "2b2b37",
            "23232b",
            "191a26",
        ]
    ):
        z = 1.68 - i * 0.42
        metro.box(0, -0.12, z, 2.7, 0.48 - 0.025 * i, 0.42, shade)
        metro.box(
            0,
            0.36 - 0.025 * i,
            z + 0.17,
            2.7,
            0.012,
            0.06,
            "edbe49" if not i else shade,
        )
    metro.box(0, -0.12, -1.8, 2.86, 1.14, 0.16, "49484d")
    metro.box(0, 1.02, -1.8, 2.96, 0.1, 0.22, "beb2a0")
    metro.box(0, 2.54, 0, 0.24, 0.1, 2.7, "e3f6da")
    metro.box(0, 2.63, 0, 3.44, 0.19, 4.1, "23564e")
    metro.box(0, 2.82, 1.83, 1.28, 1.1, 0.16, "126c54")
    for i, row in enumerate(["10001", "11011", "10101", "10001", "10001"]):
        for j, c in enumerate(row):
            if c == "1":
                metro.box(
                    (j - 2) * 0.17, 3.63 - i * 0.17, 1.93, 0.175, 0.174, 0.05, "e3f6da"
                )
    bollard.round(-0.1, 0.92, 0.083, IRON)
    bollard.round(0.66, 0.095, 0.09, "e5d693")
    return dict(
        street_signal=signal,
        street_parking_sign=parking,
        street_stop=stop,
        street_shelter=shelter,
        street_metro=metro,
        street_bollard=bollard,
    )


def library():
    pole, bulb, arm, led, bench, bin_model = [Model() for _ in range(6)]
    pole.round(-0.12, 0.32, 0.26, IRON, 0.83)
    pole.round(0.2, 0.68, 0.18, IRON, 0.66)
    pole.round(0.88, 0.08, 0.15, BRASS)
    pole.round(0.96, 3.14, 0.093, IRON, 0.64)
    pole.round(4.1, 0.16, 0.1, BRASS, 2.3)
    bulb.box(0, 4.26, 0, 0.34, 0.54, 0.34, "ffdc92", 1.38)
    pole.box(0, 4.8, 0, 0.65, 0.28, 0.65, IRON, 0.18)
    pole.round(5.08, 0.16, 0.06, BRASS, 0.2)
    arm.round(-0.12, 8.7, 0.13, "707581", 0.54)
    arm.box(1.1, 8.45, 0, 2.3, 0.13, 0.13, IRON)
    arm.box(2.25, 8.33, 0, 1.15, 0.16, 0.48, IRON, 0.83)
    led.box(2.25, 8.24, 0, 1.04, 0.09, 0.42, "dcefff")
    for x in [-0.7, 0.7]:
        bench.box(x, -0.09, 0, 0.09, 0.54, 0.48, IRON)
        bench.box(x, 0.44, -0.24, 0.07, 0.51, 0.06, IRON)
    for i in range(4):
        bench.box(0, 0.44, i * 0.13 - 0.19, 1.85, 0.06, 0.115, "b96d40")
    for i in range(3):
        bench.box(0, 0.56 + i * 0.14, -0.18, 1.85, 0.115, 0.06, "9d5738")
    bin_model.round(-0.06, 0.82, 0.21, "37605e", 1.18)
    bin_model.round(0.76, 0.07, 0.27, IRON)
    bin_model.round(0.83, 0.01, 0.2, "181925")
    result = dict(
        street_pole=pole,
        street_lantern=bulb,
        street_arm=arm,
        street_led=led,
        street_bench=bench,
        street_bin=bin_model,
    )
    for i, paint in enumerate(["c3c9d2", "405776", "923d35", "ede5da", "383948"]):
        car = Model()
        car.box(0, 0.012, 0, 4.12, 0.01, 1.78, "25212e")
        car.box(2.18, 0.46, 0, 0.034, 0.18, 0.76, IRON)
        car.box(-2.18, 0.51, 0, 0.034, 0.12, 0.49, "dcded4")
        car.box(0, 0.23, 0, 4.24, 0.21, 1.72, IRON)
        car.box(0, 0.4, 0, 4.36, 0.48, 1.81, paint, 0.96)
        roof = 1.42 + 0.18 * (i % 2)
        car.box(-0.19, 0.88, 0, 2.98, roof - 0.88, 1.68, "344456", 0.72)
        car.box(-0.19, roof, 0, 2.18, 0.08, 1.25, paint, 0.94)
        car.box(-0.27, 0.88, 0, 0.12, roof - 0.88, 1.72, paint, 0.73)
        for side in [-1, 1]:
            car.box(2.13, 0.63, side * 0.61, 0.06, 0.16, 0.38, "ffedbe")
            car.box(-2.13, 0.63, side * 0.61, 0.06, 0.16, 0.39, "ed4039")
            for x in [-1.39, 1.39]:
                for radius, width, color in [
                    (0.32, 0.23, "20202a"),
                    (0.18, 0.25, "989da9"),
                ]:

                    def ring(z):
                        return [
                            (
                                x + radius * math.cos(a * math.pi / 5),
                                0.305 - radius * math.sin(a * math.pi / 5),
                                z,
                            )
                            for a in range(10)
                        ]

                    car.solid(
                        ring(side * 0.8 - width / 2),
                        ring(side * 0.8 + width / 2),
                        color,
                    )
        result[f"street_car_{i}"] = car
    result.update(transit_models())
    return result


if __name__ == "__main__":
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    for i, (name, model) in enumerate(library().items()):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x, -z, y) for x, y, z in model.vertices], [], model.faces)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location.x = (i - (i < 4 and i % 2)) * 5
        colors = mesh.color_attributes.new(
            name="Color", type="BYTE_COLOR", domain="POINT"
        )
        for item, rgb in zip(colors.data, model.colors):
            item.color_srgb = (*[c / 255 for c in rgb], 1)
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], compress=True)
