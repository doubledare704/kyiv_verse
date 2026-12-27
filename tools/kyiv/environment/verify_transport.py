"""Verify KTRN v1 public transport binary and manifest."""

import json
import math
from pathlib import Path
import struct
import sys

REPO = Path(__file__).resolve().parents[3]
TRAFFIC_DIR = REPO / "public/world/traffic"
MANIFEST = TRAFFIC_DIR / "transit_manifest.json"
BIN_PATH = TRAFFIC_DIR / "transit_routes.bin"
KTRN_MAGIC = 0x4E52544B
KTRN_VERSION = 1


def main():
    if not MANIFEST.exists() or not BIN_PATH.exists():
        print("Missing transit manifest or binary", file=sys.stderr)
        sys.exit(1)

    manifest = json.loads(MANIFEST.read_text())
    data = BIN_PATH.read_bytes()
    assert len(data) == manifest["bytes"], "byte length mismatch"

    magic, ver, _r0, rcount, pcount, scount, _r1, _r2, _r3 = struct.unpack_from("<IHHIIIIII", data, 0)
    assert magic == KTRN_MAGIC, f"bad magic {hex(magic)}"
    assert ver == KTRN_VERSION, f"bad version {ver}"
    assert rcount == manifest["routeCount"]
    assert pcount == manifest["pointCount"]
    assert scount == manifest["stopCount"]
    assert rcount >= 20, f"expected >= 20 routes, got {rcount}"

    expected = 32 + rcount * 36 + pcount * 12 + scount * 4
    assert len(data) == expected, f"expected {expected} bytes, got {len(data)}"

    pt_base = 32 + rcount * 36
    stop_base = pt_base + pcount * 12

    for i in range(rcount):
        po, pc, so, sc, _rnum, mode, _fl, _pad, length, minx, minz, maxx, maxz = struct.unpack_from(
            "<IHHHHBBHfffff", data, 32 + i * 36
        )
        assert pc >= 2 and po + pc <= pcount, f"route {i}: bad point slice"
        assert so + sc <= scount, f"route {i}: bad stop slice"
        assert 0 <= mode <= 5, f"route {i}: bad mode {mode}"
        assert math.isfinite(length) and length > 0
        assert minx <= maxx and minz <= maxz
        prev = -1.0
        for s in range(sc):
            sd = struct.unpack_from("<f", data, stop_base + (so + s) * 4)[0]
            assert math.isfinite(sd) and sd >= prev and sd <= length
            prev = sd

    for i in range(pcount):
        x, y, z = struct.unpack_from("<fff", data, pt_base + i * 12)
        assert math.isfinite(x) and math.isfinite(y) and math.isfinite(z)

    print(
        f"PASS: transit_routes.bin valid ({rcount:,} routes, {pcount:,} points, "
        f"{scount:,} stops, {len(data) / (1024 * 1024):.2f} MB)."
    )


if __name__ == "__main__":
    main()
