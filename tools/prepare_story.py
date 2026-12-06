"""Convert all 26 AIR Seen scripts into graph.json, per-node frames, image-map.json, gallery.json, and sprite-conversion.json.

v0.2.0 improvements:
- Exact 1:1 16:9 proportional sprite scaling (0.3375 = 432/1280 = 243/720), top=0 aligned, no artificial offset or clamp.
- Automatic official Simplified Chinese OTHCG (*_zc) selection.
- Exact DRAW transaction state machine (staged -> active) for sprite show/hide/update and BG transitions.
- Preserves silent OTHCG/EVENTCG prologue/date/title cards and seen170 MOVIE AIR_OP_A trigger.
"""
from __future__ import annotations

import collections
import concurrent.futures
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

from luca_pak import (
    AIR_DIR,
    FILES_DIR,
    load_opcodes,
    parse_pak,
    parse_script_commands,
    read_lang_strings,
    decode_pak_image,
)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
CONV = ROOT / "converted"
FRAMES_DIR = CONV / "frames"
PROBE = ROOT / "probe"
REPORTS = ROOT / "reports"

FRAMES_DIR.mkdir(parents=True, exist_ok=True)
PROBE.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

WATCH_W = 432
WATCH_H = 514
STAGE_W = 432
STAGE_H = 243
SCALE = WATCH_W / 1280.0  # 0.3375 exact 16:9 ratio (243 / 720)

SCENE_META = {
    "seen170": ("Dream", "7月17日 · 相遇"),
    "seen190": ("Dream", "7月19日 · 神社与夏风"),
    "seen200": ("Dream", "7月20日 · 小镇日常"),
    "seen210": ("Dream", "7月21日 · 记忆碎片"),
    "seen220": ("Dream", "7月22日 · 梦的延展"),
    "seen230": ("Dream", "7月23日 · 命运分岔"),
    "seen241": ("Dream", "观铃线 · 天空尽头"),
    "seen240": ("Dream", "7月24日 · 佳乃与美凪"),
    "seen260": ("Dream", "7月26日 · 远方呼唤"),
    "seen285": ("Dream", "佳乃线 · 丝带之谜"),
    "seen501": ("Dream", "佳乃线 · 圣夜之风"),
    "seen287": ("Dream", "美凪线 · 星辰车站"),
    "seen601": ("Dream", "美凪线 · 幻梦之影"),
    "seen607": ("Dream", "美凪线 · 归途"),
    "seen610": ("Dream", "美凪线 · 约定"),
    "seen444": ("Dream", "Dream · 梦醒时分"),
    "seen700": ("Summer", "Summer · 翼人传说"),
    "seen701": ("Summer", "Summer · 神社祭典"),
    "seen702": ("Summer", "Summer · 逃亡之夏"),
    "seen703": ("Summer", "Summer · 永恒的夏"),
    "seen163": ("Air", "Air · 小空的苏醒"),
    "seen203": ("Air", "Air · 翼下的夏天"),
    "seen233": ("Air", "Air · 愿望之歌"),
    "seen400": ("Air", "Air · 海岸线"),
    "seen420": ("Air", "Air · 终点与青空"),
    "seen800": ("初空之章", "初空之章 · 往昔的夏"),
}

ENDING_META = {
    ("seen444", 22870): ("dream_bad", "Dream · 旅途未竟", ["dreamClear"]),
    ("seen241", 289008): ("misuzu_bad1", "观铃线 · 遥远的天空", ["dreamClear"]),
    ("seen241", 354840): ("misuzu_bad2", "观铃线 · 梦的余温", ["dreamClear"]),
    ("seen241", 415282): ("misuzu_true", "观铃线 · Dream Ending", ["dreamClear", "misuzuClear"]),
    ("seen285", 77772): ("kano_bad0", "佳乃线 · 迷途", ["dreamClear"]),
    ("seen501", 289474): ("kano_bad1", "佳乃线 · 寂静风铃", ["dreamClear"]),
    ("seen501", 354776): ("kano_good", "佳乃线 · 微风轻拂", ["dreamClear"]),
    ("seen501", 483426): ("kano_true", "佳乃线 · Kano Ending", ["dreamClear", "kanoClear"]),
    ("seen607", 261632): ("minagi_good", "美凪线 · 纸飞机", ["dreamClear"]),
    ("seen610", 295948): ("minagi_true", "美凪线 · Minagi Ending", ["dreamClear", "minagiClear"]),
    ("seen703", 119682): ("summer_end", "Summer · Summer Ending", ["summerClear"]),
    ("seen163", 10550): ("air_bad", "Air · 无缘之夏", []),
    ("seen203", 255008): ("air_mid", "Air · 夏日未半", []),
    ("seen420", 355798): ("air_true", "Air · True Ending (青空)", ["airClear"]),
    ("seen420", 355828): ("air_true_epilogue", "Air · True Ending (青空)", ["airClear"]),
    ("seen800", 115280): ("hatsukoi_end", "初空之章 · 完结", ["soraClear"]),
}


