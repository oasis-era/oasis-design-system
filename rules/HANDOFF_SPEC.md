# Oasis 场景规范与双向可编辑交接协议（HANDOFF_SPEC）

> 版本 v0.1 ｜ 读者：设计部同事、研发与 AI 代理 ｜ 配套：[设计理念](../philosophy/DESIGN_PHILOSOPHY.md) · [Design Tokens](../tokens/design_tokens.json) · [期刊样式模板](../templates/oasis_journal.mplstyle) · [视觉质检工具](../tools/visual_qa.py)

<a id="matrix"></a>
## 0. 30 秒速查：交付矩阵

| 场景 | 交付包 | 可编辑源格式 | 必须达到的质量下限 | 目标工具 |
|---|---|---|---|---|
| **场景一：顶刊科学图表** | 高分预览 PNG + 矢量 PDF + 可编辑 SVG + 绘图源码与图注 | `.svg`（`svg.fonttype='none'`，真实 `<text>`）+ `.pdf`（`pdf.fonttype=42`）+ `.py` | 单栏 85 mm / 双栏 174 mm；正文 6–7 pt（≥ 5.5 pt）；线宽 ≥ 0.5 pt；半色调 ≥ 300 DPI、线稿与组合图 ≥ 600 DPI；色盲安全色板 + 形状 / 线型冗余编码；图注写明误差棒定义（SD / SEM / 95% CI）与 n | Matplotlib + `templates/oasis_journal.mplstyle`；Figma（SVG）/ Adobe Illustrator（PDF） |
| **场景二：PPT 与汇报材料** | `.pptx` + `.pdf` 导出 + `assets/`（`@2x` PNG 与可编辑 SVG / 图表源码） | `.pptx`（原生文本框、表格、图表）+ 独立 `.svg` / `.py` 图表源 | 16:9（1920×1080 px / 13.333×7.5 in）；一页一个结论；正文 ≥ 14 pt（推荐 16–18 pt），脚注 ≥ 12 pt；每页 ≤ 3 个视觉焦点；配图 ≥ 2× / 300 DPI；零模糊截图、零终端原始表格粘贴 | PowerPoint / Keynote（导出 PDF 逐页核对）；图表源同场景一 |
| **场景三：Web 与 App 工程工作台** | 组件源码（或带 Variables 的 Figma 文件）+ Token 映射表 + 亮 / 暗双主题预览 + 质检报告 | 组件源码 + CSS 变量（由 `tokens/design_tokens.json` 生成）+ Figma Variables | Token 驱动，禁止散落硬编码色值；WCAG 2.1 AA（正文 ≥ 4.5:1，大字 / 控件 ≥ 3.0:1）；正文 12–14 px；4/8 px 间距栅格；深色底 `#0B1120` / `#1E293B`，禁用纯黑 `#000000`；遥测数字 `tabular-nums` | 浏览器 + 代码编辑器 / Figma（Variables）；图标 Lucide / Tabler / Phosphor |
| **场景四：3D 硬件、流场与机器人可视化** | 标准机位预览 PNG（中性影棚背景 + 比例 / 朝向参照）+ `.glb` + `.blend` + 渲染参数说明 | `.glb`（glTF 2.0 二进制，自包含）+ `.blend`（保留 `CAM_Studio`、灯光与修改器；> 5 MB 走私有目录或 Git LFS） | 主视角 50–85 mm 等效焦距（禁止广角畸变）；爆炸图 / 三视图 / 剖视用正交相机；相机锁定在 `CAM_Studio`；AgX（或 Filmic）+ Medium / Medium High Contrast；金属 Roughness 0.25–0.45、塑料 / 陶瓷 0.40–0.65；禁止 Roughness < 0.08 与 Base Color 低于 `#141414`；1 BU = 1 m，+Y Up | Blender（导出 `.blend` / `.glb`）；Three.js 或任意 glTF 查看器（审阅 `.glb`） |

**三句话记住全篇**

1. **双文件交付**：任何交付物都同时给「即时可看的预览图」和「能继续改的源文件」；二维文字永不转曲，三维必须同时有 `.glb` 和 `.blend`。
2. **先过机器检查再过人眼**：`visual_qa.py` 全项通过 + 真实渲染 / 实机检查通过，才允许标记为可交给设计部精修。
3. **公开仓零涉密**：不出现真实客户名、内部数据、本机路径；提交前跑 `python3 tools/public_hygiene_check.py scan --strict`（客户 / 项目词表另加 `--blocklist-file <private_blocklist_path>` 并人工复核）。

---

## 1. 通用底线（四个场景共同适用）

### 1.1 版权与许可
- 字体、图标、色板、素材只使用 **SIL OFL 1.1 / MIT / ISC** 等开源可商用许可（详见各场景与 `tokens/design_tokens.json`）。
- 默认字体族：`Inter` / `IBM Plex Sans`（拉丁）+ `Source Han Sans SC` / `Noto Sans SC`（中文）+ `JetBrains Mono`（等宽）。**禁止** Matplotlib 默认 `DejaVu Sans`。
- 色标只用 Okabe-Ito、Paul Tol（BSD-3-Clause）、Crameri Scientific Colour Maps v9.0.0（MIT）；**禁止** `jet` / `rainbow` / `hsv` 等彩虹色标，禁止红绿单独配对编码。

### 1.2 可访问性（默认 AA 及以上）
- 色觉缺陷（CVD）安全：分类信息同时用颜色 + 形状 / 线型 / 直接标签冗余编码，不依赖颜色单独传意。
- 文本对比度：Web / PPT / 界面正文 ≥ 4.5:1，大字与 UI 控件 ≥ 3.0:1（WCAG 2.1 AA）。
- 最小字号、线宽、分辨率按场景执行第 2–5 节；任何场景都不得低于其「质量下限」。

