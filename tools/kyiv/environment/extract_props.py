"""Extract Kyiv street furniture, transit stops, lighting, signals, and metro entrances from PBF.

Writes compact JSONL to ~/Desktop/kyiv_map/osm_cache/kyiv_props.jsonl (outside repo/public).
Uses the exact same projection as tools/kyiv/extract.py.
"""

import json
from pathlib import Path
import sys

import osmium as osm
from pyproj import Proj

PROJECT = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)
MIN_LON, MAX_LON = 30.20, 30.86
MIN_LAT, MAX_LAT = 50.18, 50.62

DEFAULT_PBF = Path.home() / "Desktop/kyiv_map/osm_cache/kyiv-ukraine.osm.pbf"
DEFAULT_OUT = Path.home() / "Desktop/kyiv_map/osm_cache/kyiv_props.jsonl"


def extract(pbf_path: Path, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    keys = ("highway", "traffic_sign", "railway", "public_transport", "amenity", "shop", "leisure")
    fp = (
        osm.FileProcessor(str(pbf_path))
        .with_filter(osm.filter.EntityFilter(osm.osm.NODE))
        .with_filter(osm.filter.EmptyTagFilter())
        .with_filter(osm.filter.KeyFilter(*keys))
    )

    counts: dict[str, int] = {}
    with out_path.open("w") as out:
        for obj in fp:
            if not obj.location.valid():
                continue
            lon, lat = obj.location.lon, obj.location.lat
            if not (MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT):
                continue
            tags = obj.tags
            hw = tags.get("highway")
            rw = tags.get("railway")
            am = tags.get("amenity")
            sh = tags.get("shop")
            le = tags.get("leisure")

            kind = None
            keep: tuple[str, ...] = ()
            if hw == "street_lamp":
                kind = "street_lamp"
                keep = ("lamp_type", "lit")
            elif hw == "traffic_signals":
                kind = "traffic_signals"
                keep = ("crossing",)
            elif hw == "crossing":
                kind = "crossing"
                keep = ("crossing",)
            elif "traffic_sign" in tags:
                kind = "traffic_sign"
                keep = ("traffic_sign",)
            elif hw == "bus_stop" or rw == "tram_stop":
                kind = "transit_stop"
                keep = ("highway", "railway", "shelter", "name")
            elif rw == "subway_entrance":
                kind = "subway_entrance"
                keep = ("name", "ref")
            elif am == "bench":
                kind = "bench"
            elif am == "waste_basket":
                kind = "waste_basket"
            elif am == "recycling":
                kind = "recycling"
            elif am == "bicycle_parking":
                kind = "bicycle_parking"
            elif am == "cafe":
                kind = "cafe"
            elif sh == "kiosk":
                kind = "kiosk"
            elif le == "playground":
                kind = "playground"
            else:
                continue

            x, north = PROJECT(lon, lat)
            row = [kind, round(float(x), 2), round(float(-north), 2), {k: tags[k] for k in keep if k in tags}]
            print(json.dumps(row, separators=(",", ":")), file=out)
            counts[kind] = counts.get(kind, 0) + 1

    print(f"Wrote {out_path}", flush=True)
    for k in sorted(counts):
        print(f"  {k}: {counts[k]}", flush=True)


if __name__ == "__main__":
    pbf = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PBF
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    extract(pbf, out)