def read_raw(pak: dict, entry: dict) -> bytes:
    with open(pak["path"], "rb") as f:
        f.seek(entry["offset"])
        return f.read(entry["size"])


def clean_zh(raw: str) -> tuple[str, str]:
    speaker = ""
    text = raw.replace("\ufffd", "").replace("\u061f", "？")
    if text.startswith("@"):
        end = text.find("@", 1)
        if end != -1:
            speaker = text[1:end].strip()
            text = text[end + 1 :]
    text = text.replace("$d", "\n").replace("$n", "\n")
    text = text.replace("$w", "")
    text = re.sub(r"\$[A-Za-z]\([^)]*\)", "", text)
    text = re.sub(r"\$[A-Za-z]", "", text)
    speaker = speaker.replace("・", "·")
    text = text.replace("・", "·")
    return speaker, text.strip("\r")


def _probe_charcg_worker(args: tuple[str, int, str]) -> tuple[str, dict[str, Any]]:
    pak_path, entry_id, entry_name = args
    pak = parse_pak(Path(pak_path))
    im, info = decode_pak_image(pak, entry_id, None)
    box = im.getchannel("A").getbbox() or (0, 0, im.width, im.height)
    cw = box[2] - box[0]
    ch = box[3] - box[1]
    ww = max(1, round(cw * SCALE))
    wh = max(1, round(ch * SCALE))
    return entry_name, {
        "id": entry_id,
        "name": entry_name,
        "canvasW": im.width,
        "canvasH": im.height,
        "bbox": list(box),
        "cropW": cw,
        "cropH": ch,
        "anchorX": info["anchor_x"] if info["anchor_x"] is not None else im.width // 2,
        "anchorY": info["anchor_y"] if info["anchor_y"] is not None else im.height,
        "watchW": ww,
        "watchH": wh,
    }


def build_image_maps(paks: dict[str, dict], used_ids: dict[str, set[int]]) -> tuple[dict[str, str], dict[int, tuple[str, str, str]], dict[str, list[dict[str, Any]]]]:
    image_map: dict[str, str] = {
        "bg_black": "/common/images/bg_black.jpg",
        "bg_white": "/common/images/bg_white.jpg",
    }
    id_to_ref: dict[int, tuple[str, str, str]] = {
        65001: ("bg_black", "/common/images/bg_black.jpg", "SPEC"),
        65000: ("bg_white", "/common/images/bg_white.jpg", "SPEC"),
    }
    export_plan: dict[str, list[dict[str, Any]]] = {"bg": [], "cg": [], "oth": [], "sp": []}

    cat_cfg = [
        ("BGCG", "bg", ".jpg"),
        ("EVENTCG", "cg", ".jpg"),
        ("OTHCG", "oth", ".jpg"),
        ("CHARCG", "sp", ".png"),
    ]
    oth_by_name = paks["OTHCG"]["by_name"]
    for pak_key, folder, ext in cat_cfg:
        ids = sorted(used_ids[pak_key])
        for idx, eid in enumerate(ids):
            entry = paks[pak_key]["by_id"][eid]
            orig_name = entry["name"]
            export_eid = eid
            export_name = orig_name
            if pak_key == "OTHCG":
                zc_name = orig_name + "_zc"
                if zc_name in oth_by_name:
                    export_eid = oth_by_name[zc_name]["id"]
                    export_name = zc_name
            rel = f"/common/images/{folder}/{idx // 48:02d}/{idx % 48:02d}{ext}"
            image_map[orig_name] = rel
            if export_name != orig_name:
                image_map[export_name] = rel
            id_to_ref[eid] = (export_name, rel, pak_key)
            export_plan[folder].append({"pak": pak_key, "id": export_eid, "origId": eid, "name": export_name, "origName": orig_name, "rel": rel})

    return image_map, id_to_ref, export_plan