### 1.3 公开仓脱敏
- 公开仓内容不含：真实客户或项目名称、未发表科研原图、内部商业数据、本机绝对路径（用户家目录下的完整路径）、大体积专有源文件（`.psd`、`.ai`、> 5 MB 的 `.blend` / `.glb` 等）。
- 示例数据只使用公开数据集或完全合成的脱敏数据。
- 客户 / 项目名称与内部数据无法由公开工具自动判定：提交前用 `--blocklist-file <private_blocklist_path>` 指向私有词表做机械命中，再由提交者与设计部人工复核。

### 1.4 单一可信源
- 颜色、字号、间距以 `tokens/design_tokens.json` 为准；期刊图表数值以 `templates/oasis_journal.mplstyle` 为准。本文档与之冲突时，以 Token 与模板文件为准，并通过 Issue 反馈修订本文档。
- 设计部对规范、模板与示例拥有审核与合并权；研发与 AI 提交 Issue 或 PR。

---

<a id="scenario-journal"></a>
## 2. 场景一：顶刊科学图表（Scientific Figures）

### 2.1 三大顶刊硬指标对照

| 项目 | Nature | Science | Cell |
|---|---|---|---|
| 单栏宽 | 89 mm（3.50 in） | 55–57 mm | 85 mm |
| 双栏 / 全宽 | 183 mm（7.20 in） | 1.5 栏 120–121 mm；全宽 184 mm | 1.5 栏 114 mm；全宽 174 mm |
| 最大高度 | 170 mm | 以目标刊作者页为准 | 以目标刊作者页为准 |
| 字体 | 无衬线 Helvetica / Arial | 无衬线 Helvetica / Arial | 无衬线 Arial / Helvetica |
| 正文字号 | 印刷正文 5–7 pt | 约 7 pt（下限 5–6 pt） | 6–8 pt |
| 面板编号 | 8 pt 小写粗体（a, b, c） | 大写粗体（A, B, C） | 大写粗体（A, B, C） |
| 最小线宽 | 0.25 pt（Oasis 下限 0.5 pt） | 以目标刊作者页为准 | 以目标刊作者页为准 |
| 分辨率 | 半色调 ≥ 300 DPI；组合图 ≥ 500–600 DPI | 半色调 ≥ 300 DPI；栅格化线稿 1200 DPI | 照片 ≥ 300 DPI；组合图 ≥ 500 DPI；线稿 1000 DPI |
| 可编辑格式 | 矢量 PDF / EPS / AI | 矢量格式（以作者页为准） | 矢量格式（以作者页为准） |
| 色彩 | 优先 RGB；明确禁止 rainbow / jet 色标与红绿编码 | Oasis 统一执行色盲安全规则 | Oasis 统一执行色盲安全规则 |

