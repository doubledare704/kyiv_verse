"""Levels of the hillside below Khreshchatyk 25, shared by druzhba_ground.py (terrain) and khreshchatyk_central.py (model).

Plan coordinates are those of the facade of number 25: u along the house to the south, w towards the street. Metres.
Plan positions are mapped in OpenStreetMap. Levels are read from street photographs, the tiles hold no survey finer than 20 m.
"""

import math

FACADE = (-154.8, 24.5), (-167.0, 79.5)
AXIS = 28.15  # of the cinema door and of both stairs
ROAD, KERB, YARD = 72.6, 72.75, 82.0  # drive between the podiums, its footway, forecourt of the cinema
RISE = 0.18
SQUARE_LIFT = 0.17  # paving over the terrain, FLAT in khreshchatyk.py

# Lower stair: a flight from the footway to a landing, then two along the wall to either side.
PARAPET = 42.0
HALF = 7.85
LANDING = (49.6, 53.5)
LAND = KERB - 22 * RISE
# Upper stair: a wide flight, a landing, a narrow flight, then two around the curved wall.
WIDE, NARROW = (28.4, 32.9, 5.6), (22.9, 26.5, 4.0)  # w of the top and of the foot, half width
SPLIT = YARD - 29 * RISE  # foot of the curved wall
STEPS = 24
MIDDLE = ROAD + (SPLIT - ROAD) * 13 / STEPS
HUB = 7.5  # w of the center of the curved wall
WALL, OUTER = 12.2, 16.0  # radii of the flights around it
ARC = ((17, 39, 15), (58, 79, 14))  # degrees from the axis, steps
# Drive behind number 27, down to the yard at the arch of 27-A: u and level of the asphalt.
FALL = (62, ROAD), (74, 71.0), (97, 66.9), (120, 63.3), (140, 60.7), (150, 59.9)
ARCH = 153.5  # u of the gate across its end
YARD_27 = 60.1, 58.1  # yard below the retaining wall: behind the podium, at the arch
# Houses uphill of it: u range, w of the front, level.
GARAGE = 86.0, 99.2, 25.5, 68.2
STATION = 99.2, 116.2, 29.1, 71.9  # transformers, level of the roof
LEDGE = 120.0, 30.6  # paved ledge in front of the transformers: its end and its edge
DECK = 136.0, 20.0, 73.4  # terrace of the apartment house 27-B: its end, its edge, its level
HUT = 120.4, 132.4, 28.0, 63.0
GARDEN = 134.0, 137.2, 33.2, 30.8, 7  # steps beside the hut: u range, w of the foot and of the top, count
POLICE = 142.5, 60.1  # yard of the police house
LAMPS = -3.8, 9.6, AXIS - HALF - 0.8, AXIS + HALF + 0.8, 46.6, 56.4  # on the parapet


def clamp(t):
    return min(1.0, max(0.0, t))


def square(u):
    """Terrain under the paving between numbers 23 and 27, which follows the fall of Khreshchatyk."""
    return 64.0 - 5.1 * clamp((u + 5) / 72)


def foot(side):
    """u where the lower flight on this side reaches the square."""
    u = edge = AXIS + side * HALF
    for _ in range(20):
        u = edge + side * 0.37 * (LAND - square(u) - SQUARE_LIFT) / RISE
    return u


FEET = foot(-1), foot(1)


def flight(u):
    """Lower flights, the landing between them and the square beyond."""
    if abs(u - AXIS) <= HALF:
        return LAND
    side = -1 if u < AXIS else 1
    end = FEET[side > 0]
    low = square(end) + SQUARE_LIFT
    t = (u - AXIS - side * HALF) / (end - AXIS - side * HALF)
    return LAND + (low - LAND) * t if t < 1 else square(u) + SQUARE_LIFT


def descent(w):
    """Flight from the footway to the landing."""
    return KERB + (LAND - KERB) * clamp((w - PARAPET) / (LANDING[0] - PARAPET))


def climb(w):
    """Both straight flights from the drive to the curved wall."""
    if w > WIDE[0]:
        return ROAD + (MIDDLE - ROAD) * clamp((WIDE[1] - w) / (WIDE[1] - WIDE[0]))
    return MIDDLE + (SPLIT - MIDDLE) * clamp((NARROW[1] - w) / (NARROW[1] - NARROW[0]))


def spiral(angle):
    """Flights around the curved wall, by degrees from the axis."""
    y = SPLIT
    for a, b, n in ARC:
        y += n * RISE * clamp((abs(angle) - a) / (b - a))
    return y


def around(radius, angle):
    a = math.radians(angle)
    return AXIS + radius * math.sin(a), HUB + radius * math.cos(a)


def bank(u, w):
    """Lawn between the drive and the lower flights, held by the parapet wall above it."""
    low = flight(u)
    high = min(ROAD - 0.7, low + min(6.0, 2.5 + max(0.0, min(u + 5, 67 - u)) * 0.35))
    return low + (high - low) * clamp((LANDING[0] - w) / (LANDING[0] - PARAPET)) - 0.1


def lane(u):
    """Asphalt of the drive."""
    for (a, y0), (b, y1) in zip(FALL, FALL[1:]):
        if u < b:
            return y0 + (y1 - y0) * clamp((u - a) / (b - a))
    return FALL[-1][1]


def ledge(u):
    return 66.7 - 0.09 * (u - STATION[0])


def yard_27(u, w):
    """Yard of 27-A, and the turn from the drive to the arch."""
    high, low = YARD_27
    y = low + (high - low) * clamp((138 - u) / 14)
    return y + (lane(u) - y) * clamp((57 - w) / 12) * clamp((u - 139) / 5.5)


def garden(w):
    """Steps beside the hut."""
    u = (GARDEN[0] + GARDEN[1]) / 2
    return lane(u) + GARDEN[4] * RISE * clamp((GARDEN[2] - w) / (GARDEN[2] - GARDEN[3]))


def plan(u, w):
    (x0, z0), (x1, z1) = FACADE
    n = math.dist(*FACADE)
    a, b = (x1 - x0) / n, (z1 - z0) / n
    return x0 + a * u - b * w, z0 + b * u + a * w


def local(x, z):
    (x0, z0), (x1, z1) = FACADE
    n = math.dist(*FACADE)
    a, b = (x1 - x0) / n, (z1 - z0) / n
    return (x - x0) * a + (z - z0) * b, (z - z0) * a - (x - x0) * b
