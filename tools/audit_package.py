"""Audit the signed AIR Watch 5 RPK against all packaging, asset, signature, font, and audio specs."""
import io
import json
import sys
import zipfile
from pathlib import Path
from PIL import Image
from fontTools.ttLib import TTFont
from rpk_signature import audit

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / "src/manifest.json").read_text("utf-8"))
pkg_path = ROOT / "dist" / f"{manifest['package']}.debug.{manifest['versionName']}.rpk"

report = audit(pkg_path)
assert report["bytes"] <= 25_000_000, f"Package too large: {report['bytes']}"
assert report["entries"] <= 4_100, f"Too many ZIP entries: {report['entries']}"

z = zipfile.ZipFile(pkg_path)
assert json.loads(z.read("manifest-watch.json")) == manifest
assert manifest["package"] == "com.antigravity.air.rw5"
assert manifest["name"] == "AIR"

images = 0
for name in z.namelist():
    if name.endswith("/"):
        continue
    if name.startswith("common/"):
        assert z.read(name) == (ROOT / "src" / name).read_bytes(), f"Modified during pack: {name}"
    if name.lower().endswith((".png", ".jpg", ".jpeg")):
        im = Image.open(io.BytesIO(z.read(name)))
        im.load()
        images += 1
        if name.startswith("common/opening/"):
            assert im.size == (432, 243), (name, im.size)
        elif name == "common/ui/panel-bg.jpg":
            assert im.size == (432, 514), (name, im.size)
        elif name in ("common/ui/dialogue-bg.png", "common/ui/title-lower-bg.jpg"):
            assert im.size == (432, 271), (name, im.size)
        else:
            assert im.width <= 432 and im.height <= 286, (name, im.size)

icon = Image.open(io.BytesIO(z.read("common/logo.png")))
assert icon.size == (192, 192) and icon.mode == "RGBA"
assert all(icon.getpixel(q)[3] == 0 for q in [(0, 0), (191, 0), (0, 191), (191, 191)])

font_bytes = z.read("common/air-text.ttf")
tt = TTFont(io.BytesIO(font_bytes))
assert "CFF " not in tt, "Font should be static glyf without CFF subroutines"
font_cmap = set(tt.getBestCmap())

strings = []


def visit(v):
    if isinstance(v, str):
        strings.append(v)
    elif isinstance(v, list):
        for x in v:
            visit(x)
    elif isinstance(v, dict):
        for x in v.values():
            visit(x)


for n in z.namelist():
    if n.startswith("common/") and n.endswith(".txt"):
        visit(json.loads(z.read(n)))
visit(json.loads((ROOT / "converted/graph.json").read_text("utf-8")))
strings.append((ROOT / "src/pages/index/index.ux").read_text("utf-8"))

missing_chars = set()
for s in strings:
    for c in s:
        if not (c.isspace() or ord(c) < 32 or ord(c) in font_cmap or c == "\ufeff"):
            missing_chars.add(c)
assert not missing_chars, f"Missing font glyphs: {sorted(missing_chars)}"

# Verify Opus audio headers
for audio_name in ("common/title-bgm.opus", "common/opening-bgm.opus"):
    raw_audio = z.read(audio_name)
    assert raw_audio[:4] == b"OggS" and b"OpusHead" in raw_audio[:64], f"Invalid Opus header: {audio_name}"

gal = json.loads(z.read("common/gallery.txt"))
report.update(
    commonFilesMatchSource=True,
    decodedImages=images,
    fontCoverageStrings=len(strings),
    fontMissingGlyphs=0,
    circularIcon=True,
    opusHeadersValid=True,
    galleryTabs=[(t["id"], len(t["groups"])) for t in gal["tabs"]],
    physicalDeviceTested=False,
)
(ROOT / "reports/package-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
print("AUDIT_OK", json.dumps(report, ensure_ascii=False, indent=2))
