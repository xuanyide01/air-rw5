# 《AIR》→ REDMI Watch 5 移植版 (`com.antigravity.air.rw5`)

面向 **REDMI Watch 5**（`432×514` Xiaomi Vela QuickApp）的 **Visual Arts / Key《AIR》** 完整中文非官方移植工程，在严格控制在 `< 25 MB`（`24,153,649 B` / `2,605` 条目）包体上限的前提下，收录 **Dream / Summer / Air / 初空之章** 全量官方中文剧情、CG/背景/立绘、标题曲《夏影》与高清帧同步中文版 OP。

> **测试环境说明**：所有 UI、音画同步、立绘进退场、CG 鉴赏、3 角色线通关解锁逻辑与自动播放均已通过 `node:test` 全套单元测试（`10/10`）、[audit_package.py](tools/audit_package.py)（R1 内外双签名、ZIP CRC、全文件摘要、`1,714` 张图像解码、字体 0 缺字、Opus 音频头全部校验通过）及本地 Web 交互预览验证；`physicalDeviceTested: false`，尚未连接物理 REDMI Watch 5 实机测试。

---

## 标题界面四阶段展示

对齐原作进度解锁与标题美术演变：上方 `432×243`（`4:4:4 q=92`）展示 `1.67×` 居中放大裁剪后的高清主视觉与 `AIR` Logo，下方居中竖排展示 4 枚无边框原版亮蓝按键；点击第一枚按键先进入 `DREAM / SUMMER / AIR / 初空之章` 原版篇章选择画面后再开启剧情：

| 阶段 1：初始状态（`title1a` / `NEW GAME`） | 阶段 2：Dream 通关后（`title2a` / `SELECT STORY`） | 阶段 3：Summer 通关后（`title3a` / `START "AIR"`） | 阶段 4：Air 通关后（`title4a` / `SELECT STORY`） |
| :---: | :---: | :---: | :---: |
| ![Stage 1](screenshots/title-stage1-dream.png) | ![Stage 2](screenshots/title-stage2-summer.png) | ![Stage 3](screenshots/title-stage3-air.png) | ![Stage 4](screenshots/title-stage4-clear.png) |

---

## 阅读界面与核心画面预览

| 16:9 单人立绘与日期显示 | 双人同屏立绘与气泡对齐 | 夜幕差分与角色切换 | 全屏事件 CG 自动清场 |
| :---: | :---: | :---: | :---: |
| ![单人立绘](screenshots/sprite-01-center.png) | ![双人立绘](screenshots/sprite-02-pair.png) | ![夜幕差分](screenshots/sprite-04-night.png) | ![事件 CG](screenshots/sprite-05-eventcg.png) |

---

## 核心特性

- **包体、图标与编译规格**
  - 包名 / 应用名 / 版本：`com.antigravity.air.rw5` / `AIR` / `0.2.1`（`designWidth: 432`）
  - 签名包体积：**`24,153,649` 字节**（约 `23.03 MiB`，`< 25,000,000 B` 上限），ZIP 条目：**`2,605`**（`<= 4,100` 上限）
  - 应用图标：[src/common/logo.png](src/common/logo.png)（`192×192` 四角透明圆形 RGBA，由独立 `AIR` Logo 与 `BGCG.PAK:bg052` 蓝天白云合成）
  - 编译器：`aiot-toolkit 1.1.0` + 原图保留打包挂钩 + R1 双层重签名
- **完整中文剧本与原作进度流程**
  - 完整解析原作 `SCRIPT.PAK` 全部 **`26`** 个场景脚本，提取官方中文文本槽位，编译为 **`1,089`** 节点、**`49,211`** 帧（含 **`197`** 张静默 `OTHCG`/`EVENTCG` 视觉卡片、优先映射 `_zc` 中文化 `OTHCG`）、**`124`** 处分支选择与 **`15`** 个结局（Dream / Summer / Air / 初空之章，0 悬空跳转）。
  - 标题第一枚按钮与篇章解锁严格对齐原作标志位：仅在完成 **观铃（`0x2f29`）/ 佳乃（`0x2f2a`）/ 美凪（`0x2f2b`）** 全部 3 条角色线真结局（所有 Dream 坏结局/普通结局均不计入通关）并达成 `0x2f26` 后，方才解锁 **Summer 篇** 并演进至 `title2a` / **`SELECT STORY`**；通关 Summer（`0x2f27`）后演进至 `title3a` / **`START "AIR"`** 并解锁 **Air 篇**；通关 Air 真结局（`0x2f28`）后演进至 `title4a` / **`SELECT STORY`** 并解锁 **初空之章**；点击标题首键先进入 `scenario_menu_zc`（`DREAM / SUMMER / AIR / 初空之章`）篇章选择界面。
  - 原作标题页 `MUSIC` / `SELECT STORY` 与设置页 OP 入口整合为二级枢纽 **`GALLERY`（「CG 鉴赏 / OP 动画 / 章节选择」）**。
