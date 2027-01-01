"""Odd (east) side buildings along Velyka Vasylkivska and immediate side-street corners
(Dilova, Ivan Fedorov, Laboratorna, Predslavyska, Konovaltsia, Nimetska, Jerzy Giedroyc).
"""

from kit import PALETTE
from palats_ukraina_kit import C, dress, oriels, railed, shop_strip, stacks

ODD_PAINT = dict(
    blue_65="67b3c9",
    blue_89="5eb6d8",
    ice_91="94cdd9",
    butter_95="e5dc8e",
    pink_97="dfb0ab",
    cream_79="edd79e",
    ivory_81="e6e2d5",
    brick_67="b8a894",
    frieze_67="8e6353",
)
PALETTE.update({f"landmark_paint_pu_{k}": v for k, v in ODD_PAINT.items()})
C.update({k: f"landmark_paint_pu_{k}" for k in ODD_PAINT})

HOUSES = {
    # ---------------------------------------------------- Velyka Vasylkivska odd side (#63..#101)
    # #63: 3F brick Renaissance historicism with 3 flat risalits & arched windows
    143946834: dict(
        style="tenement",
        floors=3,
        wall="apricot",
        trim="white",
        low="sand",
        groups=(2, 3, 2, 3, 2),
        crowns=("arch", "pediment", "arch"),
        decor="courses pilasters quoins aprons corbels keystones",
        cornice=0.75,
        roof="tin",
        rise=1.8,
        balconies=[(2, (0, 1), "iron", 2.8), (7, (0, 1), "iron", 2.8)],
    ),
    # #65: 4F sky-blue neoclassical corner tenement at Dilova (from Wikimedia Commons)
    45776503: dict(
        style="tenement",
        floors=4,
        wall="blue_65",
        trim="white",
        low="blue_65",
        groups=[(3, 3, 0, 3, 3), (3, 0, 3, 3)],
        crowns=("pediment", "ledge", "flat"),
        decor="courses pilasters quoins corbels aprons",
        cornice=0.8,
        roof="tin",
        rise=2.0,
        balconies=[(3, (0, 1, 2), "iron", 3.0), (8, (0, 1), "iron", 3.0)],
    ),
    # #67/7: 7F tan-grey brick Stalinka with granite plinth, arched 2F & brown terracotta frieze (from Wikimedia Commons)
    45776515: dict(
        style="stalin",
        floors=7,
        wall="brick_67",
        trim="frieze_67",
        low="graphite",
        decor="courses quoins corbels",
        cornice=0.9,
        roof="tile",
        balconies=[(1, range(1, 5), "iron", 2.8), (5, range(1, 5), "glazed", 3.0), (-2, range(1, 5), "iron", 2.8)],
    ),
    # #69: late-1930s monumental Soviet neoclassical
    45776500: dict(
        style="stalin",
        floors=5,
        wall="stone",
        trim="cream",
        low="ash",
        low_height=4.8,
        pitch=3.55,
        window=(1.5, 1.95, 0.85),
        decor="rusticated courses pilasters quoins corbels keystones",
        cornice=1.0,
        roof="tin",
        rise=1.5,
        balconies=[(2, (1, 2), "iron", 3.2), (-3, (1, 2), "iron", 3.2)],
    ),
    # #71-B: 8F courtyard office/residential slab
    45776493: dict(style="soviet", floors=8, wall="panel", trim="white", low="ash", roof="flat"),
    # #71: 7F corner residential block at Ivan Fedorov
    45776519: dict(
        style="stalin",
        floors=7,
        wall="strawy",
        trim="pearl",
        low="ash",
        decor="courses corbels",
        cornice=0.75,
        roof="tin",
        balconies=[(1, range(1, 6), "glazed", 2.8), (4, range(1, 6), "iron", 2.8), (-2, range(1, 6), "glazed", 2.8)],
    ),
    # #79: 4F warm golden butter-cream ornate historic tenement (from Wikimedia Commons)
    45765232: dict(
        style="tenement",
        floors=4,
        wall="cream_79",
        trim="white",
        low="cream_79",
        crowns=("arch", "pediment", "flat"),
        decor="courses pilasters aprons corbels keystones",
        cornice=0.8,
        roof="tin",
        balconies=[(1, (1, 2), "iron", 2.6), (-2, (1, 2), "iron", 2.6)],
    ),
    # #81: 4F off-white ivory ornate historic tenement (from Wikimedia Commons)
    45765241: dict(
        style="tenement",
        floors=4,
        wall="ivory_81",
        trim="white",
        low="stone",
        crowns=("arch", "ledge", "flat"),
        decor="courses pilasters quoins corbels",
        cornice=0.75,
        roof="tin",
        balconies=[(2, (0, 1, 2), "glazed", 2.8), (-3, (0, 1), "iron", 2.8)],
    ),
    # #85-87: 9F Soviet ceramic-tiled residential slab
    45765237: dict(
        style="soviet",
        floors=9,
        wall="cream_ceramic",
        trim="pearl",
        low="ash",
        low_height=4.2,
        roof="flat",
        balconies=[(i, range(8), "glazed", 3.0) for i in (1, 4, 7, 10, 13, 16)],
    ),
    # #91: 3F pale ice-blue historic house matching #89 next door (from Wikimedia Commons)
    46915479: dict(
        style="tenement",
        floors=3,
        wall="ice_91",
        trim="white",
        low="ice_91",
        crowns=("arch", "flat"),
        decor="rusticated courses pilasters quoins corbels",
        cornice=0.65,
        roof="tin",
    ),
    # #93: 2F low brick yard/office house
    46915472: dict(style="yard", floors=2, wall="buffbrick", trim="white", roof="tin"),
    # #95: 3F pale butter-yellow historic tenement (from Wikimedia Commons)
    99028999: dict(
        style="tenement",
        floors=3,
        wall="butter_95",
        trim="white",
        low="cream",
        crowns=("pediment", "flat"),
        decor="courses pilasters corbels keystones",
        cornice=0.65,
        roof="tin",
        balconies=[(1, (1,), "glazed", 2.8)],
    ),
    # #97: 6F pastel salmon-pink Art Nouveau tenement (from Wikimedia Commons)
    46915486: dict(
        style="tenement",
        floors=6,
        wall="pink_97",
        trim="white",
        low="wine",
        decor="courses pilasters aprons corbels",
        cornice=0.7,
        roof="tin",
        balconies=[(1, (1, 2, 3, 4), "glazed", 2.8), (-2, (1, 2, 3, 4), "glazed", 2.8)],
    ),
    # #101: 9F corner block at Konovaltsia
    1234148068: dict(
        style="soviet",
        floors=9,
        wall="cream_ceramic",
        trim="pearl",
        low="ash",
        low_height=4.4,
        roof="flat",
        balconies=[(i, range(8), "glazed", 3.0) for i in (1, 4, 7, 10)],
    ),
    # ---------------------------------------------------- Side-street corners: Dilova
    147541994: dict(style="office", floors=4, wall="cream", trim="white", low="ash", roof="flat"),
    147541972: dict(style="glass", floors=6, wall="glass_blue", trim="steel", low="graphite", roof="flat"),
    147542318: dict(style="office", floors=2, wall="stone", trim="white", roof="flat"),
    45776509: dict(style="office", floors=5, wall="panel", trim="white", roof="flat"),
    45776505: dict(style="stalin", floors=7, wall="buffbrick", trim="cream", decor="courses corbels", roof="tin"),
    # ---------------------------------------------------- Side-street corners: Ivan Fedorov
    161189359: dict(style="office", floors=6, wall="stone", trim="white", low="graphite", roof="flat"),
    321126378: dict(style="tenement", floors=4, wall="peach", trim="cream", decor="courses pilasters corbels", roof="tin"),
    # ---------------------------------------------------- Side-street corners: Predslavyska / KNLU / Laboratorna / Konovaltsia
    173985823: dict(style="yard", floors=3, wall="stone", trim="white", roof="tin"),
    58156366: dict(style="yard", floors=3, wall="cream", trim="white", roof="tin"),
    173985831: dict(
        style="stalin",
        floors=3,
        wall="cream",
        trim="white",
        low="stone",
        decor="courses pilasters corbels",
        cornice=0.75,
        roof="tin",
    ),
    46915470: dict(style="soviet", floors=9, wall="slab", trim="pearl", roof="flat"),
    46915485: dict(style="soviet", floors=9, wall="panel", trim="white", roof="flat"),
    46915478: dict(style="shed", floors=1, wall="buffbrick", trim="ash"),
    46915481: dict(style="tenement", floors=4, wall="cream", trim="white", decor="courses pilasters corbels", roof="tin"),
    46915484: dict(style="office", floors=9, wall="panel", trim="white", roof="flat"),
    98873312: dict(style="stalin", floors=5, wall="buffbrick", trim="cream", decor="courses", roof="tin"),
    46915477: dict(style="soviet", floors=9, wall="slab", trim="pearl", roof="flat"),
    46915480: dict(style="soviet", floors=9, wall="panel", trim="white", roof="flat"),
    46915475: dict(style="stalin", floors=6, wall="stone", trim="cream", decor="courses corbels", roof="tin"),
    78305964: dict(style="stalin", floors=3, wall="cream", trim="white", low="stone", decor="courses pilasters", roof="tin"),
    # ---------------------------------------------------- South side-street corners (Nimetska / Jerzy Giedroyc)
    45489947: dict(style="stalin", floors=5, wall="buffbrick", trim="cream", decor="courses", roof="tin"),
    45489945: dict(style="soviet", floors=9, wall="slab", trim="pearl", roof="flat"),
    45489940: dict(style="stalin", floors=5, wall="stone", trim="cream", decor="courses", roof="tin"),
    45489937: dict(style="office", floors=5, wall="panel", trim="white", roof="flat"),
}

MODELED = {
    # #89: Smirnov Neo-Renaissance tenement (4F sky-blue & crisp white, central arched bay, iron balconies — from Wikimedia Commons)
    185947816: dress(
        185947816,
        railed([(0.2, 2.8, (1, 2)), (0.8, 2.8, (1, 2))]),
        style="tenement",
        floors=4,
        wall="blue_89",
        trim="white",
        low="blue_89",
        groups=(2, 0, 2),
        crowns=("arch", "pediment", "ledge"),
        decor="courses pilasters quoins aprons corbels keystones",
        cornice=0.85,
        crests=[(0.5, 2.2, "arc")],
        roof="tin",
        rise=1.8,
    ),
}
