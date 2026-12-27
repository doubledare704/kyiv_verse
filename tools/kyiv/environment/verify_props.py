"""Verify generated KPRP v1 street furniture binary files across all Kyiv tiles."""

import json
import math
from pathlib import Path
import struct
import sys

KPRP_MAGIC = 0x5052504B
KPRP_VERSION = 1
HEADER_BYTES = 32
CELL_ENTRY_BYTES = 8
PROP_BYTES = 16

ENV_DIR = Path("public/world/environment")
MANIFEST = ENV_DIR / "props_manifest.json"
CATALOG = Path("public/environment/street_props/catalog.json")


def verify_file(path: Path, entry: dict, kind_count: int) -> list[str]:
    errs = []
    raw = path.read_bytes()
    if len(raw) < HEADER_BYTES:
        return [f"{path.name}: file too small"]
    magic, ver, cell_grid, ox, oz, np_cnt, nl_cnt, _, _ = struct.unpack_from("<IHHiiIIII", raw, 0)
    if magic != KPRP_MAGIC:
        errs.append(f"{path.name}: bad magic {hex(magic)}")
    if ver != KPRP_VERSION:
        errs.append(f"{path.name}: bad version {ver}")
    cell_count = cell_grid * cell_grid
    expected = HEADER_BYTES + cell_count * CELL_ENTRY_BYTES + np_cnt * PROP_BYTES
    if len(raw) != expected:
        errs.append(f"{path.name}: size mismatch got={len(raw)} expected={expected}")
    if np_cnt != entry["propCount"] or nl_cnt != entry["lampCount"]:
        errs.append(f"{path.name}: manifest count mismatch")

    p_off = HEADER_BYTES + cell_count * CELL_ENTRY_BYTES
    nan_cnt = 0
    bad_kind = 0
    out_bounds = 0
    bad_y = 0
    for i in range(np_cnt):
        x, y, z, kind, _, _, _ = struct.unpack_from("<fffBBBB", raw, p_off + i * PROP_BYTES)
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            nan_cnt += 1
            continue
        if not (ox - 0.1 <= x <= ox + 2100.1 and oz - 0.1 <= z <= oz + 2100.1):
            out_bounds += 1
        if y < -20 or y > 220:
            bad_y += 1
        if kind >= kind_count:
            bad_kind += 1

    if nan_cnt:
        errs.append(f"{path.name}: {nan_cnt} NaN/Inf coords")
    if out_bounds:
        errs.append(f"{path.name}: {out_bounds} props outside tile bounds")
    if bad_y:
        errs.append(f"{path.name}: {bad_y} props with extreme elevation")
    if bad_kind:
        errs.append(f"{path.name}: {bad_kind} invalid kind indices")
    return errs


def main():
    cat = json.loads(CATALOG.read_text())
    manifest = json.loads(MANIFEST.read_text())
    kind_count = len(cat["props"])
    errors = []
    total_bytes = 0
    for entry in manifest["tiles"]:
        fp = ENV_DIR / Path(entry["url"]).name
        if not fp.exists():
            errors.append(f"Missing {fp}")
            continue
        total_bytes += fp.stat().st_size
        errors.extend(verify_file(fp, entry, kind_count))
    print(
        f"Verified {len(manifest['tiles'])} tiles | props={manifest['totalProps']:,} | "
        f"lamps={manifest['totalLamps']:,} | size={total_bytes / 1e6:.2f} MB"
    )
    print("Kind counts:", manifest["kindCounts"])
    if errors:
        print(f"FAILED ({len(errors)} errors):", file=sys.stderr)
        for e in errors[:20]:
            print(" ", e, file=sys.stderr)
        sys.exit(1)
    print("PASS: All KPRP binary files valid.")


if __name__ == "__main__":
    main()