- **比例严谨的高清画面与字体子集**
  - 舞台按原作 `16:9` 严格式比 `0.3375 = 243/720` 排版，无顶部偏移裁切；按 `INIT`/`IMAGELOAD`/`DRAW` 事务语义对齐立绘进退场与 `EVENTCG` 清场。
  - `BGCG`（`133`）/ `EVENTCG`（`164`）/ `OTHCG`（`117`）采用高质量 JPEG（`q=58`），`CHARCG`（`501`）采用 `256` 色 `FASTOCTREE` RGBA PNG；完整区分昼/夕/夜时间差分（如 `bg001` / `bg001n` / `bg001y`）。
  - 内置静态子集字体 `src/common/air-text.ttf`（`NotoSansSC-VF` 静态实例化 `wght=400`，`3,232` 码位 / `3,233` 字形，`916,432 B`，**`0` 缺字**）。
- **《夏影》BGM 状态机与高画质帧同步 OP**
  - 标题曲使用 `MUSIC.PAK:trk07`（《夏影 -summer lights-》，`48 kbps` Opus，`175,010 ms`），由显式 `screenState` 控制：**仅在标题及标题直达的二级菜单播放，进入游戏正文与阅读菜单后立即静音并清空音源**（菜单中不显示冗余静音文字）。
  - 收录中文版 OP `AIR_OP_A_ZC.webm`：**`432×243 @ 6 fps`**，全分辨率 `16×9` 网格块差分跳过 `371` 个静态重复帧，保留 **`760`** 个关键帧（白色 Logo/标题卡帧采用 **`q=92, 4:4:4`** 保持如 Key Logo 等文字边缘锐利，常规画面 `q=62`），与 `40 kbps` Opus（`188,580 ms`）按经过毫秒数严格同步；支持从 `GALLERY` 观看，亦支持 `seen170` 序章第 `107` 帧内联触发。
- **阅读控制与自适应 UI**
  - 阅读文本框右上角严格仅显示剧情日期（如 `7月16日（星期日）`），无日期时保持留白。
  - 底部保留 **`上一句 / 菜单 / 下一句`** 三键；阅读菜单与系统设置提供 **4 档文字显示方式切换**（即时显示 `0 ms` / 快速逐字 `18 ms` / 标准逐字 `35 ms` / 慢速逐字 `60 ms`，播放中点击可立即显示整句）、**`24 / 26 / 28` 字号切换**、**`30` 档本地存档槽位**、以及 **自动播放**（开启后在文本框下方居中显示 **`AUTO`** 标识，支持 `慢速 / 标准 / 快速` 三档自动速度）。
- **已排除资源**：`MANUAL.PAK`、`MANUAL_DECK.PAK`、`SE.PAK`、`SYSSE.PAK`、`VOICE.PAK`、`VOICE1.PAK`、`SYSVOICE.PAK`。

---

## 本地构建与校验

### 环境要求
- **Node.js**（`v20+`，内置 `node:test`）与 **Python 3.11+**（`Pillow`、`numpy`、`fonttools`）
- **小米 Vela `aiot-toolkit 1.1.0`** 与 **`ffmpeg`**（用于提取 OP 关键帧与转码 Opus 音频）

### 常用命令

```bash
# 1. 提取/检查资源后重建静态子集字库
python tools/build_font.py

# 2. 运行全部单元测试（音频策略 / OP 同步时钟 / 剧本图 / 3 线解锁 / 立绘 / UI，共 10 项）
node --test tests/*.test.cjs

# 3. 编译并执行 R1 签名生成 .rpk / .bin
node tools/build.cjs

# 4. 校验包体积、ZIP 条目数、内外双签名、字体缺字与 Opus 音频头
python tools/audit_package.py

# 5. 生成四阶段标题与实机场景截图（至 screenshots/）
python tools/render_screenshots.py

# 6. 启动本地 Watch 5 (432x514) 交互式 Web 预览（http://127.0.0.1:43150/）
node tools/preview-server.cjs
```

---

## 安装使用

可前往本仓库 [Releases](../../releases) 页面下载签名安装包 **`air-rw5-v0.2.1.rpk`**（或 **`air-rw5-v0.2.1.bin`**），结合 [SHA256SUMS.txt](SHA256SUMS.txt) 校验完整性后，通过官方小米 Vela 工具链或 REDMI Watch 5 开发者环境安装使用。

---

## 版权声明

本仓库仅包含面向 REDMI Watch 5 的阅读器工程源码、资源转换脚本与测试套件。原作《AIR》的全部剧本、美术、音乐与角色版权归 **Visual Arts / Key / Prototype** 所有，请支持正版。
