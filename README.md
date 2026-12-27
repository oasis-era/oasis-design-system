# Oasis Design System · 绿洲纪元品牌与视觉体系

`v0.1` 共创底稿 · 邀请企宣部主导共创，并与 AI 助手协同落地

> **在线交互预览与调色站（点击即看）**：[https://oasis-era.github.io/oasis-design-system/](https://oasis-era.github.io/oasis-design-system/)
> 离线备用：下载本仓库 ZIP 解压后，双击 `specimen/index.html`。

本仓库是品牌色彩体系、视觉调性与全公司人机协同规范的共同底本。研发侧已搭好科学图表配色、对比度校验与可编辑交接底稿；**品牌色彩体系、视觉气质与代表案例均为占位，期待企宣部主导定义，共同完善为 `v1.0`**。**企宣部 / 设计部拥有规范的审核与合并权。**

---

## 一眼看调性：左边别这样，右边这样

![紫蓝渐变 AI 味 vs 克制硬科技质感：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/04-brand-ai-slop-vs-hardtech.svg)

*对比 04 · 品牌气质与材质语言：紫蓝渐变、玻璃拟态、Emoji 装饰 → 中性石板灰 + 单一品牌强调色 + 单色线性图标*

<details>
<summary>展开另外 3 组视觉对照（配色 / 对比度 / 版式）</summary>

<br>

![彩虹色与红绿撞色 vs 色盲安全科学配色：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/01-palette-rainbow-vs-cud.svg)

*对比 01 · 色板与色觉可达性：彩虹色表与红绿撞色 → Okabe-Ito 色盲安全色 + 线型 / 形状双冗余*

![灰底灰字低对比 vs 高对比三级文字层级：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/02-contrast-gray-on-gray-vs-wcag.svg)

*对比 02 · 对比度与文字层级：灰底灰字 → 三级墨色 + 24 / 16 / 12 px 字号阶梯*

![信息墙拥挤、刻度重叠 vs 留白呼吸、直接标注：左侧错误示范与右侧规范示范对比](examples/good-vs-bad/03-layout-clutter-vs-signal.svg)

*对比 03 · 版式秩序与信息密度：满屏网格与重叠标签 → 克制的网格线、充足留白与对齐的直接标注*

</details>

---

## 企宣部如何参与体系共创

1. **主导品牌色彩与字体体系**：在预览站实时调色、校验明暗层级与对比度，导出标准品牌变量文件；或直接定义主辅色、强调色与字体方向，确认后锁定为 `v1.0`。
2. **把关视觉调性与正反判例**：审阅并增删 10 条视觉禁区与 4 组示范案例，确立绿洲统一的品牌气质。
3. **配合你们的 AI Agent 一起做设计**：直接把本仓库（含 [`AGENTS.md`](AGENTS.md)）交给企宣部自己的 AI 助手，它就能按这套体系辅助做配色延展、排版出图，或把你们的设计修订直接整理成 PR 交企宣部确认合并（也支持 GitHub 网页直接编辑，见 [`docs/CONTRIBUTING_DESIGNERS.md`](docs/CONTRIBUTING_DESIGNERS.md)，或飞书沟通）。

**边界提醒**

- 客户原稿、未公开资料、`.psd` / `.ai` / `.sketch` / `.fig` 等专有工程文件，以及任意 `> 5 MB` 的大文件留存内部设计存储，不入本仓库；
- 首选字体均为免费可商用开源字体（SIL OFL 1.1），本仓库不打包字体文件。

---

## 想找什么点这里

| 想找什么 | 点这里 | 内容 |
|---|---|---|
| 15 分钟审阅导读 | [`docs/DESIGN_REVIEW_PACKAGE.md`](docs/DESIGN_REVIEW_PACKAGE.md) | 本轮看什么、怎么反馈、要锁定哪些变量 |
| 审美立场与 10 条禁用清单 | [`philosophy/DESIGN_PHILOSOPHY.md`](philosophy/DESIGN_PHILOSOPHY.md) | 四条视觉支柱、10 条坏品味、占位变量清单 |
| 4 组可编辑视觉对照 | [`examples/good-vs-bad/README.md`](examples/good-vs-bad/README.md) | 四组正反判例与制作纪律 |
| 色板 / 字体 / 字号标准值 | [`tokens/README.md`](tokens/README.md) | 品牌色、中性灰、科学色板、字体栈、字号与间距 |
| 论文 / PPT / 网页 / 3D 交接要求 | [`rules/HANDOFF_SPEC.md`](rules/HANDOFF_SPEC.md) | 四大场景质量下限、2D / 3D 双文件交付要求 |
| 零命令行协作与网页改文件 | [`docs/CONTRIBUTING_DESIGNERS.md`](docs/CONTRIBUTING_DESIGNERS.md) | GitHub 网页端 3 步提交、飞书投递、上传前自查 |

---

## 给 AI Agent 的入口

> **完整执行手册请先读 [`AGENTS.md`](AGENTS.md)**（角色权责、两类任务步骤、校验命令与绝对红线）。

1. **必读顺序**：所有视觉 / 文案 / 排版任务先读 `philosophy/DESIGN_PHILOSOPHY.md` → `tokens/design_tokens.json` → `rules/HANDOFF_SPEC.md`；帮企宣部整理修改或反馈时先读 `docs/DESIGN_REVIEW_PACKAGE.md` → `docs/CONTRIBUTING_DESIGNERS.md`。
2. **不擅自改品牌占位**：`color.brand.*` 与 `font.family.brandDisplay` 仍标记为 `placeholder_pending_design_team`；未经企宣部 / 设计部确认，严禁改为已锁定，严禁绕过企宣部改写品牌规范。
3. **2D / 3D 双文件交付与工具脚本**：2D 同时交付高清预览 `.png` + 未转曲可编辑 `.svg` / `.pdf`（`svg.fonttype='none'`、`pdf.fonttype=42`、`savefig.bbox='standard'`，禁用 `DejaVu Sans`），优先调用 `tools/export_helpers.py` 与 `templates/oasis_journal.mplstyle`；3D 同时交付标准机位预览 `.png` + `.glb` + `.blend`，遵循 `tools/blender_studio_rig.py`（`1 BU = 1 m`、`+Y Up`、AgX、三点柔光、金属 Roughness 0.25–0.45 / 塑料与陶瓷 0.40–0.65、Base Color 不低于 `#141414`、导出排除 `REF_*`）。Web 界面优先引用 `tokens/oasis_tokens.css` 或 `tokens/design_tokens.json`：WCAG 2.1 AA（正文 ≥ 4.5 : 1）、等宽数字 `tabular-nums`、暗底 `#0B1120` 禁用纯黑。
4. **五条绝对红线**：不上传客户原稿 / 未公开资料 / 密钥 / `.psd` 等专有工程文件及 `> 5 MB` 大文件；不打包未授权字体；不触碰 10 条坏品味；不跳过真实渲染目视检查；不直接推送 `main` 或向外转发未授权内部材料。

<details>
<summary>展开校验命令与完整目录（研发与 AI Agent 参考）</summary>

<br>

```bash
# 1) 确定性视觉质检（支持 .svg / .html / .png / .jpg / .json / .glb）
python3 tools/visual_qa.py check <file> --profile <journal|web|ppt|general>
python3 tools/visual_qa.py check-dir <dir> --profile <journal|web|ppt|general>

# 2) Token 与 CSS 同步校验（改动 Token 后必跑）
python3 tools/token_loader.py check-css

# 3) 仓库内容边界扫描：凭据、本机路径、禁止的专有源文件与 > 5 MB 二进制
python3 tools/public_hygiene_check.py scan . --tracked-only --strict
```

- 品牌色 / 字体变更后运行 `python3 tools/token_loader.py export-css --out tokens/oasis_tokens.css` 保持 `tokens/oasis_tokens.css` 同步。
- 任何一条校验不通过，都不得把结果标记为“可交给企宣部 / 设计部精修”。

| 目录 / 文件 | 内容 | 主要维护者 |
|---|---|---|
| [`philosophy/DESIGN_PHILOSOPHY.md`](philosophy/DESIGN_PHILOSOPHY.md) | 视觉理念、四条支柱、10 条坏品味、品牌占位变量清单 | **企宣部 / 设计部** |
| [`tokens/`](tokens/README.md) | 单一事实源 `design_tokens.json`、使用指南与生成的 `oasis_tokens.css` | **企宣部 / 设计部锁定品牌变量** |
| [`rules/`](rules/README.md) | 四大场景规范与 2D / 3D 双向可编辑交接协议 | **企宣部 / 设计部** |
| [`examples/good-vs-bad/`](examples/good-vs-bad/README.md) | 4 张可编辑 SVG 正反判例与制作纪律 | **企宣部 / 设计部** |
| [`templates/`](templates/README.md) | 期刊图表样式模板、品牌覆写样板 | 企宣部 / 设计部与研发共同维护 |
| [`specimen/index.html`](specimen/index.html) | 零后端交互式规范预览站（在线：[oasis-era.github.io/oasis-design-system](https://oasis-era.github.io/oasis-design-system/)） | 企宣部 / 设计部审核，研发维护 |
| [`docs/`](docs/DESIGN_REVIEW_PACKAGE.md) | 审阅导读与零命令行协作指南 | 企宣部 / 设计部与研发共同维护 |
| [`tools/`](tools/) | 视觉质检、Token 加载与导出、3D 影棚机位、内容边界扫描工具 | 研发 / AI 维护 |
| [`AGENTS.md`](AGENTS.md) | AI Agent 执行手册 | 研发维护，企宣部 / 设计部审核 |
| `.github/` | 反馈 Issue 模板、`CODEOWNERS` 与预览站自动发布配置 | 仓库管理员与研发 |

- 科学色板：Okabe-Ito（公开学术色板）、Paul Tol（BSD-3-Clause）、Crameri Scientific Colour Maps v9.0.0（MIT）；禁用 `jet` / `rainbow` / `hsv`。
- 首选字体 `Inter`、`IBM Plex Sans`、`Source Han Sans SC` / `Noto Sans SC`、`Source Han Serif SC` / `Noto Serif SC`、`JetBrains Mono`、`IBM Plex Mono` 均为 SIL OFL 1.1；系统回退字体不随仓分发；本仓库不打包、不再分发任何字体文件。
- 规范体验反馈请使用 [Issue 模板](.github/ISSUE_TEMPLATE/design-feedback.yml)；规范、Token、判例与模板的修订通过 Pull Request 提交，由企宣部 / 设计部审阅合并。

</details>

---

文档与示意判例采用 `CC-BY-4.0`（[`LICENSE-DOCS.md`](LICENSE-DOCS.md)），代码、模板与 Design Tokens 采用 `Apache-2.0`（[`LICENSE`](LICENSE)）。
