"""Export all referenced AIR BGCG/EVENTCG/OTHCG (432x286 bounding box JPEG q22) and CHARCG (cropped RGBA PNG)."""
from __future__ import annotations

import concurrent.futures
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from luca_pak import FILES_DIR, decode_pak_image, parse_pak

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
PROBE = ROOT / "probe"
DEST_ROOT = ROOT / "src"
STOP1_REP = ROOT / "reports/stop1"
STOP1_REP.mkdir(parents=True, exist_ok=True)

SCENE_BOX = (432, 286)
JPEG_QUALITY = 58
SPRITE_PALETTE_COLORS = 256  # 256-color RGBA palette without dither keeps cel-shaded skin/hair clean


def quantize_rgba_palette(im: Image.Image, colors: int = SPRITE_PALETTE_COLORS) -> Image.Image:
    return im.convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)


def _export_batch(batch: list[dict]) -> list[dict]:
    pak_cache: dict[str, dict] = {}
    img_cache: dict[str, dict] = {}
    results = []
    charcg_boxes = json.loads((PROBE / "charcg_boxes_v2.json").read_text("utf-8"))

    for item in batch:
        pak_key = item["pak"]
        if pak_key not in pak_cache:
            pak_cache[pak_key] = parse_pak(FILES_DIR / "image" / f"{pak_key}.PAK")
            img_cache[pak_key] = {}
        im, _info = decode_pak_image(pak_cache[pak_key], item["id"], img_cache[pak_key])
        out_path = DEST_ROOT / item["rel"].lstrip("/")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if pak_key == "CHARCG":
            meta = charcg_boxes[item["name"]]
            bx0, by0, bx1, by1 = meta["bbox"]
            ww, wh = meta["watchW"], meta["watchH"]
            cropped = im.crop((bx0, by0, bx1, by1)).resize((ww, wh), Image.Resampling.LANCZOS)
            cropped = quantize_rgba_palette(cropped, SPRITE_PALETTE_COLORS)
            cropped.save(out_path, format="PNG", optimize=True, compress_level=9)
            w, h = cropped.size
        else:
            im.thumbnail(SCENE_BOX, Image.Resampling.LANCZOS)
            bg = Image.new("RGB", im.size, (0, 0, 0))
            if im.mode == "RGBA":
                bg.paste(im, mask=im.getchannel("A"))
            else:
                bg.paste(im)
            bg.save(out_path, format="JPEG", quality=JPEG_QUALITY, optimize=True, progressive=False, subsampling=2)
            w, h = bg.size

        results.append(
            {
                "pak": pak_key,
                "id": item["id"],
                "name": item["name"],
                "rel": item["rel"],
                "size": [w, h],
                "bytes": out_path.stat().st_size,
            }
        )
    return results


def main():
    plan = json.loads((PROBE / "export_plan.json").read_text("utf-8"))
    # Clean old generated images
    img_dir = DEST_ROOT / "common/images"
    if img_dir.exists():
        for p in img_dir.rglob("*"):
            if p.is_file():
                p.unlink()
    img_dir.mkdir(parents=True, exist_ok=True)

    # Create solid black & white backdrops (432x243)
    for name, color in (("bg_black.jpg", (0, 0, 0)), ("bg_white.jpg", (255, 255, 255))):
        p = img_dir / name
        Image.new("RGB", (432, 243), color).save(p, format="JPEG", quality=JPEG_QUALITY, optimize=True, progressive=False)

    all_items = plan["bg"] + plan["cg"] + plan["oth"] + plan["sp"]
    # Group by (pak, parent_id) or simple chunks per pak to maximize diff-parent cache hit rate
    by_pak = {k: [] for k in ("BGCG", "EVENTCG", "OTHCG", "CHARCG")}
    for it in all_items:
        by_pak[it["pak"]].append(it)

    batches = []
    for pk, items in by_pak.items():
        if pk == "CHARCG":
            # Split CHARCG into 6 batches preserving contiguous character prefix groups
            n = max(1, (len(items) + 5) // 6)
            for i in range(0, len(items), n):
                batches.append(items[i : i + n])
        else:
            n = max(1, (len(items) + 1) // 2)
            for i in range(0, len(items), n):
                batches.append(items[i : i + n])

    records = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
        for res in pool.map(_export_batch, batches):
            records.extend(res)

    by_cat = {}
    for pk in ("BGCG", "EVENTCG", "OTHCG", "CHARCG"):
        sub = [r for r in records if r["pak"] == pk]
        by_cat[pk] = {
            "count": len(sub),
            "bytes": sum(r["bytes"] for r in sub),
            "maxSize": [max((r["size"][0] for r in sub), default=0), max((r["size"][1] for r in sub), default=0)],
        }

    special_bytes = sum((img_dir / fn).stat().st_size for fn in ("bg_black.jpg", "bg_white.jpg"))
    rep = {
        "sceneBox": list(SCENE_BOX),
        "jpegQuality": JPEG_QUALITY,
        "spritePaletteColors": SPRITE_PALETTE_COLORS,
        "specialBackdropsBytes": special_bytes,
        "categories": by_cat,
        "totalImages": len(records) + 2,
        "totalBytes": sum(r["bytes"] for r in records) + special_bytes,
    }
    (STOP1_REP / "images.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), "utf-8")
    print("PREPARE_IMAGES_OK", json.dumps(rep, ensure_ascii=False))


if __name__ == "__main__":
    main()
