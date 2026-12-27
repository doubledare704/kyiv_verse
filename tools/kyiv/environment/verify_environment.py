"""Verify generated KVEG v1 vegetation binary files across all Kyiv tiles."""

import json
import math
from pathlib import Path
import struct
import sys

KVEG_MAGIC = 0x4745564B
KVEG_VERSION = 1
HEADER_BYTES = 32
CELL_ENTRY_BYTES = 24
TREE_BYTES = 20
GROUND_BYTES = 16
CLUSTER_BYTES = 16

ENV_DIR = Path("public/world/environment")
MANIFEST = ENV_DIR / "manifest.json"
CATALOG = Path("public/environment/vegetation/catalog.json")


def verify_file(path: Path, entry: dict, species_count: int, ground_count_cat: int) -> list[str]:
    errs = []
    raw = path.read_bytes()
    if len(raw) < HEADER_BYTES:
        return [f"{path.name}: file too small ({len(raw)} bytes)"]
    magic, ver, cell_grid, ox, oz, nt, ng, nc, _ = struct.unpack_from("<IHHiiIIII", raw, 0)
    if magic != KVEG_MAGIC:
        errs.append(f"{path.name}: bad magic {hex(magic)}")
    if ver != KVEG_VERSION:
        errs.append(f"{path.name}: bad version {ver}")
    cell_count = cell_grid * cell_grid
    expected = HEADER_BYTES + cell_count * CELL_ENTRY_BYTES + nt * TREE_BYTES + ng * GROUND_BYTES + nc * CLUSTER_BYTES
    if len(raw) != expected:
        errs.append(f"{path.name}: size mismatch got={len(raw)} expected={expected}")
    if nt != entry["treeCount"] or ng != entry["groundCount"] or nc != entry["clusterCount"]:
        errs.append(f"{path.name}: manifest count mismatch")

    tree_off = HEADER_BYTES + cell_count * CELL_ENTRY_BYTES
    seen_pos = set()
    dups = 0
    bad_y = 0
    out_bounds = 0
    nan_count = 0
    bad_sp = 0
    for i in range(nt):
        x, y, z, yaw_q, scale_q, sp, var, cv, wp = struct.unpack_from("<fffHHBBBB", raw, tree_off + i * TREE_BYTES)
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            nan_count += 1
            continue
        if not (ox - 0.1 <= x <= ox + 2100.1 and oz - 0.1 <= z <= oz + 2100.1):
            out_bounds += 1
        if y < -20 or y > 220:
            bad_y += 1
        if sp >= species_count or var >= 5:
            bad_sp += 1
        key = (round(x, 1), round(z, 1))
        if key in seen_pos:
            dups += 1
        else:
            seen_pos.add(key)

    if nan_count:
        errs.append(f"{path.name}: {nan_count} NaN/Inf tree coords")
    if out_bounds:
        errs.append(f"{path.name}: {out_bounds} trees outside tile bounds")
    if bad_y:
        errs.append(f"{path.name}: {bad_y} trees with extreme elevation")
    if bad_sp:
        errs.append(f"{path.name}: {bad_sp} trees with invalid species/variant")
    if dups:
        errs.append(f"{path.name}: {dups} duplicate tree positions")

    ground_off = tree_off + nt * TREE_BYTES
    bad_g = 0
    for i in range(ng):
        x, y, z, kind, _, _, _ = struct.unpack_from("<fffBBBB", raw, ground_off + i * GROUND_BYTES)
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)) or kind >= ground_count_cat:
            bad_g += 1
    if bad_g:
        errs.append(f"{path.name}: {bad_g} invalid ground records")

    return errs


def main():
    if not MANIFEST.exists():
        print(f"Missing {MANIFEST}", file=sys.stderr)
        sys.exit(1)
    cat = json.loads(CATALOG.read_text())
    sp_count = len(cat["species"])
    g_count = len(cat["ground"])
    manifest = json.loads(MANIFEST.read_text())

    errors = []
    total_bytes = 0
    for entry in manifest["tiles"]:
        fp = ENV_DIR / Path(entry["url"]).name
        if not fp.exists():
            errors.append(f"Missing file {fp}")
            continue
        total_bytes += fp.stat().st_size
        errors.extend(verify_file(fp, entry, sp_count, g_count))

    print(
        f"Verified {len(manifest['tiles'])} tiles | "
        f"trees={manifest['totalTrees']:,} | ground={manifest['totalGround']:,} | "
        f"clusters={manifest['totalClusters']:,} | size={total_bytes / 1e6:.2f} MB"
    )
    print("Species counts:", manifest["speciesCounts"])
    if errors:
        print(f"FAILED ({len(errors)} errors):", file=sys.stderr)
        for e in errors[:20]:
            print(" ", e, file=sys.stderr)
        sys.exit(1)
    print("PASS: All KVEG binary files valid.")


if __name__ == "__main__":
    main()
