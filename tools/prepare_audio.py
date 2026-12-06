"""Extract AIR Title BGM (MUSIC.PAK:trk07 夏影 -> 48 kbps Opus) and OP audio (AIR_OP_A_ZC.webm -> 40 kbps Opus)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from luca_pak import FILES_DIR, parse_pak

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
FFMPEG = Path(r"D:\codex\2026-09-06\g\work\libs\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe")
TEMP_DIR = ROOT / "probe/audio_src"
DEST_DIR = ROOT / "src/common"
STOP1_REP = ROOT / "reports/stop1"

TEMP_DIR.mkdir(parents=True, exist_ok=True)
DEST_DIR.mkdir(parents=True, exist_ok=True)
STOP1_REP.mkdir(parents=True, exist_ok=True)


def probe_duration_ms(path: Path) -> int:
    res = subprocess.run([str(FFMPEG), "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 0
    return round((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) * 1000)


def main():
    mpak = parse_pak(FILES_DIR / "music/MUSIC.PAK")
    trk07 = mpak["by_name"]["trk07"]
    trk07_ogg = TEMP_DIR / "trk07.ogg"
    with open(mpak["path"], "rb") as f:
        f.seek(trk07["offset"])
        trk07_ogg.write_bytes(f.read(trk07["size"]))

    tracks = [
        {
            "id": "title-bgm",
            "title": "夏影 -summer lights-",
            "archiveSource": "files/music/MUSIC.PAK: trk07 (id=100006)",
            "src": trk07_ogg,
            "dst": DEST_DIR / "title-bgm.opus",
            "bitrate": "48k",
        },
        {
            "id": "opening-bgm",
            "title": "鸟之诗 (AIR OP ZC)",
            "archiveSource": "files/movie/AIR_OP_A_ZC.webm",
            "src": FILES_DIR / "movie/AIR_OP_A_ZC.webm",
            "dst": DEST_DIR / "opening-bgm.opus",
            "bitrate": "40k",
        },
    ]

    report = []
    for tr in tracks:
        subprocess.run(
            [
                str(FFMPEG),
                "-y",
                "-i",
                str(tr["src"]),
                "-vn",
                "-c:a",
                "libopus",
                "-b:a",
                tr["bitrate"],
                "-vbr",
                "on",
                "-compression_level",
                "10",
                "-application",
                "audio",
                str(tr["dst"]),
            ],
            check=True,
            capture_output=True,
        )
        raw = tr["dst"].read_bytes()
        assert raw[:4] == b"OggS" and b"OpusHead" in raw[:64], f"Invalid Opus header in {tr['dst']}"
        dur_ms = probe_duration_ms(tr["dst"])
        report.append(
            {
                "id": tr["id"],
                "title": tr["title"],
                "archiveSource": tr["archiveSource"],
                "path": "/common/" + tr["dst"].name,
                "bitrate": tr["bitrate"],
                "durationMs": dur_ms,
                "sourceBytes": tr["src"].stat().st_size,
                "bytes": tr["dst"].stat().st_size,
            }
        )

    out = {"tracks": report, "totalBytes": sum(r["bytes"] for r in report)}
    (STOP1_REP / "audio.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), "utf-8")
    print("PREPARE_AUDIO_OK", json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
