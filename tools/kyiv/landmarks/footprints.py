"""Extract the replaced buildings' footprints from the cached OSM file.

python footprints.py ~/Desktop/kyiv_map/blosm_cache/osm/kyiv.osm footprints.json
Coordinates are game metres (x east, z south) through the shared projection.
"""

import json
from pathlib import Path
import sys

import osmium as osm
import shapely as sh

sys.path.insert(0, str(Path(__file__).parents[1]))
from extract import factory, projected

# Everything listed here is removed from the generic center meshes by exclude.py.
REPLACED = {
    "gulliver": "272607734 153776629 153776632 272607735 300347477 300347479 300356986 300356987",
    "parus": "23648473 300328720 300328721 300328722 300328723 691393298",
    "hotel_ukraine": "30643028 548105346 870674213 1030908503",
    "trade_unions": "260794544 661509373 661509374 661509375",
    "post_office": "173607149 495706090 498836078 1032688849",
    "conservatory": "31823030 1030908462",
    "maidan_north": "30643032 498836077 38922497 498836076 36917678 36917679 36917680 36889095 36889094 114586730",
    # 1420181699 is an underground restaurant that Blosm extruded above the square.
    "maidan_square": "171599273 171599275 402645305 402645306 402645307 402645308 402645310 402645311 "
    "402645312 402645313 402645314 402645315 402645316 402645317 402645318 402645319 402645320 "
    "402645321 402645322 402645323 402645324 402645326 402645327 402645328 101164909 171509715 "
    "13799020 402895409 667916635 667916665 11662765 1420181699 667916640 171501735",
    # European Square to Bessarabska, in walking order. 9462952 and 9932884 are Arena City.
    "khreshchatyk": "27830362 186773487 186773489 46974596 62805181 1026191361 512140077 260794542 260794543 260794534 "
    "260794538 260794539 27830543 32663684 147322969 47172525 114573038 114572891 36864982 1565121512 114572693 "
    "36864975 178304518 178304524 372694 27830597 1025935667 35155240 30601064 147323153 114571672 71517792 "
    "12772181 114572211 71517794 114571981 301096963 114572115 147323143 147323159 147323150 32036760 32036692 "
    "152028455 43100998 9462952 9932884 9462953 1354917764 661142091 "
    # Velyka Vasylkivska down to the metro: even side, odd side, then the square.
    "43101000 43100999 43101001 43100994 43100996 1338350287 398375719 45593456 35481427 30997914 30997895 30998074 "
    "114514746 45593459 45593458 43100997 45593454 45592385 45592387 148314198 45593440 45593444 "
    # Baseina from Bessarabska Square to Gulliver: odd side, a tower behind it, then the even side.
    "43101637 43101636 43101644 32036744 233152901 233152903 233152904 233152906 233152907 48522456 48522453 48522454 "
    "48522452 48522458 48522455 45782792 153774224 9462949 140024255 199182179 140024253 300361282 300361278 47172491",
}
# Mapped ground surfaces that the modeled square follows; paving keeps its lawn holes.
EXTRA = {
    "paving": "13799018 9288894",
    "fountains": "144234298 144234300 171599934 171599935 667916659 667916660 667916661 667916662 "
    "667916663 667916664",
    "bridge": "1458912162",
}


def run(source, target):
    wanted = {
        int(i): name for name, ids in {**REPLACED, **EXTRA}.items() for i in ids.split()
    }
    out = {name: {} for name in {**REPLACED, **EXTRA}}
    for area in osm.FileProcessor(source).with_locations().with_areas():
        if not area.is_area() or area.orig_id() not in wanted:
            continue
        shape = projected(factory.create_multipolygon(area))
        out[wanted.pop(area.orig_id())][area.orig_id()] = [
            [[round(x, 2), round(z, 2)] for x, z in ring.coords[:-1]]
            for part in sh.get_parts(shape)
            for ring in [part.exterior, *part.interiors]
        ]
    assert not wanted, wanted
    Path(target).write_text(json.dumps(out, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    run(*sys.argv[1:])
