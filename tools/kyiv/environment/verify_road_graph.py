"""Verify all generated KRGD v1 road graph binary files and manifest."""

import json
import math
from pathlib import Path
import struct
import sys

REPO = Path(__file__).resolve().parents[3]
TRAFFIC_DIR = REPO / "public/world/traffic"
MANIFEST = TRAFFIC_DIR / "manifest.json"
KRGD_MAGIC = 0x4447524B
KRGD_VERSION = 1


def main():
    if not MANIFEST.exists():
        print(f"Missing {MANIFEST}", file=sys.stderr)
        sys.exit(1)

    manifest = json.loads(MANIFEST.read_text())
    assert manifest["version"] == KRGD_VERSION, "manifest version mismatch"

    sum_lanes = 0
    sum_pts = 0
    sum_sig = 0
    sum_bytes = 0

    for entry in manifest["tiles"]:
        p = TRAFFIC_DIR / f"road_{entry['id']}.bin"
        assert p.exists(), f"Missing {p}"
        data = p.read_bytes()
        assert len(data) == entry["bytes"], f"{p}: byte mismatch"

        magic, ver, _res0, _ox, _oz, lcount, pcount, scount, _res1 = struct.unpack_from(
            "<IHHiiIIII", data, 0
        )
        assert magic == KRGD_MAGIC, f"{p}: bad magic {hex(magic)}"
        assert ver == KRGD_VERSION, f"{p}: bad version {ver}"
        assert lcount == entry["laneCount"], f"{p}: laneCount mismatch"
        assert pcount == entry["pointCount"], f"{p}: pointCount mismatch"
        assert scount == entry["signalCount"], f"{p}: signalCount mismatch"

        expected = 32 + lcount * 28 + pcount * 12
        assert len(data) == expected, f"{p}: expected {expected} bytes, got {len(data)}"

        # Validate lanes
        for i in range(lcount):
            _sh, _eh, pt_off, pt_cnt, _len_dm, rc, spd, _flags, _li, mx, mz = struct.unpack_from(
                "<IIIHHBBBBff", data, 32 + i * 28
            )
            assert pt_cnt >= 2, f"{p}[{i}]: pointCount < 2"
            assert pt_off + pt_cnt <= pcount, f"{p}[{i}]: point slice out of bounds"
            assert 0 <= rc <= 5, f"{p}[{i}]: bad roadClass {rc}"
            assert 10 <= spd <= 130, f"{p}[{i}]: bad speedKmh {spd}"
            assert math.isfinite(mx) and math.isfinite(mz), f"{p}[{i}]: non-finite mid"

        # Validate points
        pt_base = 32 + lcount * 28
        for i in range(pcount):
            x, y, z = struct.unpack_from("<fff", data, pt_base + i * 12)
            assert math.isfinite(x) and math.isfinite(y) and math.isfinite(z), f"{p} pt[{i}]: non-finite"

        sum_lanes += lcount
        sum_pts += pcount
        sum_sig += scount
        sum_bytes += len(data)

    assert sum_lanes == manifest["totalLanes"], "totalLanes mismatch"
    assert sum_pts == manifest["totalPoints"], "totalPoints mismatch"
    assert sum_sig == manifest["totalSignals"], "totalSignals mismatch"
    assert sum_bytes == manifest["totalBytes"], "totalBytes mismatch"

    print(
        f"PASS: {len(manifest['tiles'])} road_*.bin tiles valid "
        f"({sum_lanes:,} lanes, {sum_pts:,} points, {sum_sig:,} signals, "
        f"{sum_bytes / (1024 * 1024):.2f} MB)."
    )


if __name__ == "__main__":
    main()
