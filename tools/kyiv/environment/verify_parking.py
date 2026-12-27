"""Verify all generated KPRK v1 parked vehicle binary files and manifest."""

import json
import math
from pathlib import Path
import struct
import sys

REPO = Path(__file__).resolve().parents[3]
ENV_DIR = REPO / "public/world/environment"
MANIFEST = ENV_DIR / "parked_manifest.json"
KPRK_MAGIC = 0x4B52504B
KPRK_VERSION = 1


def main():
    if not MANIFEST.exists():
        print(f"Missing {MANIFEST}", file=sys.stderr)
        sys.exit(1)

    manifest = json.loads(MANIFEST.read_text())
    assert manifest["version"] == KPRK_VERSION, "manifest version mismatch"

    sum_v = 0
    sum_lot = 0
    sum_curb = 0
    sum_bytes = 0

    for entry in manifest["tiles"]:
        p = ENV_DIR / f"parked_{entry['id']}.bin"
        assert p.exists(), f"Missing {p}"
        data = p.read_bytes()
        assert len(data) == entry["bytes"], f"{p}: byte mismatch"

        magic, ver, cell_grid, _ox, _oz, vcount, lot_c, curb_c, _res = struct.unpack_from("<IHHiiIIII", data, 0)
        assert magic == KPRK_MAGIC, f"{p}: bad magic {hex(magic)}"
        assert ver == KPRK_VERSION, f"{p}: bad version {ver}"
        assert cell_grid == 10, f"{p}: bad cellGrid {cell_grid}"
        assert vcount == entry["vehicleCount"], f"{p}: vehicleCount mismatch"
        assert lot_c == entry["lotCount"], f"{p}: lotCount mismatch"
        assert curb_c == entry["curbCount"], f"{p}: curbCount mismatch"
        assert lot_c + curb_c == vcount, f"{p}: lot+curb != total"

        expected = 32 + 100 * 8 + vcount * 20
        assert len(data) == expected, f"{p}: expected {expected} bytes, got {len(data)}"

        # Validate cell directory sums
        cell_sum = 0
        for ci in range(100):
            off, cnt = struct.unpack_from("<II", data, 32 + ci * 8)
            assert off == cell_sum, f"{p}: cell {ci} offset mismatch"
            cell_sum += cnt
        assert cell_sum == vcount, f"{p}: cell sum mismatch"

        # Validate records
        rec_base = 32 + 100 * 8
        for i in range(vcount):
            x, y, z, _yaw_q, pitch_q, roll_q, kind, color_idx, _flags, _pad = struct.unpack_from(
                "<fffHbbBBBB", data, rec_base + i * 20
            )
            assert math.isfinite(x) and math.isfinite(y) and math.isfinite(z), f"{p}[{i}]: non-finite coord"
            assert -127 <= pitch_q <= 127 and -127 <= roll_q <= 127, f"{p}[{i}]: bad tilt"
            assert 0 <= kind <= 9, f"{p}[{i}]: bad kind {kind}"
            assert 0 <= color_idx <= 15, f"{p}[{i}]: bad colorIdx {color_idx}"

        sum_v += vcount
        sum_lot += lot_c
        sum_curb += curb_c
        sum_bytes += len(data)

    assert sum_v == manifest["totalVehicles"], "totalVehicles mismatch"
    assert sum_lot == manifest["totalLotVehicles"], "totalLotVehicles mismatch"
    assert sum_curb == manifest["totalCurbVehicles"], "totalCurbVehicles mismatch"
    assert sum_bytes == manifest["totalBytes"], "totalBytes mismatch"

    print(
        f"PASS: {len(manifest['tiles'])} parked_*.bin tiles valid "
        f"({sum_v:,} vehicles: {sum_lot:,} lot + {sum_curb:,} curb, {sum_bytes / (1024 * 1024):.2f} MB)."
    )


if __name__ == "__main__":
    main()
