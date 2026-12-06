"""LucaSystem PAK archive reader, CZ0/CZ1/CZ3/CZ4 image decoder, diff-parent compositor, and AIR opcode extractor."""
from __future__ import annotations

import re
import struct
from array import array
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

AIR_DIR = Path(r"G:\SteamLibrary\steamapps\common\AIR")
FILES_DIR = AIR_DIR / "files"


def parse_pak(path: Path) -> dict[str, Any]:
    """Parse a LucaSystem PAK archive header, entry directory, name table, and optional diff-parent table."""
    with open(path, "rb") as f:
        hdr0 = f.read(36)
        h = struct.unpack("<9I", hdr0)
        hdr_size, count, id_start, block_size = h[:4]
        f.seek(0)
        buf = f.read(hdr_size)

    fsize = path.stat().st_size
    p = 32
    expected_first_blk = hdr_size // block_size
    while p < min(256, len(buf) - 4) and struct.unpack_from("<I", buf, p)[0] != expected_first_blk:
        p += 4
    if p >= min(256, len(buf) - 4):
        raise ValueError(f"PAK directory start not found in {path}")

    dir_end = p + count * 8
    name_ofs = struct.unpack_from("<I", buf, p - 4)[0] if p >= 36 else 0
    names_raw: list[bytes] = []
    if dir_end <= name_ofs < hdr_size:
        names_raw = buf[name_ofs:].split(b"\0")

    # Detect diff-parent uint16[count] table if present after names
    parent_ids = [0] * count
    if name_ofs:
        # Compute end of first `count` null-terminated names
        pos = name_ofs
        for _ in range(count):
            z = buf.find(b"\0", pos)
            if z == -1:
                pos = hdr_size
                break
            pos = z + 1
        # Scan aligned region after names for the uint16[count] diff-parent table:
        # Must satisfy tbl[0] == 0, non-zero entries in [id_start, id_start+count),
        # no self-loops, and every parent itself has parent == 0 (or pick max valid nonzero + root-parent count).
        best_tbl = None
        best_score = (0, 0)
        for off in range(pos, hdr_size - count * 2 + 1, 2):
            tbl = struct.unpack_from(f"<{count}H", buf, off)
            if tbl[0] != 0:
                continue
            nz = [x for x in tbl if x != 0]
            if not nz:
                continue
            if all(id_start <= x < id_start + count for x in nz) and all(
                tbl[i] != id_start + i for i in range(count) if tbl[i] != 0
            ):
                root_parents = sum(1 for x in nz if tbl[x - id_start] == 0)
                if root_parents == len(nz) and (len(nz), -off) > best_score:
                    best_score = (len(nz), -off)
                    best_tbl = list(tbl)
        if best_tbl is not None:
            parent_ids = best_tbl

    entries: list[dict[str, Any]] = []
    for i in range(count):
        blk, sz = struct.unpack_from("<II", buf, p + i * 8)
        ofs = blk * block_size
        if sz and (ofs < hdr_size or ofs + sz > fsize):
            raise ValueError(f"Entry out of bounds in {path.name}: idx={i} ofs={ofs} sz={sz}")
        if i < len(names_raw) and names_raw[i]:
            try:
                name = names_raw[i].decode("utf-8")
            except UnicodeDecodeError:
                name = names_raw[i].decode("cp932", errors="replace")
        else:
            name = str(id_start + i)
        entries.append(
            {
                "index": i,
                "id": id_start + i,
                "name": name,
                "offset": ofs,
                "size": sz,
                "parent_id": parent_ids[i],
            }
        )

    return {
        "path": str(path),
        "header_size": hdr_size,
        "count": count,
        "id_start": id_start,
        "block_size": block_size,
        "entries": entries,
        "by_id": {e["id"]: e for e in entries},
        "by_name": {e["name"]: e for e in entries},
    }


