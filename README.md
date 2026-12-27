# Oasis Design System

**公司视觉设计统一标准库** · `v0.1` 草案 · 等待企宣部 / 设计部审阅定稿

> [!TIP]
> **先看效果：点开在线交互预览站** → [https://oasis-era.github.io/oasis-design-system/](https://oasis-era.github.io/oasis-design-system/)
> 无需下载、无需安装，浏览器打开即用。
> 备用离线方式：下载本仓库 ZIP 解压后，双击 `specimen/index.html`，同样零安装、无需联网。

> [!IMPORTANT]
> **一句话看懂**：以后全公司对外宣传、汇报 PPT、科研论文图、软件界面、3D 硬件渲染，都按这套标准来做，告别“紫蓝 AI 味、彩虹色、灰底灰字、糊截图”。
>
> **谁说了算**：**企宣部 / 设计部拥有本库规范、品牌色、字体与判例的最终审核与合并权**。当前 `v0.1` 里的品牌主色（深洲青 `#0B5D6B`）和展示字体只是**临时占位**，等企宣部审阅并回填公司正式 VI 后锁定为 `v1.0`。

---

## 一眼看懂：我们反对什么，主张什么

**左边是错误示范，右边是规范示范。** 这几张对比图都可以直接在浏览器里打开，文字全部可编辑、可改字改色。

![紫蓝渐变 AI 味 vs 克制硬科技质感：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/04-brand-ai-slop-vs-hardtech.svg)

*对比 04 · 品牌气质与材质语言：紫蓝渐变、玻璃拟态、Emoji 装饰 → 中性石板灰 + 单一品牌强调色 + 单色线性图标*

![彩虹色与红绿撞色 vs 色盲安全科学配色：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/01-palette-rainbow-vs-cud.svg)

*对比 01 · 色板与色觉可达性：彩虹 `jet` 色表与纯红纯绿 → Okabe-Ito 色盲安全色 + 线型 / 形状双冗余*

<details>
<summary><strong>展开另外 2 张对比图（对比度与版式留白）</strong></summary>

<br>

![灰底灰字低对比 vs WCAG 达标的三级文字层级：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/02-contrast-gray-on-gray-vs-wcag.svg)

*对比 02 · 对比度与文字层级：灰底灰字（1.2–2.3 : 1）→ WCAG AA / AAA 三级墨色 + 24 / 16 / 12 px 字号阶梯*

![信息墙拥挤、刻度重叠 vs 留白呼吸、直接标注：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/03-layout-clutter-vs-signal.svg)

*对比 03 · 版式秩序与信息密度：满屏网格、光晕与重叠标签 → 克制的网格线、充足的留白与对齐的直接标注*

</details>

---

## 企宣部同事 3 步上手（不用懂代码、不用敲命令）

### 第 1 步 · 15 分钟快速看一遍

1. 打开 [在线交互预览站](https://oasis-era.github.io/oasis-design-system/)（或双击本地 `specimen/index.html`）：可以互动试色、切换色盲模拟、浏览 10 条坏品味与 4 张对比图，并在页面底部一键导出审阅意见。
2. 再读 1 页审阅导读：[`docs/DESIGN_REVIEW_PACKAGE.md`](docs/DESIGN_REVIEW_PACKAGE.md)，里面写清了本轮重点审阅的 4 件事和 15 分钟浏览节奏。

### 第 2 步 · 锁定公司正式品牌 VI

把公司正式**主色、辅助色、指定字体**定下来，同时对 **10 条避坑清单**给出增删或替换意见：

- 在预览站的「品牌主色变量实时试色器」里直接调色，页面会实时显示对比度是否达标，并可**一键复制品牌覆写 JSON**；
- 也可以直接把色值、字体名称和修改意见发到飞书协作群，由 AI 助手代为整理。

### 第 3 步 · 零命令行协同维护

- **方式 A（飞书直接发，最省事）**：把新图、色值表或修改意见发给你们的 AI 助手或协作群，由 AI 整理好提交申请并附前后对比图，企宣部同事只需在 GitHub 网页上点一下“同意并合并”。
- **方式 B（GitHub 网页直接改）**：打开要改的文件，点右上角**铅笔图标**修改文字；或进入目标文件夹，点 `Add file → Upload files` 拖拽传图（完整图文步骤见 [`docs/CONTRIBUTING_DESIGNERS.md`](docs/CONTRIBUTING_DESIGNERS.md)）。

> [!NOTE]
> **两条文件边界提醒**
> 1. **客户原稿、未公开商业材料、`.psd` / `.ai` / `.sketch` / `.fig` 等专有工程文件，以及任意超过 5 MB 的大文件**，继续放在公司网盘 / 设计存储，**不往本仓库传**。
> 2. 仓库推荐的首选字体全部是**免费可商用开源字体（SIL OFL 1.1）**，零版权风险；本仓库不打包任何字体文件。

---

## 我要找什么？

| 你想做什么 | 直接点这里 | 看什么 / 用来干嘛 |
|---|---|---|
| 15 分钟快速审阅 | [`docs/DESIGN_REVIEW_PACKAGE.md`](docs/DESIGN_REVIEW_PACKAGE.md) | 一页纸审阅导读：本轮看什么、怎么反馈、需要锁定哪些变量 |
| 互动试色、测色盲、导出审阅意见 | [在线交互预览站](https://oasis-era.github.io/oasis-design-system/) · 离线 [`specimen/index.html`](specimen/index.html) | 品牌主色实时试色与对比度、色觉缺陷模拟、10 条坏品味与 4 张判例 |
| 看审美立场与 10 条禁止的坏品味 | [`philosophy/DESIGN_PHILOSOPHY.md`](philosophy/DESIGN_PHILOSOPHY.md) | 四条视觉支柱、10 条坏品味逐条拆解、品牌占位变量清单 |
| 看 4 张可编辑对错对比图 | [`examples/good-vs-bad/README.md`](examples/good-vs-bad/README.md) | 色板、对比度、版式、品牌气质四组正反判例与制作纪律 |
| 查公司色板 / 字体 / 字号标准值 | [`tokens/README.md`](tokens/README.md) · [`tokens/design_tokens.json`](tokens/design_tokens.json) | 品牌色、中性灰、科学色板、字体栈、字号、间距与期刊尺寸 |
| 查论文 / PPT / 网页 / 3D 交接要求 | [`rules/HANDOFF_SPEC.md`](rules/HANDOFF_SPEC.md) · [`rules/README.md`](rules/README.md) | 四大场景质量下限、2D / 3D 双文件交付要求、交付自检表 |
| 零命令行提交与审阅指南 | [`docs/CONTRIBUTING_DESIGNERS.md`](docs/CONTRIBUTING_DESIGNERS.md) | GitHub 网页端 3 步提交、飞书投递通道、上传前自查清单 |
| 套用绘图与品牌覆写模板 | [`templates/README.md`](templates/README.md) | Matplotlib 期刊样式模板、品牌覆写 JSON 样板、字体与许可说明 |

---

## 给企宣部与研发 AI Agent 的读取与执行说明

> 如果你是 AI Agent（企宣部同事的通用 / 办公 / 设计 Agent，或研发侧工程 Agent），**请先完整阅读仓库根目录的 [`AGENTS.md`](AGENTS.md)**。它是本仓库面向 AI 的完整执行手册，包含角色权责、必读顺序、两类常见任务的操作步骤、校验命令与绝对红线。

### Agent 五条速查约定

1. **必读顺序**：所有视觉任务先读 `philosophy/DESIGN_PHILOSOPHY.md` → `tokens/design_tokens.json` → `rules/HANDOFF_SPEC.md`；帮企宣部整理修改或反馈时先读 `docs/DESIGN_REVIEW_PACKAGE.md` → `docs/CONTRIBUTING_DESIGNERS.md`。
2. **不改品牌锁定**：`color.brand.*` 与 `font.family.brandDisplay` 仍标记为 `placeholder_pending_design_team`；未经企宣部 / 设计部确认，严禁改为已锁定，严禁绕过企宣部改写品牌规范。
3. **2D / 3D 双文件交付**：2D 同时交付高清预览 `.png` + 未转曲可编辑 `.svg` / `.pdf`（`svg.fonttype='none'`、`pdf.fonttype=42`、`savefig.bbox='standard'`，禁用 `DejaVu Sans`）；3D 同时交付标准机位预览 `.png` + `.glb` + `.blend`。
4. **五条绝对红线**：不上传客户原稿 / 未公开资料 / 密钥 / `.psd` 等专有工程文件及 `> 5 MB` 大文件；不打包未授权字体；不触碰 10 条坏品味；不跳过真实渲染目视检查；不直接推送 `main` 或向外转发未授权内部材料。
5. **交付前本地校验**：

```bash
python3 tools/visual_qa.py check <file> --profile <journal|web|ppt|general>
python3 tools/visual_qa.py check-dir <dir> --profile <journal|web|ppt|general>
python3 tools/token_loader.py check-css
python3 tools/public_hygiene_check.py scan . --tracked-only --strict
```

- 2D 导出优先使用 `tools/export_helpers.py` 与 `templates/oasis_journal.mplstyle`；品牌色 / 字体变更后运行 `python3 tools/token_loader.py export-css --out tokens/oasis_tokens.css` 保持 `tokens/oasis_tokens.css` 同步。
- 3D 硬件与流场遵循 `tools/blender_studio_rig.py`：`1 BU = 1 m`、`+Y Up`、AgX、三点柔光、金属 Roughness 0.25–0.45 / 塑料与陶瓷 0.40–0.65、Base Color 不低于 `#141414`、导出时排除 `REF_*`。
- Web 界面优先引用 `tokens/oasis_tokens.css` 或 `tokens/design_tokens.json`：WCAG 2.1 AA（正文 ≥ 4.5 : 1）、等宽数字 `tabular-nums`、暗底 `#0B1120` 禁用纯黑。

### 仓库目录总览

| 目录 / 文件 | 内容 | 主要维护者 |
|---|---|---|
| [`philosophy/DESIGN_PHILOSOPHY.md`](philosophy/DESIGN_PHILOSOPHY.md) | 视觉理念、四条支柱、10 条坏品味、品牌占位变量清单 | **企宣部 / 设计部** |
| [`tokens/`](tokens/README.md) | 单一事实源 `design_tokens.json`、使用指南与生成的 `oasis_tokens.css` | **企宣部 / 设计部锁定品牌变量** |
| [`rules/`](rules/README.md) | 四大场景规范与 2D / 3D 双向可编辑交接协议 | **企宣部 / 设计部** |
| [`examples/good-vs-bad/`](examples/good-vs-bad/README.md) | 4 张可编辑 SVG 正反判例与制作纪律 | **企宣部 / 设计部** |
| [`templates/`](templates/README.md) | 期刊图表样式模板、品牌覆写样板 | 企宣部 / 设计部与研发共同维护 |
| [`specimen/index.html`](specimen/index.html) | 零后端交互式规范预览站 | 企宣部 / 设计部审核，研发维护 |
| [`docs/`](docs/DESIGN_REVIEW_PACKAGE.md) | 审阅导读与零命令行协作指南 | 企宣部 / 设计部与研发共同维护 |
| [`tools/`](tools/) | 视觉质检、Token 加载与导出、3D 影棚机位、内容边界扫描工具 | 研发 / AI 维护 |
| [`AGENTS.md`](AGENTS.md) | AI Agent 执行手册 | 研发维护，企宣部 / 设计部审核 |
| `.github/` | 反馈 Issue 模板、`CODEOWNERS` 与预览站自动发布配置 | 仓库管理员与研发 |

### 托管与字体许可说明

- **托管方式**：本仓库为 `oasis-era/oasis-design-system`，在线交互预览站由 `main` 分支自动发布至 [https://oasis-era.github.io/oasis-design-system/](https://oasis-era.github.io/oasis-design-system/)。仓库内容始终保持无敏、轻量与可公开发布的清洁标准。
- **内容红线**：任何**真实客户原稿、未公开融资 / 商业资料、未发表科研原图、密钥凭据、`.psd` / `.ai` / `.sketch` / `.fig` 等专有工程文件，以及任意超过 5 MB 的大文件**严禁提交进本仓库，均留存公司内部私有存储。
- **许可口径**：文档采用 **CC-BY-4.0**（见 [`LICENSE-DOCS.md`](LICENSE-DOCS.md)），代码、模板与 Design Tokens 采用 **Apache-2.0**（见 [`LICENSE`](LICENSE)）。
- **字体许可**：首选字体 `Inter`、`IBM Plex Sans`、`Source Han Sans SC` / `Noto Sans SC`、`Source Han Serif SC` / `Noto Serif SC`、`JetBrains Mono`、`IBM Plex Mono` 均为 **SIL OFL 1.1** 免费可商用开源字体；`Helvetica`、`Helvetica Neue`、`Arial`、`Georgia`、`SFMono-Regular` 等系统回退字体不随仓分发；本仓库不打包、不再分发任何字体文件。
- **科学色板**：Okabe-Ito（公开学术色板）、Paul Tol（BSD-3-Clause）、Crameri Scientific Colour Maps v9.0.0（MIT）；禁用 `jet` / `rainbow` / `hsv`。
- **参与与反馈**：规范体验反馈请使用 [Issue 模板](.github/ISSUE_TEMPLATE/design-feedback.yml)；规范、Token、判例与模板的修订通过 Pull Request 提交，由企宣部 / 设计部审阅合并。