> **投稿前复核**：以上参数检索于 2026-12-27，各刊投稿系统与作者指南会更新。最终投稿前必须到目标期刊作者页逐项复核；本表只作为设计阶段的安全基线。官方入口：[Nature formatting guide](https://www.nature.com/nature/for-authors/formatting-guide)、[Science information for authors](https://www.science.org/content/page/science-information-authors)、[Cell author resources](https://www.cell.com/cell/authors)。

### 2.2 Oasis 跨期刊安全默认值

对齐 `tokens/design_tokens.json` 与 `templates/oasis_journal.mplstyle`，未指定目标刊时一律按此执行：

| 项目 | Oasis 默认值 | 说明 |
|---|---|---|
| 画布宽度 | 单栏 `85 mm`；双栏 `174 mm` | 单栏对齐 Cell（Nature 89 mm 可直接容纳；投 Science 单栏时改为 `55 mm`）；双栏 174 mm ≤ Nature 183 mm、Science 184 mm，通用安全 |
| 最大高度 | `170 mm` | 对齐 Nature 上限 |
| 正文字号 | `6–7 pt`，下限 `≥ 5.5 pt` | 刻度标签 6–6.5 pt；图注与正文同号或略小，但不低于 5.5 pt |
| 面板编号 | `8 pt` 粗体，默认小写 `a, b, c` | 投 Science / Cell 时改为大写粗体 `A, B, C` |
| 线宽 | 坐标轴与刻度 `0.75 pt`；数据线 `1.25 pt`；最小 `≥ 0.5 pt` | 误差棒、网格线、刻度线不得低于 0.5 pt |
| 预览分辨率 | 线稿 / 组合图 PNG `600 DPI`；照片 `300 DPI` | 投稿按目标刊要求另行导出 |
| 字体 | `Inter` / `IBM Plex Sans` + `Source Han Sans SC` / `Noto Sans SC` | 目标刊指定 Helvetica / Arial 时按刊替换，并重新检查字宽与溢出 |
| 色板 | 分类：Okabe-Ito（默认）或 Paul Tol（BSD-3-Clause）；顺序：Crameri v9.0.0 `batlow` / `lipari`；发散：Crameri v9.0.0 `vik` / `roma`（MIT） | 全部 CVD 安全、可商用；具体数值以 Token 为准 |

### 2.3 色板选择规则

| 数据语义 | 推荐色板 | 规则 |
|---|---|---|
| 分类 / 离散（≤ 8 类） | Okabe-Ito（默认）；Paul Tol Bright / Muted（备选） | 超过 8 类时合并为「其他」或改用分面小图（small multiples），不得自造 10 色以上彩虹序列 |
| 连续 / 顺序（由低到高） | Crameri `batlow`（默认）；`lipari`（备选） | 感知均匀、灰度打印单调；不得截断色标而不标注 |
| 发散（围绕有意义中点） | Crameri `vik`（默认）；`roma`（备选） | 中点必须是 0、对照基线或有物理意义的阈值，并在色标上标出；非发散数据禁止用发散色板 |
| 循环（相位 / 角度） | Crameri `romaO` | 仅用于周期量，首尾颜色必须一致 |

- **冗余编码**：每条曲线 / 每组数据同时用「颜色 + 标记形状 + 线型」区分（例如实线圆点、虚线方块、点划线三角）；≤ 4 条系列优先直接标注在曲线旁，而不是依赖图例。
- **禁止**：`jet`、`rainbow`、`hsv`、纯红-纯绿配对、仅靠颜色区分关键结论、用渐变色填充无物理含义的装饰。

### 2.4 图表内容规范
- 每根坐标轴写「物理量 + 单位」，例如 `Temperature (°C)`、`Current density (mA cm⁻²)`；禁止裸单位或无单位数字；单位用 SI 与国际通用写法。
- **误差棒**：图注必须写明误差棒含义（`SD` / `SEM` / `95% CI`）、中心统计量（均值或中位数）、样本量 `n` 及其定义（生物学重复或技术重复）。误差棒是 `±` 还是非对称区间必须说明；`n < 10` 时叠加个体数据点。
- 柱状图不得只给柱高而隐藏分布；小样本一律叠加散点或改用点图 / 箱线图 + 散点。
- 禁用 3D 效果、阴影、渐变装饰；双 y 轴仅在必要时使用，并用颜色对应两侧轴标签；对数轴使用 10 的整数次幂刻度并标注底数。
- 面板编号位于子图左上角，与坐标轴保持统一内边距；同一组图字号、线宽、色板、面板编号风格必须一致。
- 数值精度统一（同一量级保留相同小数位），负号使用正确减号 `−`。

### 2.5 Matplotlib 落地规范

所有期刊图表从样式模板起步，并显式锁定以下 `rcParams`（要求 Matplotlib ≥ 3.6，从仓库根目录运行）：

```python
import matplotlib as mpl
import matplotlib.pyplot as plt

plt.style.use("templates/oasis_journal.mplstyle")  # 数值单一可信源

mpl.rcParams.update({
    # 可编辑性必设项（五条）
    "svg.fonttype": "none",        # SVG 保留 <text>，禁止转曲
    "pdf.fonttype": 42,            # PDF 嵌入 TrueType 子集，Illustrator 可编辑
    "ps.fonttype": 42,
    "svg.hashsalt": "oasis-v1",    # 固定 SVG id 哈希，重复导出 id 稳定、便于比对
    "savefig.bbox": "standard",    # 禁止静默继承 tight 裁剪，避免嵌套 <clipPath> 与坐标偏移
    # 显式 SIL OFL 字体栈（禁止回退到 DejaVu Sans）
    "font.family": "sans-serif",
    "font.sans-serif": ["Inter", "IBM Plex Sans", "Source Han Sans SC", "Noto Sans SC"],
    "axes.unicode_minus": True,
    # 尺寸与线宽（与 tokens/design_tokens.json 一致）
    "font.size": 7,
    "axes.labelsize": 7,
    "xtick.labelsize": 6.5,
    "ytick.labelsize": 6.5,
    "legend.fontsize": 6.5,
    "axes.linewidth": 0.75,
    "lines.linewidth": 1.25,
    "xtick.major.width": 0.75,
    "ytick.major.width": 0.75,
    "xtick.major.size": 3.0,
    "ytick.major.size": 3.0,
})

MM = 1 / 25.4  # 毫米转英寸

fig, ax = plt.subplots(figsize=(85 * MM, 60 * MM), layout="constrained")

# 语义化 gid：导入 Figma 后成为可读图层名
ax.set_gid("axes-main")
ax.xaxis.label.set_gid("label-x")
ax.yaxis.label.set_gid("label-y")
ax.set_xlabel("Time (s)")
ax.set_ylabel("Normalized signal (a.u.)")
(line,) = ax.plot(x, y, label="Control", gid="series-control")

# 三个文件一起导出：可编辑 SVG + 印刷 PDF + 高分 PNG 预览
fig.savefig("fig01_main_editable.svg")           # 给 Figma / Web
fig.savefig("fig01_main_print.pdf")              # 给 Illustrator / 投稿
fig.savefig("fig01_main_preview.png", dpi=600)   # 即时审阅
```

- 可编辑 SVG / PDF 用 `layout="constrained"` 控制边距，`savefig.bbox='standard'` 已在 `rcParams` 显式锁定，**不要**再传 `bbox_inches="tight"`（会引入嵌套裁剪并移动坐标）；PNG 预览可按需使用。
- 文本标签避免 Matplotlib mathtext，改用 Unicode 上下标（`m²`、`CO₂`、`μL`）；必须用公式时导出 PDF 交 Illustrator 处理——mathtext 在 SVG 中会被拆成多个 `<tspan>`，不要交给 Figma。
- `artist.set_gid(...)` 必须覆盖：坐标轴、每个数据系列、图例、色标、面板编号；同一张图内 gid 唯一。
- 导出后自检：SVG 源码中存在 `<text` 且保留 `viewBox`；PDF 用 `pdffonts` 能看到嵌入字体（TrueType / CID TrueType，非 Type 3）。

### 2.6 场景一交付包

```
fig01_main_v01/
├── fig01_main_preview.png      # 600 DPI（照片 300 DPI），即时审阅
├── fig01_main_editable.svg     # 可编辑 SVG：真实 <text>、保留 viewBox、语义 gid
├── fig01_main_print.pdf        # 矢量 PDF：fonttype 42，给 Illustrator 与投稿
├── fig01_main.py               # 绘图源码（固定随机种子，注明数据来源）
└── HANDOFF.md                  # 交付说明：图注（含误差棒定义与 n）、字体清单、色板、QA 结果
```

---

<a id="scenario-deck"></a>
## 3. 场景二：PPT 与汇报材料（Presentation Decks）

### 3.1 画布与版式
- 画布固定 **16:9**：`1920×1080 px` 或 `13.333×7.5 in`（PowerPoint 宽屏）；禁止 4:3 与随意自定义尺寸。
- **一页一个结论**：标题写成一句完整结论（主谓宾明确、可被证伪或执行），不写「实验结果」「方案对比」这类主题词；页面所有元素只服务这一个结论。
- 每页**最多 3 个视觉焦点**；超过 3 个时拆页，或把次要信息移入附录 / 备注页。
- 统一边距（建议左右 ≥ 64 px / 0.5 in，上下 ≥ 48 px）；标题、正文、图注各自对齐到同一条栅格线。

### 3.2 字号下限

| 元素 | 推荐 | 下限（不得低于） |
|---|---|---|
| 页标题 | 28–32 pt | 24 pt |
| 正文 / 要点 | 16–18 pt | **14 pt** |
| 图内标签 | 14–16 pt | 12 pt |
| 脚注 / 数据来源 | 12–13 pt | **12 pt** |
| 等宽代码 / 日志摘录（JetBrains Mono） | 13–14 pt | 12 pt |

- 正文字号下限 14 pt，推荐 16–18 pt；脚注与来源标注 ≥ 12 pt。任何文字不得低于 12 pt。

### 3.3 配图、表格与数据
- 配图必须是**嵌入的高分 PNG（≥ 2× 屏幕尺寸，或 ≥ 300 DPI）**，同时在交付包的 `assets/` 中附可编辑的 SVG 或图表源码（`.py` / `.pptx` 原生图表），保证设计部能改数、改字、改色。
- **禁止**：模糊的放大截图、从终端直接粘贴的原始表格 / 日志截图、低清网页截图、带他人水印或未授权素材。
- 终端表格与日志必须重排为原生 PPT 表格或图表：表头写单位，数值右对齐，等宽字体，统一小数位；超长日志只保留关键行，并在备注页给全文。
- 页面内图表沿用场景一的色板、冗余编码与误差棒规则（图注同样写明 SD / SEM / 95% CI 与 n）。
- 截图类素材必须重新在高分屏或矢量源上导出，不得二次放大。

### 3.4 色彩与字体
- 字体使用 Token 字体栈（`Inter` / `IBM Plex Sans` + `Source Han Sans SC` / `Noto Sans SC` + `JetBrains Mono`），并在 `.pptx` 中嵌入字体或随包附字体文件与许可说明。
- 浅色页默认底色 `#FFFFFF`，卡片 / 分区底 `#F8FAFC`；深色章节页底色 `#0B1120`，抬升面 `#1E293B`；**禁止纯黑 `#000000` 大面积铺底**。
- 强调色只用 `color.brand.*`（由设计部锁定）与 `color.semantic.*`（成功 / 警示 / 错误 / 信息）；同一页强调色不超过 2 种。

### 3.5 场景二交付包

```
deck_q4_review_v01/
├── deck_q4_review.pptx         # 可编辑主文件（原生文本、表格、图表）
├── deck_q4_review.pdf          # 逐页渲染核对用
├── assets/
│   ├── fig02_yield.svg         # 可编辑图表源
│   ├── fig02_yield@2x.png      # ≥ 2× / 300 DPI 嵌入图
│   └── fig02_yield.py          # 生成脚本
└── HANDOFF.md                  # 交付说明：结论清单、数据来源、字体清单、QA 结果
```

---

<a id="scenario-web"></a>
## 4. 场景三：Web 与 App 工程工作台（Web / App Workbench）

### 4.1 Token 驱动
- 所有颜色、字号、行高、间距、圆角、阴影必须引用 `tokens/design_tokens.json`（经 CSS 变量 / Tailwind 主题 / 设计工具 Variables 注入），**禁止**在组件里散落硬编码色值。
- 三层命名固定：`color.neutral.*`（中性灰阶与表面）、`color.brand.*` 与 `font.family.brandDisplay`（品牌主色与展示字体，**占位变量，由设计部锁定**）、`color.semantic.*`（按 `surface`、`border`、`text`、`status` 组织）。品牌色与品牌字体未锁定前只引用变量名，不写死具体色值。
- Token 变更走「设计部修改 → `tokens/design_tokens.json` 更新 → 组件自动生效」；组件代码不单独覆盖 Token。

```css
:root {
  /* 变量名示意；具体色值以 tokens/design_tokens.json 为准，组件内不写死色值 */
  --color-surface: var(--color-neutral-0);          /* 浅色 #FFFFFF */
  --color-surface-subtle: var(--color-neutral-50);  /* 浅色 #F8FAFC */
  --color-brand: var(--color-brand-primary);        /* 占位，待设计部锁定 */
  --color-status-success: var(--color-semantic-status-success);
  --color-status-warning: var(--color-semantic-status-warning);
  --color-status-danger: var(--color-semantic-status-danger);
  --color-status-info: var(--color-semantic-status-info);
}

[data-theme="dark"] {
  /* 深色表面同样引用 Token（基底 #0B1120、抬升面 #1E293B），禁止 #000000 */
  --color-surface: var(--color-semantic-surface-dark-canvas);
  --color-surface-raised: var(--color-semantic-surface-dark-panel);
}

.metric {
  font-family: "JetBrains Mono", ui-monospace, monospace;
  font-variant-numeric: tabular-nums;  /* 实时遥测 / 指标数字等宽，防跳动 */
}
```

### 4.2 字体与排版
- 字体栈（SIL OFL 1.1）：`Inter` / `IBM Plex Sans`（拉丁）+ `Source Han Sans SC` / `Noto Sans SC`（中文）+ `JetBrains Mono`（等宽 / 遥测 / 代码）。
- 界面正文默认 `14 px`，允许范围 **`12–14 px`**；低于 12 px 仅限非关键装饰信息且须设计部确认，默认禁止。
- 实时遥测、仪表盘指标、表格数值、日志时间戳一律 `font-variant-numeric: tabular-nums`；数值列右对齐，单位写在表头。
- 行高：正文 1.5–1.6；标题 1.2–1.3；中文不使用斜体强调。

### 4.3 色彩、对比度与主题
- **WCAG 2.1 AA**：正文文本 ≥ `4.5:1`；大字（≥ 24 px 常规或 ≥ 18.66 px 粗体）与 UI 控件 / 图形边界 ≥ `3.0:1`。亮色与暗色主题分别校验。
- 工作台表面：
  - 浅色：页面 `#FFFFFF`，次级表面 `#F8FAFC`；
  - 深色：基底 `#0B1120`（对应 `color.semantic.surface.darkCanvas`），抬升面 `#1E293B`（对应 `color.semantic.surface.darkPanel`）；**禁止纯黑 `#000000`**；组件中一律经 CSS 变量引用，不写死色值。
- 语义状态不得只靠颜色：图标 + 文本标签 + 颜色三者同时出现。
- 图表沿用场景一色板（Okabe-Ito / Paul Tol / Crameri），亮暗主题下分别校验 CVD 区分度。

### 4.4 间距、栅格与图标
- **4/8 px 间距栅格**：组件内部间距用 4 的倍数，布局节奏与区块间距用 8 的倍数（4 / 8 / 12 / 16 / 24 / 32 / 48 / 64 px）。
- 图标只用 **Lucide（ISC）、Tabler（MIT）、Phosphor（MIT）**，线宽统一（1.5–2 px），尺寸 16 / 20 / 24 px；禁止混用多套图标库或引入未授权图标。
- 点击目标 ≥ 32×32 px（桌面）或 44×44 px（触控）；焦点态可见，键盘可操作。

### 4.5 场景三交付包
- 组件源码（或带 Variables 的 Figma 文件）+ Token 映射表（组件属性 → Token 名）+ 亮 / 暗主题预览截图 + `python3 tools/visual_qa.py check <file> --profile web` 结果。
- 交付前必须在真实浏览器中打开并检查亮 / 暗两种主题、窄屏与宽屏各一档，不允许只凭代码或单元测试判定通过。

---

<a id="scenario-3d"></a>
## 5. 场景四：3D 硬件、流场与机器人可视化（3D Hardware / Flow Fields / Robotics）

### 5.1 统一相机机位（`CAM_Studio`）
- 所有相机与灯光放在独立集合 **`CAM_Studio`**，相机对象锁定位置与旋转（防止误操作改变构图）；渲染前检查集合内相机命名。
- **主视角（Hero）**：透视相机，等效焦距 **50–85 mm**（全画幅 36 mm 传感器口径），零广角边缘畸变；禁止 < 50 mm 广角、鱼眼或大角度俯仰。
- **爆炸图、三视图（正视 / 俯视 / 侧视）、剖视图**：一律使用**正交相机（Orthographic）**，保证尺寸可比、平行线不汇聚。
- 同一组图（系列、报告、产品页）共用同一套机位命名与参数，不逐张手调角度。
- 建议命名：`CAM_Hero_50mm`、`CAM_Hero_85mm`、`CAM_Ortho_Front`、`CAM_Ortho_Top`、`CAM_Ortho_Side`、`CAM_Ortho_Section`。

### 5.2 中性影棚灯光与色彩管理
- **三点柔光面光源**：主光（Key）色温 `5500–6000 K`，辅光（Fill）`6500 K`，加轮廓光（Rim）；面积光尺寸足够大以获得柔和阴影。
- 环境光使用**低饱和中性影棚 HDRI**；禁止霓虹色、彩色凝胶、强反光渐变背景。
- 色彩管理锁定视图变换 **AgX**（或 Filmic），外观（Look）使用中等对比档（`Medium Contrast` / `Medium High Contrast`；Blender AgX 中即 `AgX - Base Contrast` 至 `AgX - Medium High Contrast`）；同一组图锁定曝光与白平衡，禁止逐张改 Look。
- 关闭无意义的 **Bloom / Glare**（合成器 Glare 节点默认关闭；Blender 4.2 起 EEVEE 已移除 Bloom，需检查合成节点与后期）。
- 背景使用中性影棚灰阶（非纯白、非纯黑），保证硬件轮廓可辨。

### 5.3 材质物理真实性

| 材质类型 | Roughness 范围 | 说明 |
|---|---|---|
| 阳极氧化 / 拉丝金属 | `0.25–0.45` | Metallic = 1.0；Base Color 用金属反射色，不用黑色 |
| 哑光工程塑料 / 陶瓷 | `0.40–0.65` | Metallic = 0.0；避免塑料感过强的镜面高光 |
| 禁止：镜面眩光 | `< 0.08` | 除镜片等有明确物理依据的部件外一律禁止 |
| 禁止：吞光纯黑 | Base Color 低于 `#141414`（sRGB `0.08`） | 深色部件下限 `#141414`，每通道 sRGB ≥ 0.08 |

- 金属与电介质必须区分：裸金属 `Metallic = 1.0`，塑料 / 陶瓷 / 涂层 `Metallic = 0.0`；不得用「高光 + 黑底色」伪造金属。
- 同一产品的材质命名语义化（如 `MAT_Anodized_Alu`、`MAT_PC_Matte`），便于设计部替换。

### 5.4 流场与标量场可视化
- 标量场 / 流场色标只用 Crameri：顺序 `batlow` / `lipari`，发散 `vik` / `roma`；**禁止** rainbow / jet。
- 必须带**校准后的色标条与物理单位**（如 `u [m/s]`、`T [K]`、`|B| [mT]`），标明数值范围；数据被截断（clipping）时必须在图注写明上下限。
- 矢量场用流线 / 矢量箭头 + 幅值着色；箭头长度与参考箭头比例一致并给出参考标尺。
- 3D 流场用流线、等值面或粒子轨迹表达，避免不透明体渲染遮挡硬件结构；机器人可视化统一世界坐标系三轴与关节坐标系标注。

### 5.5 场景四交付包
- 标准机位预览 PNG（1920×1080 或 2400×1350；中性影棚背景；带比例尺 / 朝向三轴或已知尺寸参照）+ `.glb` + `.blend` + 渲染参数说明（相机、焦距、AgX Look、灯光色温、色标范围）。
- 导出与存储要求见 [6.2 三维双文件交付铁律](#handoff-3d)。

---

<a id="handoff-2d"></a>
## 6. AI ↔ 设计部双向可编辑交接协议

### 6.0 分工边界
- **AI / 研发产出 80 分可编辑基线**：数据正确、Token 合规、双文件齐全、通过全部机器质检与真实渲染检查、文字可编辑、零涉密。目标是设计部拿到后无需返工重画。
- **设计部精修到 100 分交付物**：品牌表达、版式与视觉层次打磨、最终审核与合并。设计部对规范、模板、示例有审核 / 合并权；研发与 AI 以 Issue / PR 参与。

### 6.1 二维双文件交付铁律（2D Dual-Artifact Rule）

任何二维视觉交付物必须**同时**包含：

1. **高分预览 `.png`**：`≥ 300 DPI`（图表线稿 600 DPI）或 `@2x` 屏幕倍率，用于即时审阅与群内确认；
2. **干净可编辑矢量源**：`.svg`（给 Figma / Web）和 / 或 `.pdf`（给 Adobe Illustrator / 期刊印刷），必须保留**真实可编辑 `<text>` 文字对象，绝不转曲（outlined paths）**。

强制 `rcParams`（与 2.5 节一致，缺一不可）：

| rcParam | 值 | 作用 |
|---|---|---|
| `svg.fonttype` | `'none'` | SVG 输出 `<text>` 而非字形路径，Figma 可编辑 |
| `pdf.fonttype` | `42` | PDF 嵌入 TrueType 子集，Illustrator 可改字 |
| `ps.fonttype` | `42` | EPS / PS 同理 |
| `svg.hashsalt` | `'oasis-v1'` | 固定 id 哈希，重复导出 id 稳定，便于版本比对 |
| `savefig.bbox` | `'standard'` | 禁止静默继承 tight 裁剪，避免嵌套 `<clipPath>` 与坐标偏移 |
| `font.sans-serif` | 显式 SIL OFL 字体栈（`Inter` / `IBM Plex Sans` / `Source Han Sans SC` / `Noto Sans SC`） | 禁止回退 `DejaVu Sans` |

- 保留 `viewBox`；不做会删除 `viewBox`、`id`、`<g>` 语义分组的「优化」（如默认参数的 SVGO 压缩）。
- 使用 `artist.set_gid(...)` 写入语义分组（坐标轴、系列、图例、色标、面板编号），保证导入 Figma 后图层可读。
- 交付前验收：SVG 源码存在 `<text`；PDF `pdffonts` 显示嵌入的 TrueType 字体；PNG 与矢量源内容一致。

#### Figma 与 Illustrator 导入陷阱对照表

| 现象 | 常见原因 | 正确做法 |
|---|---|---|
| 一行文字在 Figma 里被拆成多个文本层，改字后错位 | Matplotlib 把上下标、公式或混合样式标签拆成多个 `<tspan>`；Figma 按 `<tspan>` 拆层 | 普通标签避免 mathtext，改用 Unicode 上下标（`m²`、`CO₂`、`μL`）；需要公式时导出 PDF 交 Illustrator，不把含公式的 SVG 交 Figma |
| 文字变成路径，无法改字 | 在 Illustrator 执行「创建轮廓（Create Outlines）」；在 Figma 执行「轮廓化文本 / Flatten」；或导出时误设 `svg.fonttype='path'` | 可编辑源保持 `svg.fonttype='none'`、`pdf.fonttype=42`；交接验收先检查 `<text>` 与 `pdffonts`；转曲只允许出现在最终印刷 / 投稿副本上，且须另存文件名 |
| 接收方打开后字体被替换、字宽变化导致重叠或截断 | 接收方未安装字体，回退到系统字体，字宽度量不同 | 交付包附字体清单与开源来源（SIL OFL 1.1）；PDF 已内嵌 TrueType 子集；Figma 使用团队共享字体库；以目标机器真实渲染结果做视觉复核 |
| 图层出现多层嵌套的 `<clipPath>` 裁剪组，难以选中和编辑 | `bbox_inches='tight'` 或 `clip_on=True` 产生裁剪；二次清理工具又叠加 mask | 可编辑 SVG / PDF 用 `layout='constrained'` 且不加 `bbox_inches='tight'`；导入 Figma 后先解除多余裁剪组；禁止用会改写结构的压缩工具处理可编辑源 |
| 阴影、模糊、发光效果丢失，或整图变成位图 | Figma / Illustrator 不支持或仅部分支持 SVG `<filter>`（`feGaussianBlur`、`feDropShadow` 等） | 可编辑矢量源不使用 SVG 滤镜；需要阴影 / 发光只在高分 PNG 预览体现，或改用纯矢量分层表达 |
| 导入后坐标偏移、画布被裁 | 清理工具删掉了 `viewBox` 或改写了 `width` / `height` | 保留 `viewBox`；不做会移除 `viewBox`、`id`、`<g>` 的「优化」 |

#### 交付目录与命名
- 命名：`<名称>_preview.png`、`<名称>_editable.svg`、`<名称>_print.pdf`、`<名称>.py`；版本后缀 `_v01`、`_v02`。
- 交付包内附 `HANDOFF.md`：数据来源、字体清单、色板名称、误差棒与 n 的定义、QA 命令与结果。

<a id="handoff-3d"></a>
### 6.2 三维双文件交付铁律（3D Dual-Artifact Rule）

任何三维交付物必须**同时**包含：

1. **标准机位预览渲染 `.png`**：来自 `CAM_Studio` 锁定相机，中性影棚背景，带比例尺 / 朝向三轴或已知尺寸参照，用于即时审阅；
2. **可编辑三维资产**：
   - `.glb`（glTF 2.0 二进制，自包含贴图与材质，用于 Web / Three.js / 任意 glTF 查看器即时审阅）；
   - `.blend`（保留完整灯光、相机 `CAM_Studio`、修改器与程序化节点；贴图打包进文件或使用 `//textures/` 相对路径，保证设计部可直接继续编辑）。

**大文件存储边界**：单个 `.blend`（或 `.glb`）超过 **5 MB** 时不得直接提交到公开 Git 仓库，改存内部私有目录或 Git LFS，并在 `HANDOFF.md` 写明获取方式；公开仓只保留压缩后的预览图与参数说明。

#### Khronos glTF 2.0 与 Blender 导出检查表

| 项目 | 要求 | 说明 / 检查方法 |
|---|---|---|
| 单位 | 公制，`1 BU = 1 m` | Scene Properties → Units：Metric，Unit Scale `1.0`，Length `Meters` |
| 坐标轴 | 导出勾选 `+Y Up` | glTF 2.0 规范为 +Y 向上、右手系、米制；**禁止**手动把根对象旋转 90° 来「凑」朝向 |
| 变换 | `Ctrl+A → All Transforms` | 应用位置 / 旋转 / 缩放；导出前检查 `N` 面板旋转为 0、缩放为 1（装配体需保留原点时，在 `HANDOFF.md` 注明原点约定） |
| 修改器 | 导出时 `Apply Modifiers`；`.blend` 保留未应用的修改器 | `.glb` 结果确定可复现，`.blend` 保持可继续编辑 |
| 材质模型 | `Principled BSDF` 的 Metallic-Roughness 工作流 | glTF 核心 PBR；禁止用非 Principled 的自定义着色器直接导出 |
| 程序化节点 | `.glb` 前烘焙为图像贴图；`.blend` 保留程序化节点树 | Noise / Voronoi / ColorRamp / Bump 等节点无法写入 glTF |
| 贴图色彩空间 | `Base Color`：sRGB；`Normal` / `Roughness` / `Metallic` / `AO`：Non-Color | 颜色空间设错会导致发灰、发亮或法线异常 |
| 法线贴图 | 切线空间（Tangent Space），`+Y Up`（OpenGL 约定） | DirectX 风格（绿通道向下）必须翻转后再用；启用法线贴图时导出勾选 Tangents |
| ORM 通道打包 | 单张贴图：`R = AO`，`G = Roughness`，`B = Metallic` | 在 Blender 中用 `glTF Material Output` 节点组（旧版名为 `glTF Settings`）的 Occlusion 输入接入 AO，导出器写入 R 通道 |
| 贴图规格 | 边长 2 的幂；常用 1024–2048 px，上限 4096 px | 控制 `.glb` 体积；禁止 8K 贴图进仓 |
| 导出内容 | `.glb` 默认只导出网格与材质（不含灯光 / 相机）；`.blend` 保留 `CAM_Studio` 与灯光 | Web 端由渲染器统一布光；`.blend` 保证离线可复现 |
| 命名 | 对象、集合与材质数据块语义化（`Housing_Top`、`MAT_Anodized_Alu`） | 禁止 `Cube.001`、`Material.002` 之类默认名 |
| 预览渲染 | PNG ≥ 1920×1080；中性影棚背景；比例尺 / 三轴参照；附渲染参数 | 参数写入 `HANDOFF.md` 或同名 `_render.json`：相机名、焦距、AgX / Filmic 与 Look、灯光色温、色标范围 |

#### 交付目录与命名
- 命名：`<名称>_preview_<机位>.png`、`<名称>.glb`、`<名称>.blend`、`<名称>_render.json`；版本后缀 `_v01`。
- `.blend` 内 **Collection（只存放对象）** 固定：`GEO_*`（网格对象）、`CAM_Studio`（相机与灯光，锁定）、`REF_*`（比例参照，导出时排除）。**Material 是数据块，不属于任何 Collection**：材质数据块按 `MAT_*` 命名（如 `MAT_Anodized_Alu`），不建 `MAT_*` 集合。

<a id="handoff-reverse"></a>
### 6.3 反向交接：设计部 → AI / 研发（Reverse Handoff）

| 交接内容 | 设计部怎么做 | 落地位置与要求 |
|---|---|---|
| 品牌 Token（颜色、字体、字号、间距） | 在 Figma Variables 维护三层变量（`color.neutral.*` / `color.brand.*` / `color.semantic.*`），以 **DTCG 2025.10** 格式导出 JSON | 交由 AI / 研发合入 `tokens/design_tokens.json`；PR 附 Token diff 与受影响场景清单（图表 / PPT / Web / 3D 预览），由设计部审核合并 |
| 干净的 SVG 导出 | Figma 导出 SVG 时取消勾选 **Outline text（文字转轮廓）**，勾选保留 `id` 属性（如有），保留 `viewBox`，图层命名清晰（如 `fig/hero/camera-label`），不附加滤镜 | 放入对应 `examples/` 或交付包 `assets/`；同时导出 `@2x` PNG 预览；导入 Illustrator 的稿件改导 PDF |
| 参考判例与模板更新 | 在 `examples/good-vs-bad/` 增加或修订正反判例（一句理由 + 完全脱敏 / 合成数据）；修改 `templates/oasis_journal.mplstyle` 时同步 `tokens/design_tokens.json` | 判例必须附正反两张图与理由；模板与 Token 必须在同一次 PR 提交，保证研发重新生成时结果一致 |
| 品牌主色与字体锁定 | 在 Variables 中填入品牌主色、中英文字体并锁定，更新 `color.brand.*` 与 `font.family.brandDisplay` 占位值 | 同步更新 `templates/oasis_journal.mplstyle` 的字体栈与 `specimen/index.html` 展示页 |
| 体验反馈（研发 / AI → 设计部） | 按 `docs/CONTRIBUTING_DESIGNERS.md` 的 Issue 模板提交：场景 + 痛点 + 渲染前后对比图 | 由设计部评估后合并规范修订；AI 依据新 Token 重新生成 80 分基线 |

- 反向交接同样遵守脱敏要求：不得把客户项目原稿、未发表数据或本机绝对路径带入公开仓。
- 设计部合入后，AI / 研发须按新 Token 与模板重新生成受影响模板与示例，并重跑 6.4 节全部检查。

<a id="handoff-gate"></a>
### 6.4 交付前必过校验（Mandatory Pre-Handoff Verification Gate）

标记「可交给设计部精修」之前，以下三步必须全部通过，缺一不可：

**第一步：确定性视觉质检**

```bash
python3 tools/visual_qa.py check <file> --profile <journal|web|ppt|general>
```

覆盖项：文字截断（截字）、标签重叠、WCAG 对比度、最小字号、色觉缺陷区分度（CVD ΔE00）。`--profile` 按场景选择：顶刊图表 `journal`、演示文稿 `ppt`、网页与工作台 `web`、其余 `general`。
- 输入格式：`.svg`、`.html` / `.htm`、`.png` / `.jpg` / `.jpeg`、`.json`。PPT 检查导出的单页 PNG / SVG（`--profile ppt`）；3D 检查标准机位渲染的预览 PNG（`--profile general`）。

**第二步：真实渲染 / 实机视觉检查**
- 二维：在浏览器或目标软件（Figma / Illustrator / PowerPoint）中打开实际交付文件，确认零眩光、零重叠、外行可读；PPT 逐页导出图片检查；Web 在真实浏览器中检查亮 / 暗主题与窄 / 宽屏。
- 三维：用最终机位渲染预览并打开检查，确认无广角畸变、无镜面眩光、无吞光死黑、材质与比例可信；`.glb` 在查看器中打开确认贴图与朝向正确。
- 仅凭编译通过、单元测试全绿或脚本无报错，不得判定通过。

**第三步：公开仓卫生扫描**

```bash
python3 tools/public_hygiene_check.py scan --strict
# 需要扫描私有客户 / 项目词表时追加（词表只存私有目录，不进公开仓）
python3 tools/public_hygiene_check.py scan --strict --blocklist-file <private_blocklist_path>
```

- **工具机械拦截（`--strict`）**：凭据与密钥、禁止提交的源文件扩展名（`.psd`、`.ai` 等）、> 5 MB 的二进制文件（含 `.blend` / `.glb`）、本机绝对路径与私有 IP。
- **必须人工复核（工具无法单独判定）**：真实客户 / 项目名称、内部商业数据、未发表科研原图——先由 `--blocklist-file` 指向私有词表做机械命中，再由提交者与设计部逐项确认。
- 任何命中项必须清零后才允许提交。

#### 交付自检表

- [ ] 双文件齐全：2D 有高分 PNG + 可编辑 SVG / PDF（真实 `<text>`，未转曲）；3D 有标准机位 PNG + `.glb` + `.blend`
- [ ] `python3 tools/visual_qa.py check <file> --profile <...>` 全项通过
- [ ] 真实渲染 / 实机检查通过（零眩光、零重叠、外行可读）
- [ ] `python3 tools/public_hygiene_check.py scan --strict` 无命中；客户 / 项目词表经 `--blocklist-file` 扫描并人工复核
- [ ] 色板、字号、线宽、间距来自 `tokens/design_tokens.json` 与 `templates/oasis_journal.mplstyle`
- [ ] 误差棒定义（SD / SEM / 95% CI）、中心统计量与 n 已写入图注（科学图表）
- [ ] `HANDOFF.md` 写明数据来源、字体清单、相机 / 灯光 / 色标参数与 QA 结果

---

## 7. 相关文件

- [设计理念与坏品味清单](../philosophy/DESIGN_PHILOSOPHY.md)
- [Design Tokens](../tokens/design_tokens.json)
- [期刊图表样式模板](../templates/oasis_journal.mplstyle)
- [正反视觉判例](../examples/good-vs-bad/)
- [设计部协作指南](../docs/CONTRIBUTING_DESIGNERS.md)
- [视觉质检工具 visual_qa.py](../tools/visual_qa.py)
- [公开仓卫生扫描 public_hygiene_check.py](../tools/public_hygiene_check.py)
- [规范索引（rules/README.md）](README.md)

---

## 8. 维护与版本

- 维护：设计部审核合并；研发与 AI 通过 Issue / PR 提交修订建议。
- 版本：v0.1（2026-12-27）。期刊指标来源检索日期 2026-12-27，投稿前以目标期刊作者页为准。
- 本文档为公开文档，不含任何客户名称、内部数据或机器路径。
