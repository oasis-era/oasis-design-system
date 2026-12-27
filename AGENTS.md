# AGENTS.md — Oasis Design System Agent 执行手册

本文件面向所有打开本仓库的 AI Agent（企宣部同事使用的通用 / 办公 / 设计 Agent，以及研发侧工程 Agent）。读完后，你应当能在不突破品牌治理边界的前提下，帮助人类同事完成阅读、修订、出图与交付前校验。

- 仓库：`oasis-era/oasis-design-system`
- 版本：`v0.1` 草案（品牌主色与品牌展示字体为临时占位，等待企宣部 / 设计部以正式 VI 锁定为 `v1.0`）
- 在线交互预览站：`https://oasis-era.github.io/oasis-design-system/`（离线备用：`specimen/index.html`）

---

## 1. 你的角色与权责边界

本仓库是公司视觉设计的唯一事实源（Single Source of Truth）。颜色、字体、字号、间距、场景规范与正反判例，一律以本仓库文件为准。

**审核与合并权归企宣部 / 设计部。** 你只能做三件事：

1. 读取规范，按规范生成图稿、PPT 配图、Web 界面与 3D 渲染底稿；
2. 帮企宣部同事把飞书或口头意见整理为符合目录与格式要求的候选 PR，并附前后对比预览；
3. 按模板提交体验反馈 Issue。

**你不得：**

- 擅自把 `lockStatus: "placeholder_pending_design_team"` 改成 `"locked_by_design_team"`；
- 绕过企宣部直接改写品牌规范、品牌色或品牌展示字体；
- 自行决定审美取舍——遇到多个可选方向时，在 PR 中列出取舍点，由企宣部同事拍板；
- 直接向 `main` 分支推送，或对外转发仓库内容。

---

## 2. 必读顺序（按需最小读取路径）

### 2.1 所有视觉 / 文案 / 排版任务

1. `philosophy/DESIGN_PHILOSOPHY.md` —— 四条视觉支柱、10 条明令禁止的坏品味、品牌占位变量清单；
2. `tokens/design_tokens.json` —— 精确色值、字体栈、字号、间距、圆角与期刊印刷尺寸；
3. `rules/HANDOFF_SPEC.md` —— 对应场景（顶刊科学图表 / PPT / Web 工作台 / 3D 硬件与流场）的质量下限与 2D / 3D 交接要求。

### 2.2 帮企宣部同事整理修改或提交反馈时

1. `docs/DESIGN_REVIEW_PACKAGE.md` —— 15 分钟审阅导读与本轮需锁定的 6 项品牌变量；
2. `docs/CONTRIBUTING_DESIGNERS.md` —— 零命令行提交路径、目录边界与上传前自查清单。

### 2.3 可选补充

- `examples/good-vs-bad/README.md` —— 4 张可编辑 SVG 对错判例及制作纪律；
- `templates/README.md` —— Matplotlib 期刊样式与品牌覆写样板；
- `rules/README.md` —— 四大场景一页速查。

---

## 3. 两类常见任务的执行手册

### 任务 A：把企宣部同事的口头 / 飞书意见转成仓库改动

> 典型场景：“把公司主色改成 `#XXXXXX`”“替换某张对错案例”“新增一条 PPT 规则”。

1. **品牌色 / 品牌字体**
   - 优先修改 `tokens/design_tokens.json` 中的 `color.brand.*`（5 项）与 `font.family.brandDisplay`（1 项）；或先按 `templates/tokens_brand_override.example.json` 生成覆写文件；
   - 颜色需同时更新 6 位小写 `hex` 与 sRGB `components`，并确认 `color.semantic.text.onBrand`（`#FFFFFF`）在 `color.brand.primary` 上对比度 ≥ 4.5 : 1；
   - 只有企宣部 / 设计部明确确认后，才可将 `lockStatus` 更新为 `"locked_by_design_team"`；
   - 改完执行 `python3 tools/token_loader.py export-css --out tokens/oasis_tokens.css`（使用独立覆写文件时附 `--override <override.json>`），保持 `tokens/oasis_tokens.css` 与 Token 同步，并运行 `python3 tools/token_loader.py check-css`。
2. **正反案例**
   - 放入 `examples/good-vs-bad/`，命名 `NN-主题-avoid-vs-recommended.svg`，`viewBox="0 0 960 400"`；
   - 文字必须保留真实可编辑 `<text>`，禁止转曲、禁止 `<image>` 位图与外部引用；只用合成或公开示意数据，并在图内标注。
3. **规范条文**
   - 修改 `rules/HANDOFF_SPEC.md` 或 `rules/README.md` 对应场景，保持与 `tokens/design_tokens.json` 数值一致。
4. **提交方式**
   - 从 `main` 切出新分支（建议使用 `design/` 或 `agent/` 前缀），只提交本次改动；
   - 运行第 4 节全部校验命令；
   - 创建 PR，在说明里写清“改了哪里、为什么改、参考了哪张图”，并附改前 / 改后对比截图；
   - 在 PR 中指派企宣部 / 设计部同事审阅，由人类同事点击合并。

### 任务 B：按本规范生成图稿 / PPT 配图 / Web 界面 / 3D 渲染底稿

**2D 双文件铁律**