def _lzw_decode(data: bytes, offset: int) -> bytes:
    count = struct.unpack_from("<I", data, offset)[0]
    blocks = [struct.unpack_from("<II", data, offset + 4 + i * 8) for i in range(count)]
    p = offset + 4 + 8 * count
    chunks: list[bytearray] = []
    for codesize, _rawsize in blocks:
        codes = array("H")
        codes.frombytes(data[p : p + 2 * codesize])
        p += 2 * codesize
        table = [bytes([i]) for i in range(256)]
        prev = table[codes[0]]
        result = bytearray()
        for code in codes:
            if code < len(table):
                entry = table[code]
            elif code == len(table):
                entry = prev + prev[:1]
            else:
                raise ValueError(f"Invalid LZW code {code} >= {len(table)}")
            result.extend(entry)
            table.append(prev + entry[:1])
            prev = entry
        chunks.append(result)
    return b"".join(chunks)


def parse_cz_header(raw: bytes) -> dict[str, Any]:
    magic, hdr_len, w, h, bits = struct.unpack_from("<4sIHHH", raw, 0)
    extra = struct.unpack_from(f"<{(hdr_len - 14) // 2}H", raw, 14) if hdr_len >= 16 else ()
    # Layout of extra when hdr_len == 36 (11 u16s):
    # (type, ofs_x, ofs_y, crop_w, crop_h, canvas_w, canvas_h, anchor_x, anchor_y, 0, 0)
    # When hdr_len == 28 (7 u16s):
    # (type, ofs_x, ofs_y, crop_w, crop_h, canvas_w, canvas_h)
    return {
        "magic": magic[:3].decode("ascii", errors="replace"),
        "hdr_len": hdr_len,
        "w": w,
        "h": h,
        "bits": bits,
        "ofs_x": extra[1] if len(extra) > 2 else 0,
        "ofs_y": extra[2] if len(extra) > 2 else 0,
        "canvas_w": extra[5] if len(extra) > 6 else w,
        "canvas_h": extra[6] if len(extra) > 6 else h,
        "anchor_x": extra[7] if len(extra) > 8 else None,
        "anchor_y": extra[8] if len(extra) > 8 else None,
    }


def decode_cz(raw: bytes) -> tuple[Image.Image, dict[str, Any]]:
    """Decode a single CZ0/CZ1/CZ3/CZ4 image buffer without parent compositing."""
    info = parse_cz_header(raw)
    magic = info["magic"]
    n = info["hdr_len"]
    w = info["w"]
    h = info["h"]
    bits = info["bits"]

    if magic == "CZ0":
        img = Image.frombytes("RGBA", (w, h), raw[n : n + w * h * 4])
        return img, info

    if magic == "CZ1":
        if bits == 32:
            dec = _lzw_decode(raw, n)
            img = Image.frombytes("RGBA", (w, h), dec[: w * h * 4])
            return img, info
        elif bits in (8, 248):
            pal = np.frombuffer(raw[n : n + 1024], dtype=np.uint8).reshape(256, 4)
            idx = np.frombuffer(_lzw_decode(raw, n + 1024), dtype=np.uint8)[: w * h].reshape(h, w)
            rgba = pal[idx]
            return Image.fromarray(rgba, "RGBA"), info
        else:
            raise ValueError(f"Unsupported CZ1 bpp={bits}")

    if magic == "CZ3":
        dec = _lzw_decode(raw, n)
        bpp = bits // 8
        pixels = np.frombuffer(dec, dtype=np.uint8).reshape(h, w, bpp).copy()
        block = (h + 2) // 3
        for s in range(0, h, block):
            pixels[s : s + block] = np.cumsum(pixels[s : s + block], axis=0, dtype=np.uint32).astype(np.uint8)
        mode = "RGBA" if bpp == 4 else "RGB"
        return Image.fromarray(pixels, mode).convert("RGBA"), info

    if magic == "CZ4":
        dec = _lzw_decode(raw, n)
        rgb = np.frombuffer(dec[: w * h * 3], dtype=np.uint8).reshape(h, w, 3).copy()
        alpha = np.frombuffer(dec[w * h * 3 :], dtype=np.uint8).reshape(h, w, 1).copy()
        block = (h + 2) // 3
        for s in range(0, h, block):
            rgb[s : s + block] = np.cumsum(rgb[s : s + block], axis=0, dtype=np.uint32).astype(np.uint8)
            alpha[s : s + block] = np.cumsum(alpha[s : s + block], axis=0, dtype=np.uint32).astype(np.uint8)
        rgba = np.concatenate([rgb, alpha], axis=2)
        return Image.fromarray(rgba, "RGBA"), info

    raise ValueError(f"Unsupported CZ magic: {magic}")


