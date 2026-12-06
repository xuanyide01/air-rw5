"""Render 3 Stop-2 side-by-side comparisons (1280x720 vs 432x514) and 5 typical Watch 5 sprite scenes."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from luca_pak import FILES_DIR, decode_pak_image, parse_pak

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
FONT_PATH = str(ROOT / "src/common/air-text.ttf")
SRC = ROOT / "src"
STORY = SRC / "common/story"
IMAGE_MAP = json.loads((ROOT / "converted/image-map.json").read_text("utf-8"))


def load_font(sz: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, sz)


def format_date_label(raw: str) -> str:
    m = re.search(r"\d+月\d+日(?:（[^）]+）)?", raw or "")
    return m.group(0) if m else ""


def render_watch_play(bg_rel: str, sprites: list, speaker: str, text: str, date_str: str = "", font_size: int = 24) -> Image.Image:
    canvas = Image.new("RGBA", (432, 514), (244, 249, 255, 255))
    # Stage at (0, 0, 432, 243)
    stage = Image.new("RGBA", (432, 243), (0, 0, 0, 255))
    bg_p = SRC / bg_rel.lstrip("/")
    with Image.open(bg_p) as bg_im:
        bg_rgba = bg_im.convert("RGBA")
        # Fit in 432x243 preserving aspect
        bg_fit = bg_rgba.copy()
        bg_fit.thumbnail((432, 243), Image.Resampling.LANCZOS)
        bx = (432 - bg_fit.width) // 2
        by = (243 - bg_fit.height) // 2
        stage.paste(bg_fit, (bx, by))
    for sp in sprites:
        sp_p = SRC / sp[0].lstrip("/")
        with Image.open(sp_p) as sim:
            s_rgba = sim.convert("RGBA").resize((sp[1], sp[2]), Image.Resampling.LANCZOS)
            dx, dy = int(sp[3]), int(sp[4])
            sx0, sy0 = max(0, -dx), max(0, -dy)
            if sx0 < s_rgba.width and sy0 < s_rgba.height:
                stage.alpha_composite(s_rgba, (max(0, dx), max(0, dy)), (sx0, sy0, s_rgba.width, s_rgba.height))
    canvas.paste(stage, (0, 0))

    # Dialogue panel at (0, 243)
    with Image.open(SRC / "common/ui/dialogue-bg.png") as dlg_im:
        canvas.alpha_composite(dlg_im.convert("RGBA"), (0, 243))

    draw = ImageDraw.Draw(canvas)
    f_sp = load_font(19)
    f_ch = load_font(13)
    f_tx = load_font(font_size)
    f_tool = load_font(15)

    if speaker:
        draw.text((32, 252), speaker, font=f_sp, fill=(28, 91, 166, 255))
    date_lbl = format_date_label(date_str)
    if date_lbl:
        cw = draw.textlength(date_lbl, font=f_ch)
        draw.text((400 - cw, 256), date_lbl, font=f_ch, fill=(86, 122, 166, 255))

    # Wrap text inside 368px width
    lines = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if cur and draw.textlength(cur + ch, font=f_tx) > 364:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        lines.append(cur)
    lh = 38 if font_size == 24 else 40
    for i, ln in enumerate(lines[:4]):
        y = 294 + i * lh
        draw.text((32, y), ln, font=f_tx, fill=(31, 46, 66, 255))
        draw.line((32, y + lh - 4, 400, y + lh - 4), fill=(214, 230, 247, 255), width=1)

    # Bottom toolbar above 24px safe zone (3 buttons matching index.ux; AUTO badge appears only when enabled)
    for x, w, lbl in ((32, 82, "上一句"), (180, 72, "菜单"), (318, 82, "下一句")):
        draw.rounded_rectangle((x, 452, x + w, 486), radius=8, fill=(255, 255, 255, 255), outline=(110, 169, 230, 255), width=1)
        tw = draw.textlength(lbl, font=f_tool)
        draw.text((x + (w - tw) / 2, 460), lbl, font=f_tool, fill=(30, 86, 155, 255))
    return canvas.convert("RGB")


def render_watch_title(stage_file: str = "title1a.jpg", first_btn: str = "newgame_active.png") -> Image.Image:
    canvas = Image.new("RGBA", (432, 514), (244, 249, 255, 255))
    with Image.open(SRC / "common/ui" / stage_file) as top:
        canvas.paste(top.convert("RGBA"), (0, 0))
    with Image.open(SRC / "common/ui/title-lower-bg.jpg") as bot:
        canvas.paste(bot.convert("RGBA"), (0, 243))

    btn_dir = SRC / "common/ui/btn"
    full_buttons = [
        first_btn,
        "load_active.png",
        "gallery_active.png",
        "options_active.png",
    ]
    for idx, fname in enumerate(full_buttons):
        y = 289 + idx * 44
        with Image.open(btn_dir / fname) as bim:
            b_rgba = bim.convert("RGBA").resize((220, 28), Image.Resampling.LANCZOS)
            canvas.alpha_composite(b_rgba, (106, y))
    return canvas.convert("RGB")


def make_comparison(orig_im: Image.Image, watch_im: Image.Image, title: str, out_path: Path) -> None:
    # Left: original 1280x720 scaled to 640x360; Right: watch 432x514
    left = orig_im.convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
    board = Image.new("RGB", (640 + 432 + 60, 560), (22, 32, 46))
    draw = ImageDraw.Draw(board)
    f_hdr = load_font(18)
    draw.text((20, 14), f"{title} — 原作 1280×720 vs REDMI Watch 5 432×514", font=f_hdr, fill=(225, 240, 255))
    board.paste(left, (20, 100))
    board.paste(watch_im, (680, 44))
    board.save(out_path, format="PNG", optimize=True)


def find_sample_frames():
    """Find real frames from packed story chunks matching 1-sprite, 2-sprite, night-bg, and event-cg."""
    samples = {}
    for p in sorted(STORY.rglob("*.txt")):
        frames = json.loads(p.read_text("utf-8"))
        cur_bg = ""
        cur_sp = []
        for fr in frames:
            if "b" in fr:
                cur_bg = fr["b"]
            if "p" in fr:
                cur_sp = fr["p"]
            if "one_sprite" not in samples and len(cur_sp) == 1 and "/images/bg/" in cur_bg and len(fr.get("t", "")) > 8:
                samples["one_sprite"] = (cur_bg, cur_sp, fr.get("s", ""), fr["t"], fr.get("d", ""))
            if "two_sprites" not in samples and len(cur_sp) == 2 and "/images/bg/" in cur_bg:
                samples["two_sprites"] = (cur_bg, cur_sp, fr.get("s", ""), fr["t"], fr.get("d", ""))
            if "night" not in samples and cur_bg in (IMAGE_MAP.get("bg001n"), IMAGE_MAP.get("bg007n1o"), IMAGE_MAP.get("bg003n")) and len(cur_sp) >= 1:
                samples["night"] = (cur_bg, cur_sp, fr.get("s", ""), fr["t"], fr.get("d", ""))
            if "eventcg" not in samples and "/images/cg/" in cur_bg and len(cur_sp) == 0 and len(fr.get("t", "")) > 5:
                samples["eventcg"] = (cur_bg, cur_sp, fr.get("s", ""), fr["t"], fr.get("d", ""))
            if "dialogue" not in samples and "/images/bg/" in cur_bg and fr.get("s") and len(fr.get("t", "")) > 12:
                samples["dialogue"] = (cur_bg, cur_sp, fr["s"], fr["t"], fr.get("d", ""))
        if len(samples) == 5:
            break
    return samples


def main():
    syscg = parse_pak(FILES_DIR / "image/SYSCG.PAK")
    bgcg = parse_pak(FILES_DIR / "image/BGCG.PAK")
    charcg = parse_pak(FILES_DIR / "image/CHARCG.PAK")
    parts = parse_pak(FILES_DIR / "image/PARTS.PAK")

    samples = find_sample_frames()
    assert len(samples) >= 4, f"Missing samples: {samples.keys()}"

    # 1. Stop 2 Comparison 1: Title Screen + 4-stage Title State Screenshots
    t1_orig, _ = decode_pak_image(syscg, syscg["by_name"]["title1a"]["id"])
    t1_watch = render_watch_title("title1a.jpg", "newgame_active.png")
    make_comparison(t1_orig, t1_watch, "标题画面对照", SHOTS / "cmp-title.png")

    for stage_img, btn_img, out_name in (
        ("title1a.jpg", "newgame_active.png", "title-stage1-dream.png"),
        ("title2a.jpg", "selectstory_active.png", "title-stage2-summer.png"),
        ("title3a.jpg", "startair_active.png", "title-stage3-air.png"),
        ("title4a.jpg", "selectstory_active.png", "title-stage4-clear.png"),
    ):
        render_watch_title(stage_img, btn_img).save(SHOTS / out_name, optimize=True)

    # 2. Stop 2 Comparison 2: Dialogue Reading
    bg001_orig, _ = decode_pak_image(bgcg, bgcg["by_name"]["bg001"]["id"])
    mwin_orig, _ = decode_pak_image(parts, parts["by_name"]["MWIN1280_1"]["id"])
    dlg_orig = bg001_orig.copy()
    dlg_orig.alpha_composite(mwin_orig.resize((1280, 210)), (0, 510))
    d_bg, d_sp, d_spk, d_txt, d_date = samples["dialogue"]
    dlg_watch = render_watch_play(d_bg, d_sp, d_spk, d_txt, d_date)
    make_comparison(dlg_orig, dlg_watch, "正文阅读对照", SHOTS / "cmp-dialogue.png")

    # 3. Stop 2 Comparison 3: Sprite Scene
    s_bg, s_sp, s_spk, s_txt, s_date = samples["one_sprite"]
    sp_watch = render_watch_play(s_bg, s_sp, s_spk, s_txt, s_date)
    sp_orig = bg001_orig.copy()
    c_im, _ = decode_pak_image(charcg, charcg["by_name"]["cgmz10"]["id"])
    sp_orig.alpha_composite(c_im, (640 - c_im.width // 2, 720 - c_im.height))
    make_comparison(sp_orig, sp_watch, "立绘场景对照", SHOTS / "cmp-sprite.png")

    # 4. 5 Typical Sprite Scene Screenshots
    sp_watch.save(SHOTS / "sprite-01-center.png", optimize=True)

    p2_bg, p2_sp, p2_spk, p2_txt, p2_date = samples["two_sprites"]
    render_watch_play(p2_bg, p2_sp, p2_spk, p2_txt, p2_date).save(SHOTS / "sprite-02-pair.png", optimize=True)

    # Expr switch: use cgmz14 in same center position (empty date -> blank top-right)
    alt_sp = [[IMAGE_MAP["cgmz14"], s_sp[0][1], s_sp[0][2], s_sp[0][3], s_sp[0][4], "0", 1]]
    render_watch_play(s_bg, alt_sp, "观铃", "表情差分切换（同槽位覆盖无重复实例）", "").save(SHOTS / "sprite-03-expr.png", optimize=True)

    if "night" in samples:
        n_bg, n_sp, n_spk, n_txt, n_date = samples["night"]
    else:
        n_bg, n_sp, n_spk, n_txt, n_date = IMAGE_MAP["bg001n"], [[IMAGE_MAP["cgmz10n"], 172, 232, 130, 12, "0", 1]], "观铃", "夜晚差分背景（bg001n 独立保留）", ""
    render_watch_play(n_bg, n_sp, n_spk, n_txt, n_date).save(SHOTS / "sprite-04-night.png", optimize=True)

    e_bg, e_sp, e_spk, e_txt, e_date = samples["eventcg"]
    render_watch_play(e_bg, e_sp, e_spk, e_txt, e_date).save(SHOTS / "sprite-05-eventcg.png", optimize=True)

    print("RENDER_SCREENSHOTS_OK", len(list(SHOTS.glob("*.png"))))


if __name__ == "__main__":
    main()
