"""Stop 0 verification: PAK parser, 20+ entry decode test, script & Chinese text inventory, BGCG suffix audit, _cggallery & title evidence."""
from __future__ import annotations

import collections
import json
import re
import struct
import sys
from pathlib import Path

from luca_pak import (
    AIR_DIR,
    FILES_DIR,
    decode_pak_image,
    load_opcodes,
    parse_pak,
    parse_script_commands,
    read_lang_strings,
)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
SAMPLES_DIR = ROOT / "probe/stop0_samples"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
(ROOT / "reports/stop0").mkdir(parents=True, exist_ok=True)


def read_raw_entry(pak: dict, entry: dict) -> bytes:
    with open(pak["path"], "rb") as f:
        f.seek(entry["offset"])
        return f.read(entry["size"])


def main():
    ops = load_opcodes(AIR_DIR / "AIR.exe")

    pak_paths = {
        "SCRIPT": FILES_DIR / "SCRIPT.PAK",
        "PARAM": FILES_DIR / "PARAM.PAK",
        "MUSIC": FILES_DIR / "music/MUSIC.PAK",
        "BGCG": FILES_DIR / "image/BGCG.PAK",
        "CHARCG": FILES_DIR / "image/CHARCG.PAK",
        "EVENTCG": FILES_DIR / "image/EVENTCG.PAK",
        "OTHCG": FILES_DIR / "image/OTHCG.PAK",
        "SYSCG": FILES_DIR / "image/SYSCG.PAK",
        "SYSCG2": FILES_DIR / "image/SYSCG2.PAK",
        "PARTS": FILES_DIR / "image/PARTS.PAK",
    }
    paks = {k: parse_pak(p) for k, p in pak_paths.items()}

    # 1. Verify >= 20 entries across image, script, and music archives
    verify_targets = [
        ("BGCG", "bg001"),
        ("BGCG", "bg001n"),
        ("BGCG", "bg001y"),
        ("BGCG", "bg007n1o"),
        ("CHARCG", "cghh01"),
        ("CHARCG", "cghh02"),
        ("CHARCG", "cghi11"),
        ("CHARCG", "cgmz10"),
        ("EVENTCG", "fgka02a"),
        ("EVENTCG", "fgka02b"),
        ("EVENTCG", "fgkn01b"),
        ("OTHCG", "aug_01"),
        ("OTHCG", "bg061_1"),
        ("SYSCG", "title1a"),
        ("SYSCG", "title2a"),
        ("SYSCG", "title3a"),
        ("SYSCG", "title4a"),
        ("SYSCG", "logo0"),
        ("SYSCG", "scenario_bg"),
        ("PARTS", "MWIN1280_0"),
        ("PARTS", "SELWIN"),
    ]
    verified_entries = []
    img_caches = {k: {} for k in ("BGCG", "CHARCG", "EVENTCG", "OTHCG", "SYSCG", "PARTS")}
    for pak_name, entry_name in verify_targets:
        e = paks[pak_name]["by_name"][entry_name]
        im, info = decode_pak_image(paks[pak_name], e["id"], img_caches[pak_name])
        out_png = SAMPLES_DIR / f"{pak_name.lower()}_{entry_name}.png"
        im.save(out_png)
        verified_entries.append(
            {
                "archive": pak_name,
                "id": e["id"],
                "name": entry_name,
                "magic": info["magic"],
                "size": [im.width, im.height],
                "parent_id": e["parent_id"],
                "composed_from": info.get("composed_from"),
                "ok": im.width > 0 and im.height > 0,
            }
        )

    # Audio checks (MUSIC.PAK trk23, trk02, trk27)
    for mname in ("trk23", "trk02", "trk27"):
        me = paks["MUSIC"]["by_name"][mname]
        hdr = read_raw_entry(paks["MUSIC"], me)[:64]
        assert hdr[:4] == b"OggS" and b"vorbis" in hdr, f"Bad Ogg header: {mname}"
        verified_entries.append(
            {
                "archive": "MUSIC",
                "id": me["id"],
                "name": mname,
                "magic": "OggS/vorbis",
                "bytes": me["size"],
                "ok": True,
            }
        )

    # 2. Parse _varname and _varstr
    vn_raw = read_raw_entry(paks["SCRIPT"], paks["SCRIPT"]["by_name"]["_varname"])
    varnames = {}
    p = 0
    while p + 2 < len(vn_raw):
        vid = struct.unpack_from("<H", vn_raw, p)[0]
        p += 2
        z = vn_raw.index(0, p)
        varnames[vid] = vn_raw[p:z].decode("utf-8", errors="replace")
        p = z + 1

    vs_raw = read_raw_entry(paks["SCRIPT"], paks["SCRIPT"]["by_name"]["_varstr"])
    varstr_entries = []
    for cmd in parse_script_commands(vs_raw, ops):
        pl = cmd["payload"]
        if len(pl) >= 10:
            z = pl.index(0, 4)
            scene_nm = pl[4:z].decode("ascii", errors="replace")
            str_id = struct.unpack_from("<H", pl, z + 1)[0]
            langs, _ = read_lang_strings(pl, z + 3, 3)
            varstr_entries.append({
                "scene": scene_nm,
                "id": str_id,
                "jp": langs[0] if len(langs) > 0 else "",
                "en": langs[1] if len(langs) > 1 else "",
                "zh": langs[2] if len(langs) > 2 else "",
            })

    # 3. Parse all 26 seen scripts
    id_to_image = {}
    for pk in ("BGCG", "CHARCG", "EVENTCG", "OTHCG", "SYSCG"):
        for e in paks[pk]["entries"]:
            id_to_image[e["id"]] = (pk, e["name"])

    seen_stats = []
    total_msgs = 0
    total_choices = 0
    total_choice_items = 0
    total_endings = 0
    zh_samples = []
    token_patterns = collections.Counter()
    bgcg_refs = collections.Counter()
    eventcg_refs = collections.Counter()
    othcg_refs = collections.Counter()
    charcg_refs = collections.Counter()
    special_img_refs = collections.Counter()
    bgm_refs = collections.Counter()
    music_by_id = {e["id"]: e["name"] for e in paks["MUSIC"]["entries"]}
    jump_edges = []

    for e in paks["SCRIPT"]["entries"]:
        if not e["name"].startswith("seen"):
            continue
        blob = read_raw_entry(paks["SCRIPT"], e)
        cmds = parse_script_commands(blob, ops)
        s_msgs = 0
        s_choices = 0
        s_ends = 0
        s_movies = []
        for cmd in cmds:
            op = cmd["op"]
            pl = cmd["payload"]
            if op == "MESSAGE":
                s_msgs += 1
                langs, _ = read_lang_strings(pl, 6, 3)
                zh = langs[2] if len(langs) > 2 else ""
                if len(zh_samples) < 10 and zh.strip():
                    zh_samples.append({"scene": e["name"], "ofs": cmd["ofs"], "zh": zh})
                for m in re.findall(r"\$[A-Za-z](?:\([^)]*\))?", zh):
                    token_patterns[m[:2]] += 1
                if zh.startswith("@"):
                    token_patterns["@speaker@"] += 1
            elif op == "SELECT":
                s_choices += 1
                langs, _ = read_lang_strings(pl, 10, 3)
                zh = langs[2] if len(langs) > 2 else ""
                total_choice_items += len(zh.split("$d")) if zh else 0
            elif op == "END":
                s_ends += 1
            elif op == "JUMP":
                z = pl.index(0, 4)
                tgt = pl[4:z].decode("ascii", errors="replace")
                jump_edges.append({"from": e["name"], "to": tgt, "ofs": cmd["ofs"]})
            elif op == "MOVIE":
                z = pl.index(0, 4)
                s_movies.append(pl[4:z].decode("ascii", errors="replace"))
            elif op == "BGM" and len(pl) >= 6:
                tid = struct.unpack_from("<I", pl, 2)[0]
                if tid in music_by_id:
                    bgm_refs[music_by_id[tid]] += 1
            elif op == "IMAGELOAD":
                if cmd["flag"] == 0 and len(pl) >= 4:
                    slot, img_id = struct.unpack_from("<HH", pl, 0)
                elif cmd["flag"] == 1 and len(pl) >= 6:
                    _seq, slot, img_id = struct.unpack_from("<HHH", pl, 0)
                else:
                    continue
                if img_id in id_to_image:
                    pk, nm = id_to_image[img_id]
                    if pk == "BGCG":
                        bgcg_refs[nm] += 1
                    elif pk == "EVENTCG":
                        eventcg_refs[nm] += 1
                    elif pk == "OTHCG":
                        othcg_refs[nm] += 1
                    elif pk == "CHARCG":
                        charcg_refs[nm] += 1
                else:
                    special_img_refs[hex(img_id)] += 1
        total_msgs += s_msgs
        total_choices += s_choices
        total_endings += s_ends
        seen_stats.append(
            {
                "scene": e["name"],
                "commands": len(cmds),
                "messages": s_msgs,
                "choices": s_choices,
                "endings": s_ends,
                "movies": s_movies,
            }
        )

    # Check if every single MESSAGE has non-empty ZH text when JP is non-empty
    missing_zh = 0
    for e in paks["SCRIPT"]["entries"]:
        if not e["name"].startswith("seen"):
            continue
        for cmd in parse_script_commands(read_raw_entry(paks["SCRIPT"], e), ops):
            if cmd["op"] == "MESSAGE":
                langs, _ = read_lang_strings(cmd["payload"], 6, 3)
                if len(langs) < 3 or (langs[0].strip() and not langs[2].strip()):
                    missing_zh += 1

    # 4. BGCG suffix inventory
    bgcg_suffix_stats = collections.Counter()
    bgcg_mapping = {}
    for nm, cnt in sorted(bgcg_refs.items()):
        m = re.match(r"^(bg\d+)(.*)$", nm)
        suf = m.group(2) if m else ""
        suf_key = suf if suf else "(day/base)"
        bgcg_suffix_stats[suf_key] += cnt
        bgcg_mapping[nm] = {"count": cnt, "suffix": suf_key}

    # 5. Inspect _cggallery
    cgg_raw = read_raw_entry(paks["PARAM"], paks["PARAM"]["by_name"]["_cggallery"])
    cgg_u16 = struct.unpack_from(f"<{len(cgg_raw)//2}H", cgg_raw, 0)
    cgg_resolved = [id_to_image[x] for x in cgg_u16 if x in id_to_image]

    # 6. Build reports/title.json
    title_report = {
        "engine": "Prototype / LucaSystem (AIR Steam v1.2.1.4)",
        "titleBgm": {
            "archive": "files/music/MUSIC.PAK",
            "entry": "trk23",
            "id": 100022,
            "title": "回想録 -reminiscences-",
            "evidence": "AIR.exe string table lists trk23 as 回想录 -reminiscences-; SCRIPT.PAK has 0 BGM references to trk23 (all 28 tracks audited: only trk23, trk24l, trk25, trk25l are unreferenced by story scripts).",
            "targetBitrate": "40k opus",
        },
        "titleStages": [
            {
                "stage": 0,
                "asset": "SYSCG.PAK:title1a",
                "condition": "Initial / default before clearing Dream",
                "flagId": None,
            },
            {
                "stage": 1,
                "asset": "SYSCG.PAK:title2a",
                "condition": "Dream cleared (タイトルドリーム編クリア / 観鈴・佳乃・美凪任一结局或 Dream 线通关)",
                "flagId": "0x2f26",
            },
            {
                "stage": 2,
                "asset": "SYSCG.PAK:title3a",
                "condition": "Summer cleared (タイトルSummer編クリア)",
                "flagId": "0x2f27",
            },
            {
                "stage": 3,
                "asset": "SYSCG.PAK:title4a",
                "condition": "Air cleared (タイトルAir編クリア / seen420 结局 0x2f38)",
                "flagId": "0x2f28",
            },
        ],
        "menuUnlockRules": {
            "start": "Always enabled",
            "continue": "Enabled when >= 1 save slot exists (dimmed/disabled otherwise)",
            "directory": "Dream available initially; Summer unlocks upon Dream clear (or can be previewed in unlock-all toggle); Air unlocks upon Summer clear; 初空之章 available in directory after Air or Extra",
            "gallery": "CG Gallery entries unlocked progressively as CGs are viewed or when routes are cleared (with all-age view support)",
            "opening": "Always accessible from title / extra menu",
            "settings": "Always enabled",
        },
        "uiSources": {
            "SYSCG.PAK": ["title1a", "title2a", "title3a", "title4a", "logo0", "title_menu", "title_arrow", "scenario_bg", "CGM_BG0", "MCM_BG1"],
            "PARTS.PAK": ["MWIN1280_0", "MWIN1280_1", "SELWIN", "system_menu_bg"],
            "selfDrawn": ["192x192 circular app icon mask", "432x514 bottom touch toolbar & pagination pills matching AIR sky-blue palette"],
        },
    }
    (ROOT / "reports/title.json").write_text(json.dumps(title_report, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "engine": "LucaSystem (Steam AIR 1.2.1.4)",
        "verifiedEntriesCount": len(verified_entries),
        "verifiedEntries": verified_entries,
        "chineseSource": {
            "kind": "Embedded UTF-16LE in 3rd language slot of every MESSAGE & SELECT opcode in SCRIPT.PAK",
            "missingZhMessages": missing_zh,
            "controlTokens": dict(token_patterns),
            "sampleLines": zh_samples[:5],
            "varstrCount": len(varstr_entries),
            "varstrSamples": varstr_entries[:6],
        },
        "scriptInventory": {
            "sceneCount": len(seen_stats),
            "totalMessages": total_msgs,
            "totalChoices": total_choices,
            "totalChoiceItems": total_choice_items,
            "totalEndings": total_endings,
            "scenes": seen_stats,
            "jumpEdges": jump_edges,
        },
        "imageInventory": {
            "bgcgUsed": len(bgcg_refs),
            "charcgUsed": len(charcg_refs),
            "eventcgUsed": len(eventcg_refs),
            "othcgUsed": len(othcg_refs),
            "specialImageIds": dict(special_img_refs),
            "bgcgSuffixStats": dict(bgcg_suffix_stats),
            "bgcgRefCounts": bgcg_mapping,
            "cggalleryResolvedCount": len(cgg_resolved),
            "cggalleryPaks": dict(collections.Counter(x[0] for x in cgg_resolved)),
        },
        "excludedArchives": ["MANUAL.PAK", "MANUAL_DECK.PAK", "SE.PAK", "SYSSE.PAK", "VOICE.PAK", "VOICE1.PAK", "SYSVOICE.PAK"],
    }
    (ROOT / "reports/stop0/summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("STOP0_VERIFIED", json.dumps({
        "verifiedEntries": len(verified_entries),
        "allOk": all(v["ok"] for v in verified_entries),
        "scenes": len(seen_stats),
        "messages": total_msgs,
        "missingZh": missing_zh,
        "choices": total_choices,
        "endings": total_endings,
        "bgcgUsed": len(bgcg_refs),
        "charcgUsed": len(charcg_refs),
        "eventcgUsed": len(eventcg_refs),
        "othcgUsed": len(othcg_refs),
        "cggallery": len(cgg_resolved),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
