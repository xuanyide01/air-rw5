# 《AIR》→ REDMI Watch 5 移植学习摘要

## 1. 复用项（来自 `relief-rw5` 与 `summer-rw5`）
- **快应用工程与构建链（复用 `e:\Antigravity\relief-rw5`）**：
  - `manifest.json`（432×514 watch、`system.storage`/`system.file`/`system.prompt`/`system.audio`）、`config-watch.json`、`quickapp.config.js`（阻止 `aiot-toolkit` 对预优化 PNG/JPEG 二次重压）。
  - `tools/build.cjs`（`aiot-toolkit 1.1.0` + `resource-plugin` hook）、`tools/repack-rpk.cjs`（16-byte 对齐尾注 + 重签名）、`tools/rpk_signature.py` 与 `tools/audit_package.py`（全量 CRC32 / RPK 签名 / 图像尺寸 / 字体字形 / Opus 音频头校验）。
- **阅读器核心模块（复用 `e:\Antigravity\relief-rw5/src/common/`）**：
  - `engine.js`（有界状态机、节点跳转、30 槽存档与 `migrations` 迁移、历史回退）、`auto-reader.js`、`chunk-codec.js`、`title-music.js`（`screenState` 驱动音频状态机，确保 `GAME` 下 BGM 为空）。
- **LucaSystem 归档与图像解码（参考 `D:\codex\移植项目\summer-rw5\源码\tools\`）**：
  - `luca_format.py` 与 `cz_images.py` 的 PAK 目录偏移扫描与 `CZ0/CZ3/CZ4` 16-bit LZW + 3 分段垂直 `cumsum` 解码思路。

## 2. 本作专项改动项（AIR / LucaSystem 特性）
- **剧本引擎与官方中文**：Steam 版《AIR》为 Prototype/LucaSystem 引擎（139 条 Opcode 表位于只读 `AIR.exe` 的 `EQU\0` 段），`SCRIPT.PAK` 含 26 个 `seen` 剧本与 9 个元数据表（`_varname`/`_varstr`/`_scr_label` 等）。官方简体中文内嵌在每条 `MESSAGE` 与 `SELECT` 指令的第 3 语言字段中（UTF-16LE）。
- **PAK 差分父表合成**：`BGCG.PAK`（12 项）、`EVENTCG.PAK`（42 项）、`CHARCG.PAK`（541 项）头部末尾附带 `uint16[count]` 差分父 ID 表，必须先递归解码父底图，再按 `CZ4` 头部 `(ofs_x, ofs_y)` 叠合补丁到 `(canvas_w, canvas_h)`，避免五官悬空或局部撕裂。
- **CZ1 调色板图像解码**：`SYSCG.PAK`（`logo0..2`）与 `PARTS.PAK`（`MWIN1280_0/1`、`SELWIN`）使用 `CZ1`（32bpp LZW 及 8bpp/248bpp 调色板+LZW），需补全 `CZ1` 解码器。
- **背景差分严格保留**：`bg001` / `bg001n`（夜）/ `bg001y`（夕）/ `bg003h`（昼晴等）必须在 `graph.json` 与 `image-map.json` 中精确保留原始后缀，禁止归一化。
- **立绘槽位状态机**：《AIR》立绘使用 2 个槽位（`slot 2` 与 `slot 258`，对应槽 0/1），坐标以 1280×720 底部锚点浮点数给出；需建立 1280×720 → 432×514 换算表，并按 `INIT 02ff`/`HAIKEI_SET` 与槽位覆盖实现幂等状态机。
- **标题阶段还原**：依据 `_varname` 中 `0x2f26/0x2f27/0x2f28`（Dream/Summer/Air 通关标志），按进度切换 `title1a` → `title2a` → `title3a` → `title4a`，标题曲采用剧本零引用的 `MUSIC.PAK:trk23`（《回想录 -reminiscences-》）。

## 3. UI 素材来源清单
- **来自 `SYSCG.PAK`**：`title1a..4a`（4 阶段标题背景）、`logo0` / `logo1280_0`（AIR 标题 Logo）、`title_menu`（标题主菜单按钮贴图）、`title_arrow`（菜单光标）、`scenario_bg`（目录/章节选择背景）、`CGM_BG0`（CG 鉴赏背景）、`MCM_BG1`（系统/存读档背景）。
- **来自 `PARTS.PAK`**：`MWIN1280_0` / `MWIN1280_1`（原作半透明蓝白渐变对话框）、`SELWIN`（原作选项条底框）、`system_menu_bg`（游戏内菜单底板）。
- **需自绘补充（在 `prepare_ui.py` 与 `reports/title.json` 注明）**：手表小屏高对比度触摸按钮底框/图标圆角遮罩（`logo.png` 192×192 圆形图标）、底部快捷操作条与存读档分页胶囊按钮，保持与原作天蓝/羽毛色调一致。
