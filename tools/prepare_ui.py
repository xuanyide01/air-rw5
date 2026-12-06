"""Build AIR REDMI Watch 5 UI assets & slice original PC title_menu / scenario_menu_zc buttons from SYSCG.PAK & PARTS.PAK."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from luca_pak import FILES_DIR, decode_pak_image, parse_pak

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
FFMPEG = Path(r"D:\codex\2026-09-06\g\work\libs\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe")
UI_DIR = ROOT / "src/common/ui"
BTN_DIR = UI_DIR / "btn"
COMMON_DIR = ROOT / "src/common"
STOP1_REP = ROOT / "reports/stop1"

UI_DIR.mkdir(parents=True, exist_ok=True)
BTN_DIR.mkdir(parents=True, exist_ok=True)
STOP1_REP.mkdir(parents=True, exist_ok=True)


def extract_standalone_air_logo() -> Image.Image:
    """Extract HD standalone AIR logo (without English subtitle) from AIR_OP_A_ZC.webm @ 35.0s."""
    op_frame = ROOT / "probe/air_logo_op.png"
    op_frame.parent.mkdir(parents=True, exist_ok=True)
    if not op_frame.exists():
        subprocess.run(
            [str(FFMPEG), "-y", "-ss", "35.0", "-i", str(FILES_DIR / "movie/AIR_OP_A_ZC.webm"), "-vframes", "1", str(op_frame)],
            check=True,
            capture_output=True,
        )
    im = Image.open(op_frame).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    # Upper AIR logo strictly above the English subtitle gap (rows 260..418)
    upper = arr[260:418, :, :]
    dist = 255.0 - upper.min(axis=2)
    ys, xs = np.where(dist > 20.0)
    y0, y1 = max(0, int(ys.min()) - 4), min(upper.shape[0], int(ys.max()) + 5)
    x0, x1 = max(0, int(xs.min()) - 6), min(upper.shape[1], int(xs.max()) + 7)
    patch = upper[y0:y1, x0:x1, :]
    d = 255.0 - patch.min(axis=2)
    alpha = np.clip((d - 12.0) / 96.0, 0.0, 1.0)
    fg = np.zeros((patch.shape[0], patch.shape[1], 4), dtype=np.uint8)
    safe_a = np.maximum(alpha, 1e-3)
    for c in range(3):
        unblended = (patch[:, :, c] - 255.0 * (1.0 - alpha)) / safe_a
        fg[:, :, c] = np.clip(unblended, 0.0, 255.0).astype(np.uint8)
    fg[:, :, 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(fg, "RGBA")


def make_circular_icon(bgcg: dict, out_path: Path) -> None:
    """Create 192x192 circular app icon compositing standalone AIR logo over BGCG:bg052 blue sky & clouds."""
    sky_im, _ = decode_pak_image(bgcg, bgcg["by_name"]["bg052"]["id"])
    sw, sh = sky_im.size
    side = min(sw, sh)
    sx0 = (sw - side) // 2
    sy0 = (sh - side) // 2
    sky = sky_im.convert("RGBA").crop((sx0, sy0, sx0 + side, sy0 + side)).resize((192, 192), Image.Resampling.LANCZOS)

    logo = extract_standalone_air_logo()
    lw, lh = logo.size
    target_w = 156
    target_h = max(1, round(lh * target_w / lw))
    logo_rs = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Soft white halo glow so black A/I/R & deep blue silhouette stand out cleanly over deep blue sky
    alpha_mask = logo_rs.getchannel("A")
    glow_layer = Image.new("RGBA", (target_w + 12, target_h + 12), (255, 255, 255, 0))
    solid_white = Image.new("RGBA", (target_w, target_h), (255, 255, 255, 240))
    glow_layer.paste(solid_white, (6, 6), alpha_mask)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(2.2))

    lx = (192 - target_w) // 2
    ly = (192 - target_h) // 2 - 2
    sky.alpha_composite(glow_layer, (lx - 6, ly - 6))
    sky.alpha_composite(logo_rs, (lx, ly))

    mask = Image.new("L", (192, 192), 0)
    ImageDraw.Draw(mask).ellipse((4, 4, 187, 187), fill=255)
    ring = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((4, 4, 187, 187), outline=(235, 248, 255, 235), width=4)
    out = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
    out.paste(sky, (0, 0), mask)
    out = Image.alpha_composite(out, ring)
    out.save(out_path, format="PNG", optimize=True)


def detect_column_spans(sheet: Image.Image, row_y0: int, row_y1: int, gap_thresh: int = 28) -> list[tuple[int, int]]:
    arr = np.asarray(sheet.convert("RGBA"))
    alpha_proj = arr[row_y0:row_y1, :, 3].max(axis=0)
    spans = []
    in_b = False
    st = 0
    for x, v in enumerate(alpha_proj):
        if v > 10 and not in_b:
            in_b = True
            st = x
        elif v <= 10 and in_b:
            if x - st >= 6:
                spans.append((st, x))
            in_b = False
    if in_b:
        spans.append((st, len(alpha_proj)))
    merged: list[tuple[int, int]] = []
    for s, e in spans:
        if merged and s - merged[-1][1] < gap_thresh:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return merged


def slice_original_buttons(syscg: dict, created: dict) -> None:
    """Slice original title_menu and scenario_menu_zc buttons into crisp watch-ready PNGs."""
    # 1. title_menu (1856x210): 3 rows x 9 columns:
    #    [newgame, selectstory, startair, load, options, manual, exit, gallery, music]
    tm_im, _ = decode_pak_image(syscg, syscg["by_name"]["title_menu"]["id"])
    row_h = tm_im.height // 3  # 70
    col_names = ["newgame", "selectstory", "startair", "load", "options", "manual", "exit", "gallery", "music"]
    spans = detect_column_spans(tm_im, row_h, row_h * 2, gap_thresh=28)
    assert len(spans) == len(col_names), f"Unexpected title_menu spans: {spans}"

    row_states = [(0, "disabled"), (1, "active"), (2, "normal")]
    for ci, name in enumerate(col_names):
        if name in ("manual", "exit"):
            continue
        x0, x1 = spans[ci]
        # Scale height from ~30px glyph height -> 22px high (proportional ~0.65x) on transparent 220x32 pill-less or fitted canvas
        for r_idx, st_name in row_states:
            cell = tm_im.crop((max(0, x0 - 4), r_idx * row_h, min(tm_im.width, x1 + 4), (r_idx + 1) * row_h))
            box = cell.getchannel("A").getbbox()
            if box:
                cell = cell.crop(box)
            # Resize preserving aspect to height=22px (max width 220px)
            target_h = 22
            target_w = max(1, round(cell.width * target_h / max(1, cell.height)))
            if target_w > 220:
                target_h = max(1, round(target_h * 220 / target_w))
                target_w = 220
            resized = cell.resize((target_w, target_h), Image.Resampling.LANCZOS)
            # Place centered on fixed 220x28 transparent canvas so QuickApp <image> needs zero per-button width math
            canvas = Image.new("RGBA", (220, 28), (0, 0, 0, 0))
            canvas.paste(resized, ((220 - target_w) // 2, (28 - target_h) // 2), resized)
            fn = f"{name}_{st_name}.png"
            out_p = BTN_DIR / fn
            canvas.save(out_p, format="PNG", optimize=True)
            created[f"btn/{fn}"] = {"source": f"SYSCG.PAK:title_menu[{name},{st_name}]", "size": [220, 28], "bytes": out_p.stat().st_size}

    # 2. scenario_menu_zc (1128x216): 3 rows x 4 columns: [dream, summer, air, hatsukoi]
    sm_im, _ = decode_pak_image(syscg, syscg["by_name"]["scenario_menu_zc"]["id"])
    srow_h = sm_im.height // 3  # 72
    s_names = ["dream", "summer", "air", "hatsukoi"]
    s_spans = detect_column_spans(sm_im, srow_h, srow_h * 2, gap_thresh=40)
    assert len(s_spans) == len(s_names), f"Unexpected scenario_menu_zc spans: {s_spans}"
    for ci, name in enumerate(s_names):
        x0, x1 = s_spans[ci]
        for r_idx, st_name in ((0, "disabled"), (1, "active")):
            cell = sm_im.crop((max(0, x0 - 4), r_idx * srow_h, min(sm_im.width, x1 + 4), (r_idx + 1) * srow_h))
            box = cell.getchannel("A").getbbox()
            if box:
                cell = cell.crop(box)
            target_h = 26
            target_w = max(1, round(cell.width * target_h / max(1, cell.height)))
            if target_w > 220:
                target_h = max(1, round(target_h * 220 / target_w))
                target_w = 220
            resized = cell.resize((target_w, target_h), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (220, 32), (0, 0, 0, 0))
            canvas.paste(resized, ((220 - target_w) // 2, (32 - target_h) // 2), resized)
            fn = f"story_{name}_{st_name}.png"
            out_p = BTN_DIR / fn
            canvas.save(out_p, format="PNG", optimize=True)
            created[f"btn/{fn}"] = {"source": f"SYSCG.PAK:scenario_menu_zc[{name},{st_name}]", "size": [220, 32], "bytes": out_p.stat().st_size}


def main():
    syscg = parse_pak(FILES_DIR / "image/SYSCG.PAK")
    bgcg = parse_pak(FILES_DIR / "image/BGCG.PAK")
    parts = parse_pak(FILES_DIR / "image/PARTS.PAK")
    created = {}

    # 1. 4-stage Title Art (title1a..title4a): zoom-crop centered 16:9 (768x432) for 1.67x larger crisp sky/logo/subtitle
    titles = {}
    for name in ("title1a", "title2a", "title3a", "title4a"):
        im, _ = decode_pak_image(syscg, syscg["by_name"][name]["id"])
        raw_rgb = im.convert("RGB")
        titles[name] = raw_rgb
        zoomed = raw_rgb.crop((256, 30, 1024, 462)).resize((432, 243), Image.Resampling.LANCZOS)
        p = UI_DIR / f"{name}.jpg"
        zoomed.save(p, format="JPEG", quality=92, optimize=True, progressive=False, subsampling=0)
        created[f"{name}.jpg"] = {"source": f"SYSCG.PAK:{name} (1.67x center crop 4:4:4 q92)", "size": [432, 243], "bytes": p.stat().st_size}

    # 2. Circular 192x192 app icon: standalone AIR logo over BGCG:bg052 blue sky & clouds
    logo_path = COMMON_DIR / "logo.png"
    make_circular_icon(bgcg, logo_path)
    created["logo.png"] = {"source": "BGCG.PAK:bg052 + AIR_OP_A_ZC standalone AIR logo", "size": [192, 192], "bytes": logo_path.stat().st_size}

    # 3. Title lower marble/paper background (432x271)
    t1 = titles["title1a"].convert("RGB")
    marble_band = t1.crop((0, 445, 1280, 680)).resize((432, 271), Image.Resampling.LANCZOS)
    lower_bg = Image.blend(marble_band, Image.new("RGB", (432, 271), (245, 250, 255)), 0.28)
    p_lower = UI_DIR / "title-lower-bg.jpg"
    lower_bg.save(p_lower, format="JPEG", quality=68, optimize=True, progressive=False, subsampling=2)
    created["title-lower-bg.jpg"] = {"source": "SYSCG.PAK:title1a bottom marble paper", "size": [432, 271], "bytes": p_lower.stat().st_size}

    # 4. Panel background (432x514) from SYSCG:scenario_bg
    scen_im, _ = decode_pak_image(syscg, syscg["by_name"]["scenario_bg"]["id"])
    crop_w = round(720 * 432 / 514)
    cx = (1280 - crop_w) // 2
    panel_src = scen_im.convert("RGB").crop((cx, 0, cx + crop_w, 720)).resize((432, 514), Image.Resampling.LANCZOS)
    panel_soft = Image.blend(panel_src, Image.new("RGB", (432, 514), (245, 250, 255)), 0.78)
    p_panel = UI_DIR / "panel-bg.jpg"
    panel_soft.save(p_panel, format="JPEG", quality=62, optimize=True, progressive=False, subsampling=2)
    created["panel-bg.jpg"] = {"source": "SYSCG.PAK:scenario_bg soft sky wash", "size": [432, 514], "bytes": p_panel.stat().st_size}

    # 5. Dialogue panel background (432x271)
    mwin, _ = decode_pak_image(parts, parts["by_name"]["MWIN1280_1"]["id"])
    dlg = Image.new("RGBA", (432, 271), (246, 250, 255, 245))
    draw = ImageDraw.Draw(dlg)
    draw.rectangle((0, 0, 432, 4), fill=(58, 134, 214, 255))
    draw.rectangle((0, 4, 432, 44), fill=(230, 242, 254, 250))
    draw.line((16, 44, 416, 44), fill=(168, 206, 242, 220), width=1)
    sheen = mwin.resize((432, 40), Image.Resampling.BILINEAR)
    dlg.paste(sheen, (0, 4), sheen)
    draw.line((20, 212, 412, 212), fill=(188, 216, 242, 200), width=1)
    p_dlg = UI_DIR / "dialogue-bg.png"
    dlg.save(p_dlg, format="PNG", optimize=True)
    created["dialogue-bg.png"] = {"source": "PARTS.PAK:MWIN1280_1 + AIR sky-blue header", "size": [432, 271], "bytes": p_dlg.stat().st_size}

    # 6. Choice bar (360x56) from PARTS.PAK:SELWIN
    selwin, _ = decode_pak_image(parts, parts["by_name"]["SELWIN"]["id"])
    sel_row = selwin.crop((0, 74, 1280, 148)).resize((360, 56), Image.Resampling.LANCZOS)
    p_sel = UI_DIR / "choice-bar.png"
    sel_row.save(p_sel, format="PNG", optimize=True)
    created["choice-bar.png"] = {"source": "PARTS.PAK:SELWIN", "size": [360, 56], "bytes": p_sel.stat().st_size}

    # 7. Title arrow icon
    arrow, _ = decode_pak_image(syscg, syscg["by_name"]["title_arrow"]["id"])
    abox = arrow.getchannel("A").getbbox()
    if abox:
        arrow = arrow.crop(abox)
    arrow.thumbnail((28, 28), Image.Resampling.LANCZOS)
    p_arr = UI_DIR / "title-arrow.png"
    arrow.save(p_arr, format="PNG", optimize=True)
    created["title-arrow.png"] = {"source": "SYSCG.PAK:title_arrow", "size": list(arrow.size), "bytes": p_arr.stat().st_size}

    # 8. Original PC Title & Scenario Buttons
    slice_original_buttons(syscg, created)

    rep = {"files": created, "totalBytes": sum(v["bytes"] for v in created.values())}
    (STOP1_REP / "ui.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), "utf-8")
    print("PREPARE_UI_OK", json.dumps({"count": len(created), "totalBytes": rep["totalBytes"]}))


if __name__ == "__main__":
    main()