def compute_watch_sprite(meta: dict[str, Any], orig_x: float, orig_y: float, slot: str) -> list[Any]:
    ww = meta["watchW"]
    wh = meta["watchH"]
    bx0, by0, _, _ = meta["bbox"]
    ax = meta["anchorX"]
    ay = meta["anchorY"]
    # Exact 1:1 16:9 transformation matching 1280x720 -> 432x243 (scale = 0.3375)
    left = round((orig_x - ax + bx0) * SCALE)
    top = round((orig_y - ay + by0) * SCALE)
    return [meta["_rel"], ww, wh, left, top, slot, 1]


def parse_ifn_expr(expr: str) -> list[Any]:
    m = re.fullmatch(r"\(#(\d+)(==|!=)(\d+)\)", expr.strip())
    if not m:
        raise ValueError(f"Unsupported IFN expr: {expr}")
    vid, op, val = int(m.group(1)), m.group(2), int(m.group(3))
    return [f"v_{vid} {op} {val}", False]


def main():
    ops = load_opcodes(AIR_DIR / "AIR.exe")
    paks = {
        "SCRIPT": parse_pak(FILES_DIR / "SCRIPT.PAK"),
        "PARAM": parse_pak(FILES_DIR / "PARAM.PAK"),
        "BGCG": parse_pak(FILES_DIR / "image/BGCG.PAK"),
        "CHARCG": parse_pak(FILES_DIR / "image/CHARCG.PAK"),
        "EVENTCG": parse_pak(FILES_DIR / "image/EVENTCG.PAK"),
        "OTHCG": parse_pak(FILES_DIR / "image/OTHCG.PAK"),
    }

    vs_raw = read_raw(paks["SCRIPT"], paks["SCRIPT"]["by_name"]["_varstr"])
    varstr_zh: dict[tuple[str, int], str] = {}
    for cmd in parse_script_commands(vs_raw, ops):
        pl = cmd["payload"]
        if len(pl) >= 10:
            z = pl.index(0, 4)
            snm = pl[4:z].decode("ascii", errors="replace")
            sid = struct.unpack_from("<H", pl, z + 1)[0]
            langs, _ = read_lang_strings(pl, z + 3, 3)
            if len(langs) > 2 and langs[2].strip():
                varstr_zh[(snm, sid)] = langs[2].strip()

    used_ids: dict[str, set[int]] = {k: set() for k in ("BGCG", "CHARCG", "EVENTCG", "OTHCG")}
    id_pak = {}
    for pk in used_ids:
        for e in paks[pk]["entries"]:
            id_pak[e["id"]] = pk

    seen_entries = [e for e in paks["SCRIPT"]["entries"] if e["name"].startswith("seen")]
    parsed_scripts: dict[str, list[dict[str, Any]]] = {}
    for e in seen_entries:
        cmds = parse_script_commands(read_raw(paks["SCRIPT"], e), ops)
        parsed_scripts[e["name"]] = cmds
        for c in cmds:
            if c["op"] == "IMAGELOAD":
                pl = c["payload"]
                if c["flag"] == 0 and len(pl) >= 4:
                    img_id = struct.unpack_from("<HH", pl, 0)[1]
                elif c["flag"] == 1 and len(pl) >= 6:
                    img_id = struct.unpack_from("<HHH", pl, 0)[2]
                else:
                    continue
                if img_id in id_pak:
                    used_ids[id_pak[img_id]].add(img_id)

    cgg_raw = read_raw(paks["PARAM"], paks["PARAM"]["by_name"]["_cggallery"])
    cgg_u16 = struct.unpack_from(f"<{len(cgg_raw)//2}H", cgg_raw, 0)
    for x in cgg_u16:
        if id_pak.get(x) == "EVENTCG":
            used_ids["EVENTCG"].add(x)

    image_map, id_to_ref, export_plan = build_image_maps(paks, used_ids)

    # Recompute exact 0.3375 CHARCG boxes
    charcg_cache_path = PROBE / "charcg_boxes_v2.json"
    if charcg_cache_path.exists():
        charcg_meta = json.loads(charcg_cache_path.read_text("utf-8"))
    else:
        tasks = [
            (str(FILES_DIR / "image/CHARCG.PAK"), eid, paks["CHARCG"]["by_id"][eid]["name"])
            for eid in sorted(used_ids["CHARCG"])
        ]
        charcg_meta = {}
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
            for nm, meta in pool.map(_probe_charcg_worker, tasks):
                charcg_meta[nm] = meta
        charcg_cache_path.write_text(json.dumps(charcg_meta, ensure_ascii=False, indent=2), "utf-8")

    for nm, meta in charcg_meta.items():
        meta["_rel"] = image_map[nm]

    sprite_conv_rows: dict[tuple[str, float, float, str], dict[str, Any]] = {}
    all_ifn_vids: set[int] = set()
    for cmds in parsed_scripts.values():
        for c in cmds:
            if c["op"] == "IFN":
                slen = struct.unpack_from("<h", c["payload"], 2)[0]
                expr = c["payload"][4 : 4 + (-slen)].decode("ascii", errors="replace")
                m = re.search(r"#(\d+)", expr)
                if m:
                    all_ifn_vids.add(int(m.group(1)))

    # Step A: Partition each script into CFG blocks (storing raw commands so we can simulate with exact entry visual state!)
    raw_blocks: dict[str, dict[str, Any]] = {}
    for sname, cmds in parsed_scripts.items():
        ofs_to_idx = {c["ofs"]: i for i, c in enumerate(cmds)}
        split_ofs = {0}
        for i, c in enumerate(cmds):
            op = c["op"]
            pl = c["payload"]
            nxt_ofs = cmds[i + 1]["ofs"] if i + 1 < len(cmds) else None
            if op == "GOTO":
                tgt = struct.unpack_from("<I", pl, 0 if c["flag"] == 0 else 2)[0]
                split_ofs.add(tgt)
                if nxt_ofs is not None:
                    split_ofs.add(nxt_ofs)
            elif op == "IFN":
                slen = struct.unpack_from("<h", pl, 2)[0]
                tgt = struct.unpack_from("<I", pl, 4 + (-slen) + 1)[0]
                split_ofs.add(tgt)
                if nxt_ofs is not None:
                    split_ofs.add(nxt_ofs)
            elif op in ("SELECT", "JUMP", "END"):
                if nxt_ofs is not None:
                    split_ofs.add(nxt_ofs)

        sorted_splits = sorted(o for o in split_ofs if o in ofs_to_idx)
        for b_i, start_ofs in enumerate(sorted_splits):
            start_idx = ofs_to_idx[start_ofs]
            end_ofs = sorted_splits[b_i + 1] if b_i + 1 < len(sorted_splits) else None
            end_idx = ofs_to_idx[end_ofs] if end_ofs is not None else len(cmds)
            bcmds = cmds[start_idx:end_idx]
            node_id = f"{sname}_{start_ofs:06d}"

            last_cmd = bcmds[-1]
            lop = last_cmd["op"]
            lpl = last_cmd["payload"]
            fallthrough_id = f"{sname}_{end_ofs:06d}" if end_ofs is not None else "@end"
            complete_flags: list[str] = []
            ending_id: str | None = None
            ending_title: str | None = None
            choices_out: list[dict[str, Any]] = []

            if lop == "SELECT":
                langs, _ = read_lang_strings(lpl, 10, 3)
                zh_sel = langs[2] if len(langs) > 2 else ""
                items = [x.strip() for x in zh_sel.split("$d") if x.strip()]
                for ci, label in enumerate(items):
                    choices_out.append({"text": label, "to": fallthrough_id, "effect": ["v_6001", ci]})

            if lop == "END":
                em = ENDING_META.get((sname, last_cmd["ofs"]))
                if em:
                    ending_id, ending_title, complete_flags = em
                else:
                    ending_id = f"{sname}_{last_cmd['ofs']}"
                    ending_title = SCENE_META[sname][1] + " · 结局"
                next_edges = [{"to": "@end"}]
            elif lop == "JUMP":
                z = lpl.index(0, 4)
                tgt_seen = lpl[4:z].decode("ascii", errors="replace")
                next_edges = [{"to": f"{tgt_seen}_000000"}]
            elif lop == "GOTO":
                tgt = struct.unpack_from("<I", lpl, 0 if last_cmd["flag"] == 0 else 2)[0]
                next_edges = [{"to": f"{sname}_{tgt:06d}"}]
            elif lop == "IFN":
                slen = struct.unpack_from("<h", lpl, 2)[0]
                expr = lpl[4 : 4 + (-slen)].decode("ascii", errors="replace")
                tgt = struct.unpack_from("<I", lpl, 4 + (-slen) + 1)[0]
                next_edges = [{"when": parse_ifn_expr(expr), "to": fallthrough_id}, {"to": f"{sname}_{tgt:06d}"}]
            else:
                next_edges = [{"to": fallthrough_id}]

            raw_blocks[node_id] = {
                "id": node_id,
                "scene": sname,
                "cmds": bcmds,
                "choices": choices_out,
                "next": next_edges,
                "complete": complete_flags,
                "endingId": ending_id,
                "endingTitle": ending_title,
            }

    # Step B: Simulate DRAW transactions along reachable CFG from roots
    # State tuple: (active_bg_ref, active_bg_nm, active_bg_pak, active_sp, staged_bg_ref, staged_bg_nm, staged_bg_pak, staged_sp, active_dt)
    roots = ["seen170_000000", "seen700_000000", "seen163_000000", "seen800_000000"]
    init_state = ("/common/images/bg_black.jpg", "bg_black", "SPEC", {}, "/common/images/bg_black.jpg", "bg_black", "SPEC", {}, "")
    entry_states = {r: init_state for r in roots}
    visited = set()
    queue = collections.deque(roots)

    simulated_nodes: dict[str, dict[str, Any]] = {}
    bg_refs_preserved = set()
    silent_cards_emitted = 0

    while queue:
        nid = queue.popleft()
        if nid == "@end" or nid in visited:
            continue
        visited.add(nid)
        blk = raw_blocks[nid]
        sname = blk["scene"]
        bcmds = blk["cmds"]

        (act_bg, act_bg_nm, act_bg_pak, act_sp, stg_bg, stg_bg_nm, stg_bg_pak, stg_sp, act_dt) = entry_states[nid]
        act_sp = dict(act_sp)
        stg_sp = dict(stg_sp)

        frames: list[dict[str, Any]] = []
        sets: list[list[Any]] = []
        last_emitted_bg = None
        last_emitted_sp = None
        pending_silent_card: tuple[str, str, str] | None = None  # (bg_ref, bg_nm, dt)

        for idx_c, c in enumerate(bcmds):
            op = c["op"]
            pl = c["payload"]
            if op == "EQUN":
                if c["flag"] == 0 and len(pl) == 4:
                    vid, val = struct.unpack("<HH", pl)
                elif c["flag"] == 1 and len(pl) == 6:
                    _, vid, val = struct.unpack("<HHH", pl)
                else:
                    continue
                if vid in all_ifn_vids:
                    sets.append([f"v_{vid}", val])
            elif op == "EQU":
                seq, vid, slen = struct.unpack_from("<HHh", pl, 0)
                expr = pl[6 : 6 + (-slen)].decode("ascii", errors="replace")
                m = re.fullmatch(r"#(\d+)", expr)
                if m and vid in all_ifn_vids:
                    sets.append([f"v_{vid}", f"@v_{int(m.group(1))}"])
            elif op == "VARSTR" and len(pl) >= 8:
                _seq, _one, _z, sid = struct.unpack("<4H", pl[:8])
                if (sname, sid) in varstr_zh:
                    act_dt = varstr_zh[(sname, sid)]
            elif op == "INIT" and len(pl) >= 2:
                mode_val = struct.unpack_from("<H", pl, 0 if c["flag"] == 0 else 2)[0]
                if mode_val in (0xFF02, 0xFF00, 0x00FF):
                    stg_sp = {}
            elif op == "IMAGELOAD":
                if c["flag"] == 0 and len(pl) == 4:
                    slot, img_id = struct.unpack("<HH", pl)
                    if img_id in id_to_ref:
                        ref_nm, ref_path, pk = id_to_ref[img_id]
                        stg_bg, stg_bg_nm, stg_bg_pak = ref_path, ref_nm, pk
                        if pk in ("EVENTCG", "OTHCG", "SPEC"):
                            stg_sp = {}
                elif c["flag"] == 0 and len(pl) == 14:
                    slot, img_id, _unk, ox, oy = struct.unpack("<HHHff", pl)
                    slot_key = "0" if slot == 2 else "1"
                    if img_id in id_to_ref and id_pak.get(img_id) == "CHARCG":
                        raw_nm = paks["CHARCG"]["by_id"][img_id]["name"]
                        cmeta = charcg_meta[raw_nm]
                        sp_arr = compute_watch_sprite(cmeta, ox, oy, slot_key)
                        stg_sp[slot_key] = sp_arr
                        rk = (raw_nm, round(ox, 1), round(oy, 1), slot_key)
                        if rk not in sprite_conv_rows:
                            sprite_conv_rows[rk] = {
                                "name": raw_nm,
                                "slot": slot_key,
                                "origCoords": [round(ox, 1), round(oy, 1)],
                                "origCanvas": [cmeta["canvasW"], cmeta["canvasH"]],
                                "origAnchor": [cmeta["anchorX"], cmeta["anchorY"]],
                                "watchSize": [sp_arr[1], sp_arr[2]],
                                "watchPos": [sp_arr[3], sp_arr[4]],
                                "pixelArea": sp_arr[1] * sp_arr[2],
                            }
            elif op == "DRAW":
                # Commit staged -> active
                act_bg, act_bg_nm, act_bg_pak = stg_bg, stg_bg_nm, stg_bg_pak
                act_sp = dict(stg_sp)
                # Check if this DRAW is an OTHCG/EVENTCG visual card that gets overwritten by another DRAW before any MESSAGE
                if act_bg_pak in ("OTHCG", "EVENTCG") and act_bg != last_emitted_bg:
                    nxt_ev = next((x["op"] for x in bcmds[idx_c + 1 :] if x["op"] in ("MESSAGE", "DRAW", "SELECT", "MOVIE", "END")), None)
                    if nxt_ev == "DRAW":
                        fr_card: dict[str, Any] = {"t": "", "b": act_bg, "bgName": act_bg_nm, "p": []}
                        if act_dt:
                            fr_card["d"] = act_dt
                        frames.append(fr_card)
                        last_emitted_bg = act_bg
                        last_emitted_sp = []
                        silent_cards_emitted += 1
            elif op == "MOVIE":
                if b"AIR_OP_A" in pl:
                    frames.append({"kind": "op", "t": "", "b": "/common/images/bg_black.jpg", "bgName": "bg_black", "p": []})
                    last_emitted_bg = "/common/images/bg_black.jpg"
                    last_emitted_sp = []
            elif op == "MESSAGE":
                langs, _ = read_lang_strings(pl, 6, 3)
                zh_raw = langs[2] if len(langs) > 2 else ""
                sp, tx = clean_zh(zh_raw)
                if tx or sp:
                    sp_list = [act_sp[k] for k in sorted(act_sp)]
                    fr: dict[str, Any] = {"t": tx}
                    if sp:
                        fr["s"] = sp
                    if not frames or act_bg != last_emitted_bg:
                        fr["b"] = act_bg
                        fr["bgName"] = act_bg_nm
                        last_emitted_bg = act_bg
                    if not frames or sp_list != last_emitted_sp:
                        fr["p"] = sp_list
                        last_emitted_sp = sp_list
                    if act_dt:
                        fr["d"] = act_dt
                    frames.append(fr)

        route_name, ch_title = SCENE_META[sname]
        simulated_nodes[nid] = {
            "id": nid,
            "scene": sname,
            "route": route_name,
            "title": ch_title,
            "frames": frames,
            "sets": sets,
            "choices": blk["choices"],
            "next": blk["next"],
            "complete": blk["complete"],
            "endingId": blk["endingId"],
            "endingTitle": blk["endingTitle"],
        }

        out_state = (act_bg, act_bg_nm, act_bg_pak, dict(act_sp), stg_bg, stg_bg_nm, stg_bg_pak, dict(stg_sp), act_dt)
        for ch in blk["choices"]:
            dst = ch["to"]
            if dst != "@end" and dst not in entry_states:
                entry_states[dst] = out_state
            if dst != "@end":
                queue.append(dst)
        for nx in blk["next"]:
            dst = nx["to"]
            if dst != "@end" and dst not in entry_states:
                entry_states[dst] = out_state
            if dst != "@end":
                queue.append(dst)

    # Collapse trivial empty pass-through nodes
    remap: dict[str, str] = {}
    for nid, nd in simulated_nodes.items():
        if (
            not nd["frames"]
            and not nd["choices"]
            and not nd["sets"]
            and not nd["complete"]
            and len(nd["next"]) == 1
            and "when" not in nd["next"][0]
            and nid not in roots
        ):
            remap[nid] = nd["next"][0]["to"]

    def resolve_target(t: str) -> str:
        seen_r = set()
        while t in remap and t not in seen_r:
            seen_r.add(t)
            t = remap[t]
        return t

    # Clean old frame files
    for old in FRAMES_DIR.glob("*.json"):
        old.unlink()

    final_nodes: dict[str, Any] = {}
    chapters: list[dict[str, Any]] = []
    seen_chapter_keys = set()
    endings: list[dict[str, Any]] = []
    total_frames = 0

    for nid, nd in simulated_nodes.items():
        if nid in remap:
            continue
        for ch in nd["choices"]:
            ch["to"] = resolve_target(ch["to"])
        for nx in nd["next"]:
            nx["to"] = resolve_target(nx["to"])

        clean_frames = []
        op_indices = []
        for fi, fr in enumerate(nd["frames"]):
            if "bgName" in fr:
                bg_refs_preserved.add(fr["bgName"])
            if fr.get("kind") == "op":
                op_indices.append(fi)
            cf = {k: v for k, v in fr.items() if k != "bgName"}
            clean_frames.append(cf)

        total_frames += len(clean_frames)
        (FRAMES_DIR / f"{nid}.json").write_text(json.dumps(clean_frames, ensure_ascii=False, separators=(",", ":")), "utf-8")

        node_obj: dict[str, Any] = {
            "title": nd["title"],
            "chapter": nd["scene"],
            "route": nd["route"],
            "count": len(clean_frames),
            "chunks": [],
            "next": nd["next"],
        }
        if op_indices:
            node_obj["ops"] = op_indices
        if nd["sets"]:
            node_obj["sets"] = nd["sets"]
        if nd["choices"]:
            node_obj["choices"] = nd["choices"]
        if nd["complete"]:
            node_obj["complete"] = nd["complete"]
        if nd["endingId"]:
            node_obj["ending"] = nd["endingId"]
            endings.append(
                {
                    "id": nd["endingId"],
                    "node": nid,
                    "route": nd["route"],
                    "title": nd["endingTitle"],
                    "complete": nd["complete"],
                }
            )
        final_nodes[nid] = node_obj

        if nd["frames"] and nd["scene"] not in seen_chapter_keys:
            seen_chapter_keys.add(nd["scene"])
            chapters.append({"node": nid, "scene": nd["scene"], "title": nd["title"], "route": nd["route"]})

    scene_order = list(SCENE_META.keys())
    chapters.sort(key=lambda c: scene_order.index(c["scene"]) if c["scene"] in scene_order else 999)

    dangling = []
    for nid, nd in final_nodes.items():
        for ch in nd.get("choices", []):
            if ch["to"] != "@end" and ch["to"] not in final_nodes:
                dangling.append((nid, "choice", ch["to"]))
        for nx in nd.get("next", []):
            if nx["to"] != "@end" and nx["to"] not in final_nodes:
                dangling.append((nid, "next", nx["to"]))
    assert not dangling, f"Dangling edges: {dangling[:10]}"

    routes = [
        {"id": "Dream", "title": "Dream 篇", "entry": "seen170_000000", "unlockCondition": "初始解锁"},
        {"id": "Summer", "title": "Summer 篇", "entry": "seen700_000000", "unlockCondition": "Dream 篇通关解锁"},
        {"id": "Air", "title": "Air 篇", "entry": "seen163_000000", "unlockCondition": "Summer 篇通关解锁"},
        {"id": "初空之章", "title": "初空之章", "entry": "seen800_000000", "unlockCondition": "Air 篇通关解锁"},
    ]

    graph = {
        "version": 1,
        "initial": "seen170_000000",
        "routes": routes,
        "chapters": chapters,
        "endings": endings,
        "migrations": {"0": {"targetVersion": 1, "nodeMap": remap}},
        "nodes": final_nodes,
    }
    (CONV / "graph.json").write_text(json.dumps(graph, ensure_ascii=False, indent=2), "utf-8")

    tabs_spec = [
        ("misuzu", "观铃", lambda n: n.startswith("fgmz")),
        ("kano", "佳乃", lambda n: n.startswith("fgka")),
        ("minagi", "美凪", lambda n: n.startswith("fgmg")),
        ("air", "Summer·Air", lambda n: not (n.startswith(("fgmz", "fgka", "fgmg")))),
    ]
    gallery_tabs = []
    for tid, ttitle, pred in tabs_spec:
        cgs = [it for it in export_plan["cg"] if pred(it["name"])]
        groups_map: dict[str, list[str]] = collections.OrderedDict()
        for it in cgs:
            base = re.sub(r"[a-z]+$", "", it["name"]) if re.match(r"^(?:fg|d_|fly)[a-z]*\d+[a-z]+$", it["name"]) else it["name"]
            groups_map.setdefault(base, []).append(it["rel"])
        groups = [{"id": f"{tid}_{i:03d}", "index": i, "key": k, "variants": v} for i, (k, v) in enumerate(groups_map.items())]
        gallery_tabs.append({"id": tid, "title": ttitle, "groups": groups})

    bg_groups_map: dict[str, list[str]] = collections.OrderedDict()
    for it in export_plan["bg"]:
        m = re.match(r"^(bg\d+)", it["name"])
        base = m.group(1) if m else it["name"]
        bg_groups_map.setdefault(base, []).append(it["rel"])
    gallery_tabs.append(
        {
            "id": "bg",
            "title": "背景",
            "groups": [{"id": f"bg_{i:03d}", "index": i, "key": k, "variants": v} for i, (k, v) in enumerate(bg_groups_map.items())],
        }
    )

    gallery = {"defaultMode": "allage", "tabs": gallery_tabs}
    (CONV / "gallery.json").write_text(json.dumps(gallery, ensure_ascii=False, indent=2), "utf-8")
    (CONV / "image-map.json").write_text(json.dumps(image_map, ensure_ascii=False, indent=2), "utf-8")
    (PROBE / "export_plan.json").write_text(json.dumps(export_plan, ensure_ascii=False, indent=2), "utf-8")
    (REPORTS / "sprite-conversion.json").write_text(
        json.dumps(
            {
                "sourceResolution": [1280, 720],
                "targetResolution": [WATCH_W, WATCH_H],
                "visualStage": [STAGE_W, STAGE_H],
                "scaleFactor": SCALE,
                "uniqueInstances": len(sprite_conv_rows),
                "conversions": sorted(sprite_conv_rows.values(), key=lambda x: (x["name"], x["slot"], x["origCoords"])),
            },
            ensure_ascii=False,
            indent=2,
        ),
        "utf-8",
    )

    print(
        "PREPARE_STORY_OK",
        json.dumps(
            {
                "nodes": len(final_nodes),
                "chapters": len(chapters),
                "endings": len(endings),
                "totalFrames": total_frames,
                "silentCards": silent_cards_emitted,
                "danglingEdges": len(dangling),
                "imageMapEntries": len(image_map),
                "bgRefsPreserved": len(bg_refs_preserved),
                "spriteConversions": len(sprite_conv_rows),
            },
            ensure_ascii=False,
        ),
    )


if __name__ == "__main__":
    main()
