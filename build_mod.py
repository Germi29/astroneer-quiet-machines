#!/usr/bin/env python3
"""
Quiet Machines Mod Builder for Astroneer (UE 4.27 / AstroModIntegrator v2 + UE4SS).

Clones AstroModIntegrator's native Pause Menu ModConfig widget (ModConfigExample +
ModConfigExampleSaveGame) into /Game/Mods/MaNaM/QuietMachines/ with a native
0-100% Machine Volume slider and Mute toggle, registers it via path_to_mod_config
in metadata.json, and bundles the UE4SS Lua audio controller that lowers Wwise
output bus volume exclusively for base machines.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import zipfile
import zlib
from pathlib import Path
from typing import Dict, List, Tuple

MOD_ID = "QuietMachines"
MOD_NAME = "Quiet Machines"
MOD_AUTHOR = "MaNaM"
MOD_VERSION = "1.1.0"
GAME_BUILD = "1.47.12.0"
WEBSITE_URL = "https://github.com/Germi29/astroneer-quiet-machines"
MOD_DESCRIPTION = (
    "Adds a native Pause Menu slider (Mods -> Quiet Machines) to control "
    "the volume of all base machines independently from other game SFX."
)

def _candidate_integrator_paks() -> List[Path]:
    candidates: List[Path] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        profiles_dir = Path(appdata) / "r2modmanPlus-local" / "Astroneer" / "profiles"
        candidates.append(profiles_dir / "Default" / "shimloader" / "pak" / "999-AstroModIntegrator_P.pak")
        if profiles_dir.is_dir():
            candidates.extend(sorted(profiles_dir.glob("*/shimloader/pak/999-AstroModIntegrator_P.pak")))
    candidates.append(
        Path(
            r"C:\Users\casti\AppData\Roaming\r2modmanPlus-local\Astroneer\profiles\Default\shimloader\pak\999-AstroModIntegrator_P.pak"
        )
    )
    return candidates

DST_PKG_DIR = f"/Game/Mods/{MOD_AUTHOR}/{MOD_ID}"
DST_CFG_GAME = f"{DST_PKG_DIR}/QuietMachinesConfig"
DST_SAV_GAME = f"{DST_PKG_DIR}/QuietMachinesSaveGame"
DST_CFG_REL = f"Astro/Content/Mods/{MOD_AUTHOR}/{MOD_ID}/QuietMachinesConfig"
DST_SAV_REL = f"Astro/Content/Mods/{MOD_AUTHOR}/{MOD_ID}/QuietMachinesSaveGame"


def _make_ue_deprecated_crc_table() -> List[int]:
    tbl = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = (((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF) if (c & 0x80000000) else ((c << 1) & 0xFFFFFFFF)
        tbl.append(c)
    return tbl


_UE_CRC_TBL = _make_ue_deprecated_crc_table()


def ue4_fname_hashes(text: str) -> Tuple[int, int]:
    h1 = 0
    for b in text.upper().encode("utf-8"):
        h1 = ((h1 >> 8) ^ _UE_CRC_TBL[(h1 ^ b) & 0xFF]) & 0xFFFFFFFF
    h2 = zlib.crc32(text.encode("utf-32-le")) & 0xFFFFFFFF
    return (h1 & 0xFFFF), (h2 & 0xFFFF)


def extract_from_pak_v4(pak_path: Path, targets: set[str]) -> Dict[str, bytes]:
    out: Dict[str, bytes] = {}
    with open(pak_path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(size - 44)
        footer = f.read(44)
        magic, ver, ioff, isize = struct.unpack_from("<IIQQ", footer, 0)
        if magic != 0x5A6F12E1 or ver != 4:
            raise RuntimeError(f"Expected PAK v4 integrator pak, got magic={magic:#x} v{ver}")
        f.seek(ioff)
        idx = f.read(isize)
        p = 0

        def rstr() -> str:
            nonlocal p
            (n,) = struct.unpack_from("<i", idx, p)
            p += 4
            s = idx[p : p + n - 1].decode("utf-8")
            p += n
            return s

        rstr()  # mount point
        (cnt,) = struct.unpack_from("<I", idx, p)
        p += 4
        for _ in range(cnt):
            fn = rstr()
            off, csz, usz, cm = struct.unpack_from("<QQQI", idx, p)
            p += 48
            blocks = []
            if cm != 0:
                (bc,) = struct.unpack_from("<I", idx, p)
                p += 4
                for _ in range(bc):
                    blocks.append(struct.unpack_from("<QQ", idx, p))
                    p += 16
            p += 5
            if fn in targets:
                if cm == 0:
                    f.seek(off + 53)
                    out[fn] = f.read(usz)
                else:
                    buf = bytearray()
                    for bs, be in blocks:
                        f.seek(bs)
                        buf.extend(zlib.decompress(f.read(be - bs)))
                    out[fn] = bytes(buf)
    missing = targets - set(out.keys())
    if missing:
        raise FileNotFoundError(f"Missing assets in {pak_path}: {missing}")
    return out


def parse_uasset_layout(buf: bytes) -> dict:
    pos = 0
    tag, legacy_ver = struct.unpack_from("<Ii", buf, pos)
    if tag != 0x9E2A83C1:
        raise RuntimeError(f"Invalid UAsset magic: 0x{tag:08X}")
    pos += 8
    if legacy_ver != -4:
        pos += 4
    pos += 8
    if legacy_ver <= -2:
        (cv_count,) = struct.unpack_from("<I", buf, pos)
        pos += 4 + cv_count * 20

    off_total_header_size = pos
    (total_header_size,) = struct.unpack_from("<I", buf, pos)
    pos += 4

    (fg_len,) = struct.unpack_from("<i", buf, pos)
    pos += 4 + (fg_len if fg_len >= 0 else (-fg_len) * 2)

    (pkg_flags, name_count, name_off) = struct.unpack_from("<III", buf, pos)
    pos += 12

    off_gtd_off = pos + 4
    off_exp_off = pos + 12
    off_imp_off = pos + 20
    off_dep_off = pos + 24
    off_spr_off = pos + 32
    off_sn_off = pos + 36
    off_thumb_off = pos + 40

    (
        gtd_cnt, gtd_off,
        exp_cnt, exp_off,
        imp_cnt, imp_off,
        dep_off,
        spr_cnt, spr_off,
        sn_off, thumb_off,
    ) = struct.unpack_from("<11I", buf, pos)
    pos += 44
    off_guid = pos
    pos += 16

    (gen_cnt,) = struct.unpack_from("<I", buf, pos)
    pos += 4 + gen_cnt * 8

    for _ in range(2):
        pos += 10
        (slen,) = struct.unpack_from("<i", buf, pos)
        pos += 4 + (slen if slen >= 0 else (-slen) * 2)

    pos += 16

    off_ar_off = pos
    off_bulk_off = pos + 4
    off_wt_off = pos + 12
    (ar_off, bulk_off, wt_off, chunk_cnt) = struct.unpack_from("<IqII", buf, pos)
    pos += 20 + chunk_cnt * 4

    off_preload_off = pos + 4
    (preload_cnt, preload_off) = struct.unpack_from("<II", buf, pos)
    pos += 8

    names = []
    p = name_off
    for i in range(name_count):
        (n,) = struct.unpack_from("<i", buf, p)
        p += 4
        if n > 0:
            s = buf[p : p + n - 1].decode("utf-8")
            p += n
        elif n < 0:
            s = buf[p : p + (-n - 1) * 2].decode("utf-16-le")
            p += (-n) * 2
        else:
            s = ""
        h1, h2 = struct.unpack_from("<HH", buf, p)
        p += 4
        names.append({"index": i, "str": s, "h1": h1, "h2": h2})

    return {
        "total_header_size": total_header_size,
        "off_total_header_size": off_total_header_size,
        "name_count": name_count,
        "name_off": name_off,
        "name_end": p,
        "names": names,
        "exp_cnt": exp_cnt,
        "exp_off": exp_off,
        "off_exp_off": off_exp_off,
        "imp_cnt": imp_cnt,
        "imp_off": imp_off,
        "off_imp_off": off_imp_off,
        "dep_off": dep_off,
        "off_dep_off": off_dep_off,
        "gtd_off": gtd_off,
        "off_gtd_off": off_gtd_off,
        "spr_off": spr_off,
        "off_spr_off": off_spr_off,
        "sn_off": sn_off,
        "off_sn_off": off_sn_off,
        "thumb_off": thumb_off,
        "off_thumb_off": off_thumb_off,
        "off_guid": off_guid,
        "ar_off": ar_off,
        "off_ar_off": off_ar_off,
        "bulk_off": bulk_off,
        "off_bulk_off": off_bulk_off,
        "wt_off": wt_off,
        "off_wt_off": off_wt_off,
        "preload_cnt": preload_cnt,
        "preload_off": preload_off,
        "off_preload_off": off_preload_off,
    }


def rename_uasset_fnames(uasset: bytes, replacements: Dict[str, str], guid_seed: str) -> bytes:
    lay = parse_uasset_layout(uasset)
    new_namemap = bytearray()
    replaced = set()

    for entry in lay["names"]:
        old_s = entry["str"]
        if old_s in replacements:
            new_s = replacements[old_s]
            h1, h2 = ue4_fname_hashes(new_s)
            replaced.add(old_s)
        else:
            new_s = old_s
            h1, h2 = entry["h1"], entry["h2"]
        raw = new_s.encode("utf-8") + b"\x00"
        new_namemap.extend(struct.pack("<i", len(raw)))
        new_namemap.extend(raw)
        new_namemap.extend(struct.pack("<HH", h1, h2))

    missing = set(replacements.keys()) - replaced
    if missing:
        raise RuntimeError(f"Expected FNames not found in uasset: {missing}")

    delta = len(new_namemap) - (lay["name_end"] - lay["name_off"])
    out = bytearray()
    out.extend(uasset[: lay["name_off"]])
    out.extend(new_namemap)
    out.extend(uasset[lay["name_end"] :])

    def shift_u32(field_off: int, old_val: int) -> None:
        if old_val > lay["name_off"]:
            struct.pack_into("<I", out, field_off, old_val + delta)

    shift_u32(lay["off_total_header_size"], lay["total_header_size"])
    shift_u32(lay["off_gtd_off"], lay["gtd_off"])
    shift_u32(lay["off_exp_off"], lay["exp_off"])
    shift_u32(lay["off_imp_off"], lay["imp_off"])
    shift_u32(lay["off_dep_off"], lay["dep_off"])
    shift_u32(lay["off_spr_off"], lay["spr_off"])
    shift_u32(lay["off_sn_off"], lay["sn_off"])
    shift_u32(lay["off_thumb_off"], lay["thumb_off"])
    shift_u32(lay["off_ar_off"], lay["ar_off"])
    shift_u32(lay["off_wt_off"], lay["wt_off"])
    shift_u32(lay["off_preload_off"], lay["preload_off"])

    if lay["bulk_off"] > lay["name_off"]:
        struct.pack_into("<q", out, lay["off_bulk_off"], lay["bulk_off"] + delta)

    out[lay["off_guid"] : lay["off_guid"] + 16] = hashlib.md5(guid_seed.encode("utf-8")).digest()

    new_exp_off = lay["exp_off"] + delta
    for i in range(lay["exp_cnt"]):
        e_off = new_exp_off + i * 104
        (old_ser_off,) = struct.unpack_from("<q", out, e_off + 36)
        struct.pack_into("<q", out, e_off + 36, old_ser_off + delta)

    (new_hdr_sz,) = struct.unpack_from("<I", out, lay["off_total_header_size"])
    assert new_hdr_sz == len(out)
    return bytes(out)


def patch_float_property_in_export(
    uasset: bytes, uexp: bytes, export_idx_0based: int, prop_name: str, new_val: float
) -> bytes:
    lay = parse_uasset_layout(uasset)
    names = [e["str"] for e in lay["names"]]
    e_hdr = lay["exp_off"] + export_idx_0based * 104
    ser_sz, ser_off = struct.unpack_from("<qq", uasset, e_hdr + 28)
    uexp_start = ser_off - lay["total_header_size"]
    uexp_end = uexp_start + ser_sz

    pat = struct.pack("<IIII", names.index(prop_name), 0, names.index("FloatProperty"), 0)
    hit = uexp.find(pat, uexp_start, uexp_end)
    if hit == -1:
        raise RuntimeError(f"FloatProperty {prop_name!r} not found in export {export_idx_0based + 1}")

    out_uexp = bytearray(uexp)
    struct.pack_into("<f", out_uexp, hit + 25, float(new_val))
    return bytes(out_uexp)


def replace_same_len_bytes(buf: bytes, old_s: str, new_s: str) -> bytes:
    ob = old_s.encode("ascii")
    nb = new_s.encode("ascii")
    if len(ob) != len(nb):
        raise ValueError(f"Length mismatch: {old_s!r} ({len(ob)}) vs {new_s!r} ({len(nb)})")
    if ob not in buf:
        raise RuntimeError(f"String {old_s!r} not found in buffer")
    return buf.replace(ob, nb)


def write_pak_v4(output_pak: Path, entries: Dict[str, bytes], mount_point: str = "../../../") -> None:
    output_pak.parent.mkdir(parents=True, exist_ok=True)

    def pack_fstring(s: str) -> bytes:
        b = s.encode("utf-8") + b"\x00"
        return struct.pack("<i", len(b)) + b

    index_records = []
    with open(output_pak, "wb") as f:
        for rel_path, data in entries.items():
            file_offset = f.tell()
            size = len(data)
            sha1 = hashlib.sha1(data).digest()
            inline_hdr = struct.pack("<QQQI", 0, size, size, 0) + sha1 + struct.pack("<BI", 0, 0)
            f.write(inline_hdr)
            f.write(data)
            index_records.append((rel_path, file_offset, size, sha1))

        index_offset = f.tell()
        idx_buf = bytearray()
        idx_buf.extend(pack_fstring(mount_point))
        idx_buf.extend(struct.pack("<I", len(index_records)))
        for rel_path, file_offset, size, sha1 in index_records:
            idx_buf.extend(pack_fstring(rel_path))
            idx_buf.extend(struct.pack("<QQQI", file_offset, size, size, 0))
            idx_buf.extend(sha1)
            idx_buf.extend(struct.pack("<BI", 0, 0))

        index_size = len(idx_buf)
        index_hash = hashlib.sha1(idx_buf).digest()
        f.write(idx_buf)
        footer = struct.pack("<IIQQ", 0x5A6F12E1, 4, index_offset, index_size) + index_hash
        f.write(footer)


def generate_quiet_machines_icon_png(size: int = 256) -> bytes:
    """Generate a crisp 256x256 speaker + gear/slider PNG icon."""
    raw_rows = bytearray()
    for y in range(size):
        raw_rows.append(0)
        ny = y / float(size)
        for x in range(size):
            nx = x / float(size)
            # Deep space slate-blue gradient
            r = int(18 + 20 * ny)
            g = int(28 + 26 * ny)
            b = int(48 + 38 * ny)

            # Circular badge border
            dx = nx - 0.5
            dy = ny - 0.5
            dist = (dx * dx + dy * dy) ** 0.5
            if 0.42 < dist < 0.46:
                r, g, b = 85, 200, 255

            # Speaker body on left
            in_box = 0.22 <= nx <= 0.34 and 0.38 <= ny <= 0.60
            in_cone = (
                0.34 <= nx <= 0.52
                and abs(ny - 0.49) <= (0.11 + (nx - 0.34) * 0.95)
            )
            if in_box or in_cone:
                r, g, b = 235, 242, 250

            # Soft low-volume sound arc on right
            sdx = nx - 0.52
            sdy = ny - 0.49
            sdist = (sdx * sdx + sdy * sdy) ** 0.5
            if sdx > 0.04 and abs(sdy) < sdx * 1.1:
                if 0.11 <= sdist <= 0.145:
                    r, g, b = 95, 235, 160
                elif 0.20 <= sdist <= 0.235:
                    r, g, b = 60, 110, 145

            # Volume slider track at bottom
            if 0.22 <= nx <= 0.78 and 0.73 <= ny <= 0.775:
                if nx <= 0.42:
                    r, g, b = 95, 235, 160
                else:
                    r, g, b = 65, 85, 110
            # Slider knob
            if ((nx - 0.42) ** 2 + (ny - 0.752) ** 2) ** 0.5 <= 0.048:
                r, g, b = 245, 250, 255

            raw_rows.extend((r, g, b, 255))

    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), 9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", idat)
        + png_chunk(b"IEND", b"")
    )


def find_integrator_pak(explicit_path: str | None) -> Path:
    if explicit_path:
        p = Path(explicit_path)
        if not p.exists():
            raise FileNotFoundError(f"Integrator pak not found: {p}")
        return p
    for c in _candidate_integrator_paks():
        if c.exists():
            return c
    raise FileNotFoundError("Could not locate 999-AstroModIntegrator_P.pak.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Quiet Machines mod for Astroneer.")
    parser.add_argument("--integrator-pak", type=str, default=None, help="Path to 999-AstroModIntegrator_P.pak")
    parser.add_argument("--out-dir", type=str, default="dist", help="Output directory (default: dist)")
    args = parser.parse_args()

    int_pak = find_integrator_pak(args.integrator_pak)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Extracting ModConfig template from: {int_pak}")
    raw = extract_from_pak_v4(
        int_pak,
        {
            "Astro/Content/Integrator/ModConfig/ModConfigExample.uasset",
            "Astro/Content/Integrator/ModConfig/ModConfigExample.uexp",
            "Astro/Content/Integrator/ModConfig/ModConfigExampleSaveGame.uasset",
            "Astro/Content/Integrator/ModConfig/ModConfigExampleSaveGame.uexp",
        },
    )

    print("[2/4] Cloning ModConfigExample -> QuietMachinesConfig (Slider 0-100% + Mute checkbox)")
    cfg_u = rename_uasset_fnames(
        raw["Astro/Content/Integrator/ModConfig/ModConfigExample.uasset"],
        {
            "/Game/Integrator/ModConfig/ModConfigExample": DST_CFG_GAME,
            "ModConfigExample_C": "QuietMachinesConfig_C",
            "Default__ModConfigExample_C": "Default__QuietMachinesConfig_C",
            "ExecuteUbergraph_ModConfigExample": "ExecuteUbergraph_QuietMachinesConfig",
            "/Game/Integrator/ModConfig/ModConfigExampleSaveGame": DST_SAV_GAME,
            "ModConfigExampleSaveGame_C": "QuietMachinesSaveGame_C",
            "Default__ModConfigExampleSaveGame_C": "Default__QuietMachinesSaveGame_C",
        },
        guid_seed="MaNaM.QuietMachines.Config.v1",
    )
    cfg_e = raw["Astro/Content/Integrator/ModConfig/ModConfigExample.uexp"]
    # Exact same-length string patches (zero bytecode/struct offset shift!)
    cfg_e = replace_same_len_bytes(cfg_e, "ModConfigExample", "QuietMachinesCfg")
    cfg_e = replace_same_len_bytes(cfg_e, "Example config slider", "All Machines Vol. (%)")
    cfg_e = replace_same_len_bytes(cfg_e, "Example config checkbox", "Mute All Machines (Off)")
    # Patch SliderMax on EXP[17] (0-based index 16) from 1337.0 -> 100.0
    cfg_e = patch_float_property_in_export(cfg_u, cfg_e, 16, "SliderMax", 100.0)

    sav_u = rename_uasset_fnames(
        raw["Astro/Content/Integrator/ModConfig/ModConfigExampleSaveGame.uasset"],
        {
            "/Game/Integrator/ModConfig/ModConfigExampleSaveGame": DST_SAV_GAME,
            "ModConfigExampleSaveGame_C": "QuietMachinesSaveGame_C",
            "Default__ModConfigExampleSaveGame_C": "Default__QuietMachinesSaveGame_C",
        },
        guid_seed="MaNaM.QuietMachines.SaveGame.v1",
    )
    sav_e = raw["Astro/Content/Integrator/ModConfig/ModConfigExampleSaveGame.uexp"]

    # Sanity-check header offsets
    assert parse_uasset_layout(cfg_u)["bulk_off"] == len(cfg_u) + len(cfg_e) - 4
    assert parse_uasset_layout(sav_u)["bulk_off"] == len(sav_u) + len(sav_e) - 4

    metadata = {
        "schema_version": 2,
        "name": MOD_NAME,
        "mod_id": MOD_ID,
        "author": MOD_AUTHOR,
        "description": MOD_DESCRIPTION,
        "version": MOD_VERSION,
        "astro_build": GAME_BUILD,
        "game_build": GAME_BUILD,
        "sync": "client",
        "homepage": WEBSITE_URL,
        "download": {
            "type": "thunderstore",
            "namespace": MOD_AUTHOR,
            "name": MOD_ID,
        },
        "integrator": {
            "path_to_mod_config": DST_CFG_GAME,
        },
    }
    metadata_bytes = json.dumps(metadata, indent=2).encode("utf-8")

    pak_filename = f"000-{MOD_ID}-{MOD_VERSION}_P.pak"
    pak_path = out_dir / pak_filename
    print(f"[3/4] Writing mod pak: {pak_path}")
    write_pak_v4(
        pak_path,
        {
            "metadata.json": metadata_bytes,
            DST_CFG_REL + ".uasset": cfg_u,
            DST_CFG_REL + ".uexp": cfg_e,
            DST_SAV_REL + ".uasset": sav_u,
            DST_SAV_REL + ".uexp": sav_e,
        },
    )

    manifest = {
        "name": MOD_ID,
        "version_number": MOD_VERSION,
        "website_url": WEBSITE_URL,
        "description": MOD_DESCRIPTION,
        "dependencies": [
            "Thunderstore-unreal_shimloader-1.1.7",
            "atenfyr-AutoIntegrator-1.0.11",
        ],
    }
    project_root = Path(__file__).parent
    readme_file = project_root / "README.md"
    changelog_file = project_root / "CHANGELOG.md"
    lua_script_path = project_root / "scripts" / "main.lua"

    readme_text = (
        readme_file.read_text(encoding="utf-8")
        if readme_file.exists()
        else f"# {MOD_NAME}\n\n{MOD_DESCRIPTION}\n"
    )
    changelog_text = (
        changelog_file.read_text(encoding="utf-8")
        if changelog_file.exists()
        else f"# Changelog\n\n## {MOD_VERSION}\n- Initial release.\n"
    )
    icon_bytes = generate_quiet_machines_icon_png(256)

    zip_path = out_dir / f"{MOD_AUTHOR}-{MOD_ID}-{MOD_VERSION}.zip"
    print(f"[4/4] Writing r2modman/Thunderstore zip: {zip_path}")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("README.md", readme_text)
        zf.writestr("CHANGELOG.md", changelog_text)
        zf.writestr("icon.png", icon_bytes)
        zf.write(pak_path, pak_filename)
        if lua_script_path.exists():
            zf.writestr("mod/enabled.txt", "true\n")
            zf.write(lua_script_path, "mod/Scripts/main.lua")

    print("\nBuild complete!")
    print(f"  PAK: {pak_path.resolve()}")
    print(f"  ZIP: {zip_path.resolve()}")


if __name__ == "__main__":
    main()
