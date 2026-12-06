"""Extract AIR Chinese OP (AIR_OP_A_ZC.webm) into deduplicated 384x216 @ 6fps keyframe JPEGs + cue timeline."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from luca_pak import FILES_DIR

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
FFMPEG = Path(r"D:\codex\2026-09-06\g\work\libs\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe")
OP_WEBM = FILES_DIR / "movie/AIR_OP_A_ZC.webm"

RAW_DIR = ROOT / "probe/opening_raw_6fps"
DEST_DIR = ROOT / "src/common/opening"
CONV_DIR = ROOT / "converted/opening"
STOP1_REP = ROOT / "reports/stop1"

for d in (RAW_DIR, DEST_DIR, CONV_DIR, STOP1_REP):
    d.mkdir(parents=True, exist_ok=True)

FPS = 6
WIDTH = 432
HEIGHT = 243
JPEG_QUALITY = 62
LOGO_JPEG_QUALITY = 92
MAE_GLOBAL_THRESH = 1.1
MAE_BLOCK_THRESH = 4.0


def block_diff_metrics(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    diff = np.abs(a - b)
    global_mae = float(diff.mean())
    # 16x9 grid block max MAE at full 432x243 resolution so centered logos (e.g. Key) never stay blurry
    bh, bw = diff.shape[0] // 9, diff.shape[1] // 16
    grid = diff[: bh * 9, : bw * 16].reshape(9, bh, 16, bw, 3)
    block_maes = grid.mean(axis=(1, 3, 4))
    return global_mae, float(block_maes.max())


def is_logo_or_card_frame(arr: np.ndarray) -> bool:
    sub = arr[24:219, :, :]
    return float((sub.min(axis=2) >= 248).mean()) >= 0.85


def main():
    for old in list(RAW_DIR.glob("*.png")) + [p for p in DEST_DIR.rglob("*") if p.is_file()]:
        old.unlink()

    probe = subprocess.run([str(FFMPEG), "-i", str(OP_WEBM)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", probe.stderr)
    duration_s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 188.56
    duration_ms = round(duration_s * 1000)

    subprocess.run(
        [
            str(FFMPEG),
            "-y",
            "-i",
            str(OP_WEBM),
            "-vf",
            f"fps={FPS},scale={WIDTH}:{HEIGHT}:flags=lanczos",
            str(RAW_DIR / "f_%04d.png"),
        ],
        check=True,
        capture_output=True,
    )

    raw_frames = sorted(RAW_DIR.glob("f_*.png"))
    total_bytes = 0
    keyframes = []
    cues = []  # [atMs, keyframeIndex]

    prev_arr: np.ndarray | None = None
    kf_idx = -1
    skipped = 0

    for i, fp in enumerate(raw_frames):
        at_ms = round(i * 1000 / FPS)
        with Image.open(fp) as im:
            rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.int16)
            keep = False
            if prev_arr is None:
                keep = True
            else:
                g_mae, b_max = block_diff_metrics(arr, prev_arr)
                if g_mae >= MAE_GLOBAL_THRESH or b_max >= MAE_BLOCK_THRESH:
                    keep = True

            if keep:
                kf_idx += 1
                rel = f"{kf_idx // 48:02d}/{kf_idx % 48:02d}.jpg"
                out_p = DEST_DIR / rel
                out_p.parent.mkdir(parents=True, exist_ok=True)
                logo_card = is_logo_or_card_frame(arr)
                q = LOGO_JPEG_QUALITY if logo_card else JPEG_QUALITY
                sub = 0 if logo_card else 2
                rgb.save(out_p, format="JPEG", optimize=True, quality=q, progressive=False, subsampling=sub)
                sz = out_p.stat().st_size
                total_bytes += sz
                keyframes.append({"index": kf_idx, "sourceFrame": i, "atMs": at_ms, "src": "/common/opening/" + rel, "bytes": sz})
                cues.append([at_ms, kf_idx])
                prev_arr = arr
            else:
                skipped += 1

    timeline = {
        "sourceArchive": "files/movie/AIR_OP_A_ZC.webm",
        "method": "deduplicated-keyframes-cue-sync",
        "fps": FPS,
        "width": WIDTH,
        "height": HEIGHT,
        "durationMs": duration_ms,
        "sampledFrames": len(raw_frames),
        "keyframeCount": len(keyframes),
        "skippedStaticFrames": skipped,
        "totalBytes": total_bytes,
        "jpegQuality": JPEG_QUALITY,
        "cues": cues,
        "frames": keyframes,
    }
    (CONV_DIR / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), "utf-8")

    opening_js = f"""// AIR Chinese OP movie cue-synced timeline (AIR_OP_A_ZC.webm, {WIDTH}x{HEIGHT} deduplicated keyframes @ {FPS}fps).
export const OPENING_DURATION = {duration_ms};
export const OPENING_FRAMES = {len(keyframes)};
export const OPENING_FPS = {FPS};
export const OPENING_CUES = {json.dumps(cues, separators=(",", ":"))};

export function framePath(kfIndex) {{
  const dir = ('0' + Math.floor(kfIndex / 48)).slice(-2);
  const file = ('0' + (kfIndex % 48)).slice(-2);
  return '/common/opening/' + dir + '/' + file + '.jpg';
}}

export function cueIndexAt(elapsedMs) {{
  let lo = 0;
  let hi = OPENING_CUES.length - 1;
  let ans = 0;
  while (lo <= hi) {{
    const mid = (lo + hi) >> 1;
    if (OPENING_CUES[mid][0] <= elapsedMs) {{
      ans = mid;
      lo = mid + 1;
    }} else {{
      hi = mid - 1;
    }}
  }}
  return ans;
}}

export function makeOpeningClock(schedule, cancel, now, draw, done) {{
  let timer = null;
  let elapsed = 0;
  let started = 0;
  let running = false;
  let lastCue = -1;
  let generation = 0;

  function show() {{
    const ci = cueIndexAt(elapsed);
    if (ci === lastCue) return ci;
    lastCue = ci;
    const kf = OPENING_CUES[ci] ? OPENING_CUES[ci][1] : 0;
    draw(framePath(kf), 0, 0, kf);
    return ci;
  }}

  function position() {{
    return Math.min(OPENING_DURATION, elapsed + (running ? Math.max(0, now() - started) : 0));
  }}

  function pause() {{
    elapsed = position();
    running = false;
    generation++;
    if (timer !== null) cancel(timer);
    timer = null;
  }}

  function tick() {{
    if (!running) return;
    timer = null;
    elapsed = position();
    started = now();
    if (elapsed >= OPENING_DURATION) {{
      running = false;
      generation++;
      done();
      return;
    }}
    const ci = show();
    const nextCue = OPENING_CUES[ci + 1];
    const due = nextCue ? nextCue[0] : OPENING_DURATION;
    const token = generation;
    timer = schedule(() => {{
      if (token === generation && running) tick();
    }}, Math.max(16, Math.ceil(due - elapsed)));
  }}

  return {{
    reset() {{
      pause();
      elapsed = 0;
      lastCue = -1;
      show();
    }},
    resume() {{
      if (running) return;
      running = true;
      started = now();
      tick();
    }},
    pause,
    position,
    stop() {{
      pause();
      elapsed = 0;
      lastCue = -1;
    }},
  }};
}}
"""
    (ROOT / "src/common/opening.js").write_text(opening_js, "utf-8")
    summary = {k: v for k, v in timeline.items() if k not in ("frames", "cues")}
    (STOP1_REP / "opening.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), "utf-8")
    print("PREPARE_OPENING_OK", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
