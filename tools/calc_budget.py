"""Compute Stop 1 package budget & memory footprint reports."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
SRC_COMMON = ROOT / "src/common"
REPORTS = ROOT / "reports"
CAP_BYTES = 25_000_000
ENTRY_CAP = 4_100


def dir_stats(p: Path) -> tuple[int, int]:
    if not p.exists():
        return 0, 0
    files = [x for x in p.rglob("*") if x.is_file()]
    return len(files), sum(x.stat().st_size for x in files)


def main():
    img_rep = json.loads((REPORTS / "stop1/images.json").read_text("utf-8"))
    ui_rep = json.loads((REPORTS / "stop1/ui.json").read_text("utf-8"))
    aud_rep = json.loads((REPORTS / "stop1/audio.json").read_text("utf-8"))
    op_rep = json.loads((REPORTS / "stop1/opening.json").read_text("utf-8"))
    font_rep = json.loads((REPORTS / "stop1/text-font.json").read_text("utf-8"))
    pack_rep = json.loads((REPORTS / "stop1/story-pack.json").read_text("utf-8"))

    # Count entries & bytes under src/common
    bg_cnt = img_rep["categories"]["BGCG"]["count"] + 2
    bg_bytes = img_rep["categories"]["BGCG"]["bytes"] + img_rep["specialBackdropsBytes"]
    cg_cnt = img_rep["categories"]["EVENTCG"]["count"]
    cg_bytes = img_rep["categories"]["EVENTCG"]["bytes"]
    oth_cnt = img_rep["categories"]["OTHCG"]["count"]
    oth_bytes = img_rep["categories"]["OTHCG"]["bytes"]
    sp_cnt = img_rep["categories"]["CHARCG"]["count"]
    sp_bytes = img_rep["categories"]["CHARCG"]["bytes"]

    ui_cnt = len(ui_rep["files"])
    ui_bytes = ui_rep["totalBytes"]

    op_cnt = op_rep.get("keyframeCount", op_rep.get("frameCount", 0)) + 1  # + opening.js
    op_audio_bytes = next(t["bytes"] for t in aud_rep["tracks"] if t["id"] == "opening-bgm")
    title_audio_bytes = next(t["bytes"] for t in aud_rep["tracks"] if t["id"] == "title-bgm")
    op_total_bytes = op_rep["totalBytes"] + op_audio_bytes + (SRC_COMMON / "opening.js").stat().st_size

    story_cnt = pack_rep["chunks"] + 2  # + graph.js + gallery.txt
    story_bytes = pack_rep["totalBytes"] + (SRC_COMMON / "graph.js").stat().st_size + (SRC_COMMON / "gallery.txt").stat().st_size

    font_bytes = font_rep["fontBytes"]

    # Overhead for JS bundle, manifest, zip central directory, RPK signature (~250 KiB margin)
    code_overhead = 250_000
    total_raw_bytes = (
        bg_bytes
        + cg_bytes
        + oth_bytes
        + sp_bytes
        + ui_bytes
        + story_bytes
        + font_bytes
        + title_audio_bytes
        + op_total_bytes
        + code_overhead
    )
    total_entries = bg_cnt + cg_cnt + oth_cnt + sp_cnt + ui_cnt + op_cnt + story_cnt + 15

    budget = {
        "capBytes": CAP_BYTES,
        "entryCap": ENTRY_CAP,
        "breakdown": {
            "backgrounds_BGCG": {"count": bg_cnt, "bytes": bg_bytes},
            "eventCGs_EVENTCG": {"count": cg_cnt, "bytes": cg_bytes},
            "otherCGs_OTHCG": {"count": oth_cnt, "bytes": oth_bytes},
            "sprites_CHARCG": {"count": sp_cnt, "bytes": sp_bytes},
            "uiAssets": {"count": ui_cnt, "bytes": ui_bytes},
            "storyAndGraph": {"count": story_cnt, "bytes": story_bytes},
            "subsetFont": {"count": 1, "bytes": font_bytes},
            "titleBgm_trk07": {"count": 1, "bytes": title_audio_bytes},
            "openingVideoAndAudio": {"count": op_cnt + 1, "bytes": op_total_bytes},
            "excluded_MANUAL_SE_VOICE": {"count": 0, "bytes": 0},
            "estimatedCodeAndZipOverhead": {"bytes": code_overhead},
        },
        "estimatedRawTotalBytes": total_raw_bytes,
        "estimatedTotalBytes": total_raw_bytes,
        "estimatedEntries": total_entries,
        "withinEntryCap": total_entries <= ENTRY_CAP,
        "degradeOrderIfExceeded": [
            "1. OP frames (6fps 384x216 q52 -> q44 / 5fps)",
            "2. CG/BG JPEG quality (q58 -> q48)",
            "3. Sprite palette quantization (256-color -> 128-color RGBA palette)",
        ],
    }
    (REPORTS / "budget.json").write_text(json.dumps(budget, ensure_ascii=False, indent=2), "utf-8")

    # Compute memory report: max single decoded RGBA image, worst-case simultaneous scene (1 bg + 2 sprites + dialogue-bg)
    max_img = {"path": "", "w": 0, "h": 0, "rgbaBytes": 0}
    max_sprite = {"path": "", "w": 0, "h": 0, "rgbaBytes": 0}
    max_bg = {"path": "", "w": 0, "h": 0, "rgbaBytes": 0}
    for p in (SRC_COMMON / "images").rglob("*"):
        if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
            with Image.open(p) as im:
                sz = im.width * im.height * 4
                rel = str(p.relative_to(ROOT / "src"))
                if sz > max_img["rgbaBytes"]:
                    max_img = {"path": rel, "w": im.width, "h": im.height, "rgbaBytes": sz}
                if "/sp/" in rel.replace("\\", "/") and sz > max_sprite["rgbaBytes"]:
                    max_sprite = {"path": rel, "w": im.width, "h": im.height, "rgbaBytes": sz}
                if "/sp/" not in rel.replace("\\", "/") and sz > max_bg["rgbaBytes"]:
                    max_bg = {"path": rel, "w": im.width, "h": im.height, "rgbaBytes": sz}

    for p in (SRC_COMMON / "ui").rglob("*"):
        if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
            with Image.open(p) as im:
                sz = im.width * im.height * 4
                if sz > max_img["rgbaBytes"]:
                    max_img = {"path": str(p.relative_to(ROOT / "src")), "w": im.width, "h": im.height, "rgbaBytes": sz}

    peak_scene_rgba = max_bg["rgbaBytes"] + 2 * max_sprite["rgbaBytes"] + 432 * 271 * 4
    memory = {
        "deviceRamBytes": 128 * 1024 * 1024,
        "maxDecodedImage": max_img,
        "maxDecodedSceneOrBg": max_bg,
        "maxDecodedSprite": max_sprite,
        "worstCaseActiveTexturesRGBA": peak_scene_rgba,
        "maxStoryChunkBytes": pack_rep["maxChunkBytes"],
        "chunkCapBytes": pack_rep["chunkCapBytes"],
        "graphJsBytes": (SRC_COMMON / "graph.js").stat().st_size,
        "openingJsBytes": (SRC_COMMON / "opening.js").stat().st_size,
        "fontBytes": font_bytes,
        "estimatedPeakWorkingSetMB": round((peak_scene_rgba + font_bytes + pack_rep["maxChunkBytes"] + 8 * 1024 * 1024) / (1024 * 1024), 2),
    }
    (REPORTS / "memory.json").write_text(json.dumps(memory, ensure_ascii=False, indent=2), "utf-8")
    print("BUDGET_OK", json.dumps({"estBytes": total_raw_bytes, "cap": CAP_BYTES, "headroom": CAP_BYTES - total_raw_bytes, "entries": total_entries, "peakMB": memory["estimatedPeakWorkingSetMB"]}))


if __name__ == "__main__":
    main()
