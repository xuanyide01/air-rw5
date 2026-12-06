"""Assemble Stop 3 deliverables in e:\\Antigravity\\air-rw5\\handoff-to-user with source zip, reports, screenshots, and SHA256SUMS.txt."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
HANDOFF = ROOT / "handoff-to-user"


def main():
    if HANDOFF.exists():
        shutil.rmtree(HANDOFF)
    for sub in ("dist", "reports", "screenshots"):
        (HANDOFF / sub).mkdir(parents=True, exist_ok=True)

    manifest_src = json.loads((ROOT / "src/manifest.json").read_text("utf-8"))
    ver = manifest_src["versionName"]

    # 1. Signed RPK/BIN packages
    for fname in (
        f"air-rw5-v{ver}.rpk",
        f"air-rw5-v{ver}.bin",
        f"{manifest_src['package']}.debug.{ver}.rpk",
        f"{manifest_src['package']}.debug.{ver}.bin",
    ):
        shutil.copy2(ROOT / "dist" / fname, HANDOFF / "dist" / fname)

    # 2. Source archive (excluding heavy binary/build/dist/handoff folders)
    src_zip = HANDOFF / "air-rw5-source.zip"
    with zipfile.ZipFile(src_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for base in ("package.json", "quickapp.config.js", "README.md"):
            zf.write(ROOT / base, base)
        for folder in ("src/pages", "src/common", "tools", "tests", "converted"):
            p = ROOT / folder
            for fp in sorted(p.rglob("*")):
                if fp.is_file() and "__pycache__" not in fp.parts:
                    # Include src JS/UX/manifest/txt/json and tools/tests; skip raw large media already inside RPK
                    if folder == "src/common" and fp.suffix.lower() in (".jpg", ".jpeg", ".png", ".opus", ".ttf"):
                        continue
                    zf.write(fp, fp.relative_to(ROOT).as_posix())
        for base in ("src/manifest.json", "src/config-watch.json", "src/app.ux"):
            zf.write(ROOT / base, base)

    # 3. README & Reports & Screenshots
    shutil.copy2(ROOT / "README.md", HANDOFF / "README.md")
    shutil.copytree(ROOT / "reports", HANDOFF / "reports", dirs_exist_ok=True)
    shutil.copytree(ROOT / "screenshots", HANDOFF / "screenshots", dirs_exist_ok=True)

    # 4. Generate SHA256SUMS.txt
    sums = []
    for p in sorted(HANDOFF.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            sums.append(f"{digest}  {p.relative_to(HANDOFF).as_posix()}")
    (HANDOFF / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", "utf-8")
    print("HANDOFF_OK", json.dumps({"dir": str(HANDOFF), "files": len(sums)}))


if __name__ == "__main__":
    main()
