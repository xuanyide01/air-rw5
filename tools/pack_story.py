"""Pack converted/frames/*.json into <= 28 KiB story chunks under src/common/story/ and emit src/common/graph.js & gallery.txt."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
CONV = ROOT / "converted"
FRAMES_DIR = CONV / "frames"
STORY_DIR = ROOT / "src/common/story"
REPORTS = ROOT / "reports/stop1"
REPORTS.mkdir(parents=True, exist_ok=True)
STORY_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_CAP = 28 * 1024  # 28 KiB strict limit


def pack_node_frames(nid: str, frames: list[dict], dir_idx: int) -> tuple[list[dict], list[int]]:
    """Split frames into <= 28 KiB chunks, ensuring chunk[0] carries full bg/sprites for random access."""
    chunks_meta = []
    chunk_sizes = []
    cur: list[dict] = []
    cur_bg = "/common/images/bg_black.jpg"
    cur_sp: list = []

    def flush(batch: list[dict], cidx: int):
        rel = f"{dir_idx // 48:02d}/{nid}_{cidx:02d}.txt"
        out_p = STORY_DIR / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(batch, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        assert len(payload) <= CHUNK_CAP, f"Single frame exceeded 28 KiB in {nid}: {len(payload)}"
        out_p.write_bytes(payload)
        chunks_meta.append({"file": rel, "count": len(batch), "bytes": len(payload)})
        chunk_sizes.append(len(payload))

    cidx = 0
    for fr in frames:
        if "b" in fr:
            cur_bg = fr["b"]
        if "p" in fr:
            cur_sp = fr["p"]
        item = dict(fr)
        if not cur:
            # First frame of every chunk carries full active bg & sprites for safe random-access load
            if "b" not in item:
                item["b"] = cur_bg
            if "p" not in item:
                item["p"] = cur_sp
        cand = cur + [item]
        size = len(json.dumps(cand, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if cur and size > CHUNK_CAP:
            flush(cur, cidx)
            cidx += 1
            item = dict(fr)
            if "b" not in item:
                item["b"] = cur_bg
            if "p" not in item:
                item["p"] = cur_sp
            cur = [item]
        else:
            cur = cand
    if cur:
        flush(cur, cidx)
    return chunks_meta, chunk_sizes


def main():
    # Clean stale story chunks
    for p in list(STORY_DIR.rglob("*.txt")):
        p.unlink()

    graph = json.loads((CONV / "graph.json").read_text("utf-8"))
    nodes = graph["nodes"]

    all_sizes = []
    total_chunks = 0
    total_bytes = 0
    for idx, (nid, node) in enumerate(nodes.items()):
        frames = json.loads((FRAMES_DIR / f"{nid}.json").read_text("utf-8"))
        if not frames:
            node["chunks"] = []
            continue
        cmeta, csizes = pack_node_frames(nid, frames, idx)
        node["chunks"] = cmeta
        all_sizes.extend(csizes)
        total_chunks += len(cmeta)
        total_bytes += sum(csizes)

    (CONV / "graph.json").write_text(json.dumps(graph, ensure_ascii=False, indent=2), "utf-8")
    (ROOT / "src/common/graph.js").write_text(
        "export const graph = " + json.dumps(graph, ensure_ascii=False, separators=(",", ":")) + ";\n",
        "utf-8",
    )

    gallery = json.loads((CONV / "gallery.json").read_text("utf-8"))
    (ROOT / "src/common/gallery.txt").write_text(
        json.dumps(gallery, ensure_ascii=False, separators=(",", ":")),
        "utf-8",
    )

    rep = {
        "nodes": len(nodes),
        "chunks": total_chunks,
        "totalBytes": total_bytes,
        "maxChunkBytes": max(all_sizes) if all_sizes else 0,
        "chunkCapBytes": CHUNK_CAP,
        "withinCap": (max(all_sizes) if all_sizes else 0) <= CHUNK_CAP,
    }
    (REPORTS / "story-pack.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), "utf-8")
    print("PACK_STORY_OK", json.dumps(rep))


if __name__ == "__main__":
    main()
