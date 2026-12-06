"""Build static subset TTF font for AIR RW5 (NotoSansSC-VF wght=400, desubroutinize=True, hinting=False)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"e:\Antigravity\air-rw5")
SOURCE = Path(r"C:\Windows\Fonts\NotoSansSC-VF.ttf")
OUT_FONT = ROOT / "src/common/air-text.ttf"
STOP1_REP = ROOT / "reports/stop1"

OUT_FONT.parent.mkdir(parents=True, exist_ok=True)
STOP1_REP.mkdir(parents=True, exist_ok=True)


def collect_strings(val, chars: set[str]) -> None:
    if isinstance(val, str):
        chars.update(val)
    elif isinstance(val, list):
        for x in val:
            collect_strings(x, chars)
    elif isinstance(val, dict):
        for x in val.values():
            collect_strings(x, chars)


def main():
    chars = set(chr(x) for x in range(32, 127))
    for fp in (ROOT / "converted/frames").glob("*.json"):
        collect_strings(json.loads(fp.read_text("utf-8")), chars)
    chars.update((ROOT / "converted/graph.json").read_text("utf-8"))
    chars.update((ROOT / "converted/gallery.json").read_text("utf-8"))

    ui_strings = (
        "AIR夏空青空鸟之诗回想录开始游戏继续阅读章节选择目录CG鉴赏OP动画系统设置"
        "DreamSummerAir初空之章神尾观铃雾岛佳乃远野美凪国崎往人神奈备命柳也里叶"
        "返回确认取消保存进度读取进度自动阅读自动速度文字速度字体大小标准大号关闭开启"
        "已通关未解锁点击切换上一页下一页上一组下一组返回列表返回标题返回游戏下一章上一句下一句菜单"
        "快速存档第页共个栏位删除覆盖确认覆盖加载中阅读完毕背景音乐音量静音开关"
        "夏影自动中即时显示快速逐字标准逐字慢速逐字显示方式标题音乐开始播放中文版"
        "观铃佳乃美凪Summer·Air背景0123456789·：，。！？…—“”‘’（）《》/"
    )
    chars.update(ui_strings)
    index_ux = ROOT / "src/pages/index/index.ux"
    if index_ux.exists():
        chars.update(index_ux.read_text("utf-8"))
    chars.discard("\ufeff")

    vf = TTFont(SOURCE)
    static_font = instancer.instantiateVariableFont(vf, {"wght": 400})

    cmap = static_font.getBestCmap()
    missing = sorted(c for c in chars if not c.isspace() and ord(c) >= 32 and ord(c) not in cmap)
    coverage = {ord(c) for c in chars if ord(c) >= 32 and (not c.isspace() or c == " ") and ord(c) in cmap}

    options = subset.Options()
    options.layout_features = []
    options.drop_tables += ["BASE", "GSUB", "GPOS", "VORG", "vhea", "vmtx"]
    options.desubroutinize = True
    options.hinting = False

    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=coverage)
    subsetter.subset(static_font)

    for name in static_font["name"].names:
        if name.nameID in (1, 3, 4, 6, 16):
            name.string = "AIRWatchText".encode(name.getEncoding(), errors="replace")

    static_font.save(OUT_FONT)
    verify_tt = TTFont(OUT_FONT)
    assert "CFF " not in verify_tt, "Subset font must not contain CFF table"
    verify_cmap = set(verify_tt.getBestCmap())
    assert coverage <= verify_cmap, f"Subset cmap mismatch: {coverage - verify_cmap}"

    report = {
        "font": "AIRWatchText",
        "source": str(SOURCE),
        "instancedAxis": {"wght": 400},
        "desubroutinize": True,
        "hinting": False,
        "codepoints": len(coverage),
        "glyphs": len(static_font.getGlyphOrder()),
        "missingChars": missing,
        "fontBytes": OUT_FONT.stat().st_size,
        "path": "/common/air-text.ttf",
    }
    (STOP1_REP / "text-font.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    print("BUILD_FONT_OK", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