def decode_pak_image(pak: dict[str, Any], entry_id: int, cache: dict[int, tuple[Image.Image, dict[str, Any]]] | None = None) -> tuple[Image.Image, dict[str, Any]]:
    """Decode an entry from a parsed image PAK, recursively compositing onto its diff parent if parent_id != 0."""
    if cache is not None and entry_id in cache:
        im, info = cache[entry_id]
        return im.copy(), info

    entry = pak["by_id"][entry_id]
    with open(pak["path"], "rb") as f:
        f.seek(entry["offset"])
        raw = f.read(entry["size"])

    patch_im, info = decode_cz(raw)
    pid = entry["parent_id"]
    if pid and pid != entry_id:
        parent_im, p_info = decode_pak_image(pak, pid, cache)
        cw = max(info["canvas_w"], parent_im.width)
        ch = max(info["canvas_h"], parent_im.height)
        if parent_im.size != (cw, ch):
            base = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            base.paste(parent_im, (p_info["ofs_x"], p_info["ofs_y"]) if parent_im.size != (cw, ch) else (0, 0))
        else:
            base = parent_im.copy()
        layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        layer.paste(patch_im, (info["ofs_x"], info["ofs_y"]))
        composed = Image.alpha_composite(base, layer)
        out_info = dict(info)
        out_info["composed_from"] = pid
        out_info["canvas_w"] = cw
        out_info["canvas_h"] = ch
        if cache is not None:
            cache[entry_id] = (composed.copy(), out_info)
        return composed, out_info

    # Standalone image: if ofs_x/ofs_y non-zero and canvas_w/h > patch size, place on full canvas!
    cw = info["canvas_w"] or patch_im.width
    ch = info["canvas_h"] or patch_im.height
    if (info["ofs_x"] or info["ofs_y"]) and (patch_im.width != cw or patch_im.height != ch):
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.paste(patch_im, (info["ofs_x"], info["ofs_y"]))
        if cache is not None:
            cache[entry_id] = (canvas.copy(), info)
        return canvas, info

    if cache is not None:
        cache[entry_id] = (patch_im.copy(), info)
    return patch_im, info


def load_opcodes(exe_path: Path = AIR_DIR / "AIR.exe") -> list[str]:
    """Read the 139 LucaSystem opcode names from AIR.exe (read-only byte scan, never executes)."""
    exe = exe_path.read_bytes()
    p = exe.index(b"EQU\0")
    ops: list[str] = []
    while True:
        z = exe.index(0, p)
        s = exe[p:z].decode("ascii", errors="replace")
        if not re.fullmatch(r"[A-Z][A-Z0-9_]+", s):
            break
        ops.append(s)
        p = z
        while exe[p] == 0:
            p += 1
    return ops


def parse_script_commands(blob: bytes, ops: list[str]) -> list[dict[str, Any]]:
    """Decode binary Seen script into raw instruction list with byte offsets."""
    p = 0
    out: list[dict[str, Any]] = []
    while p < len(blob):
        n, op_id, flag = struct.unpack_from("<HBB", blob, p)
        if n < 4 or p + n > len(blob):
            raise ValueError(f"Bad command at {p}: len={n} total={len(blob)}")
        out.append(
            {
                "ofs": p,
                "len": n,
                "op_id": op_id,
                "op": ops[op_id] if op_id < len(ops) else f"OP_{op_id}",
                "flag": flag,
                "payload": blob[p + 4 : p + n],
            }
        )
        p += (n + 1) // 2 * 2
    return out


def read_lang_strings(payload: bytes, offset: int, count: int = 3) -> tuple[list[str], int]:
    """Decode length-prefixed multilingual strings (JP, EN, ZH-CN) inside MESSAGE/SELECT."""
    strings: list[str] = []
    off = offset
    for _ in range(count):
        if off + 2 > len(payload):
            break
        ln = struct.unpack_from("<h", payload, off)[0]
        off += 2
        if ln > 0:
            strings.append(payload[off : off + ln * 2].decode("utf-16le", errors="replace"))
            off += ln * 2 + 2
        elif ln < 0:
            blen = -ln
            strings.append(payload[off : off + blen].decode("cp1252", errors="replace"))
            off += blen + 1
        else:
            strings.append("")
            off += 2
    return strings, off