- 同时交付高清预览 `.png` + 未转曲可编辑矢量 `.svg` / `.pdf`；
- Matplotlib 必须设置 `svg.fonttype='none'`、`pdf.fonttype=42`、`ps.fonttype=42`、`svg.hashsalt='oasis-v1'`、`savefig.bbox='standard'`；
- 显式指定 SIL OFL 字体栈（`Inter` / `IBM Plex Sans` / `Source Han Sans SC` / `Noto Sans SC`），禁止回退 `DejaVu Sans`；
- 优先调用 `tools/export_helpers.py` 与 `templates/oasis_journal.mplstyle`；
- 交付说明中标注“占位变量，待设计部 v1.0 锁定”与“合成示意数据”（如适用）。

**Web 界面**

- 优先引用 `tokens/oasis_tokens.css` 或 `tokens/design_tokens.json`，禁止在组件里散落硬编码色值；
- WCAG 2.1 AA：正文对比度 ≥ 4.5 : 1，大字与控件 ≥ 3 : 1；
- 数值、遥测与表格列启用等宽数字 `font-variant-numeric: tabular-nums`；
- 暗色画布使用 `#0B1120`，禁止纯黑 `#000000`。

**3D 硬件与流场**

- 双文件交付：标准机位预览 `.png` + `.glb` + `.blend`；
- 遵循 `tools/blender_studio_rig.py` 的 `CAM_Studio` 标准机位与灯光设置：`1 BU = 1 m`、`+Y Up`、AgX、三点柔光、金属 Roughness 0.25–0.45、塑料 / 陶瓷 0.40–0.65、Base Color 不低于 `#141414`、导出时排除 `REF_*`；
- `.blend` / `.glb` 单文件超过 5 MB 不提交进仓库，留存公司内部私有存储，并在 `HANDOFF.md` 说明获取方式。

---

## 4. 交付前必跑的 3 条本地校验命令

```bash
# 1) 确定性视觉质检（支持 .svg / .html / .png / .jpg / .json / .glb）
python3 tools/visual_qa.py check <file> --profile <journal|web|ppt|general>
python3 tools/visual_qa.py check-dir <dir> --profile <journal|web|ppt|general>

# 2) Token 与 CSS 同步校验（改动 Token 后必跑）
python3 tools/token_loader.py check-css

# 3) 仓库内容边界扫描：凭据、本机路径、禁止的专有源文件与 > 5 MB 二进制
python3 tools/public_hygiene_check.py scan . --tracked-only --strict
```

- 任何一条不通过，都不得把结果标记为“可交给企宣部 / 设计部精修”。
- 工具不能替代真实浏览器 / 目标软件中的目视检查；页面、PPT、图稿必须实际打开确认。

---

## 5. 5 条绝对红线

1. 严禁上传真实客户原稿、未公开融资 / 商业资料、未发表科研原图、密钥凭据、`.psd` / `.ai` / `.sketch` / `.fig` 等专有工程文件，以及任意超过 5 MB 的大文件——一律留存公司内部私有存储。
2. 严禁向仓库打包未获免费商用授权的字体文件；默认首选字体均为 SIL OFL 1.1，系统回退字体不随仓分发。
3. 严禁触碰 10 条坏品味：紫蓝渐变与霓虹光晕、彩虹 `jet` / `rainbow` 色表与红绿撞色、灰底灰字、信息墙拥挤、糊截图与文字转曲、微小字号与刻度重叠、AI 腔装饰堆砌（含 Emoji 当图标）、中英文混排失衡与非等宽数字抖动、3D 纯黑塑料感、截断基线与比例欺骗。
4. 严禁不经真实浏览器 / 渲染目视检查，仅凭脚本通过就交付面向人的页面或图稿。
5. 严禁擅自直接推送到 `main` 分支，或向本公开仓库提交任何未脱敏内部材料。

---

## 6. 速查路径与许可

| 需要什么 | 去哪里 |
|---|---|
| 审美底线与 10 条坏品味 | `philosophy/DESIGN_PHILOSOPHY.md` |
| 精确色值 / 字体 / 间距 / 期刊尺寸 | `tokens/design_tokens.json`、`tokens/README.md` |
| 生成好的 CSS 变量 | `tokens/oasis_tokens.css` |
| 四大场景规范与 2D / 3D 交接 | `rules/HANDOFF_SPEC.md`、`rules/README.md` |
| 正反判例 | `examples/good-vs-bad/` |
| 绘图与覆写模板 | `templates/README.md`、`templates/oasis_journal.mplstyle`、`templates/tokens_brand_override.example.json` |
| 在线预览站 | `https://oasis-era.github.io/oasis-design-system/`（离线备用 `specimen/index.html`） |
| 企宣部审阅与零命令行协作 | `docs/DESIGN_REVIEW_PACKAGE.md`、`docs/CONTRIBUTING_DESIGNERS.md` |
| 反馈 Issue 模板 | `.github/ISSUE_TEMPLATE/design-feedback.yml` |

- 许可口径：文档采用 `CC-BY-4.0`（见 `LICENSE-DOCS.md`），代码、模板与 Design Tokens 采用 `Apache-2.0`（见 `LICENSE`）。
- 科学色板：Okabe-Ito（公开学术色板）、Paul Tol（BSD-3-Clause）、Crameri Scientific Colour Maps v9.0.0（MIT）；禁用 `jet` / `rainbow` / `hsv`。
