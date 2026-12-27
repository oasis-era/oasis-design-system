# 通用视觉样式模板与品牌覆盖样板（`templates/`）

本目录提供开箱即用的开源可商用基础模板，所有色值、字号、线宽与字体栈均与 [`../tokens/design_tokens.json`](../tokens/design_tokens.json) 保持严格一致。

---

## 1. 目录清单

| 文件 | 适用对象 | 核心用途 |
|---|---|---|
| [`oasis_journal.mplstyle`](./oasis_journal.mplstyle) | 科研人员、算法工程师、AI 绘图脚本 | 顶刊级 Matplotlib 样式表：强制输出文字不转曲的可编辑 SVG/PDF、300 DPI、`savefig.bbox: standard` + `constrained_layout` 锁定 85 mm 单栏物理画幅、Okabe-Ito 7 色默认线条循环与 0.75 pt / 1.25 pt 线宽层级 |
| [`tokens_brand_override.example.json`](./tokens_brand_override.example.json) | 品牌与视觉设计师 | W3C DTCG 2025.10 最小品牌覆盖样板，明确标出设计部在 v1.0 锁定正式 VI 时需要替换的 5 个品牌色与 1 个品牌字体栈 |

---

## 2. 使用 `oasis_journal.mplstyle` 出图

### 快速上手

```python
import matplotlib.pyplot as plt
import numpy as np

plt.style.use("templates/oasis_journal.mplstyle")

x = np.linspace(0, 10, 200)
fig, ax = plt.subplots()  # 默认 85 mm x 63.75 mm（3.346 in x 2.51 in，约 64 mm 高），适配 Cell 85 mm / Nature 89 mm 单栏
ax.plot(x, np.sin(x), label="Model A")
ax.plot(x, np.cos(x), label="Model B")
ax.set_xlabel("Time (s)")
ax.set_ylabel("Response (a.u.)")
ax.legend()

# 同步输出可编辑矢量源稿（文字不转曲，保持精确物理画幅）与 300 DPI 审阅位图
fig.savefig("figure_demo.svg")
fig.savefig("figure_demo.pdf")
fig.savefig("figure_demo.png")
```

### 不同期刊栏宽画幅换算

样式表已启用 `savefig.bbox: standard` 与 `figure.constrained_layout.use: True`，确保导出矢量图的物理宽度严格等于设定画幅而不会被 tight 裁切缩小。如需适配不同栏宽，按 `1 inch = 25.4 mm` 覆写 `figsize` 即可，其余字号、线宽与导出参数自动继承：

- **Cell / Nature 单栏宽（85 mm）**：`figsize=(3.346, 2.51)`（即 `85 mm × 63.75 mm`，约 `64 mm` 高，模板默认值；兼容 Cell `85 mm` 与 Nature `89 mm`）
- **Science 单栏宽（55 mm）**：须显式覆写，例如 `figsize=(55 / 25.4, 45 / 25.4)`
- **1.5 栏宽（114 mm）**：`figsize=(114 / 25.4, 80 / 25.4)`
- **双栏通栏宽（174 mm）**：`figsize=(174 / 25.4, 100 / 25.4)`（高度建议不超过 `170 mm`）

### 为什么样式表里默认排除了明黄 `#F0E442`？

Okabe-Ito 原版 8 色包含亮黄 `#F0E442`，在纯白底色下作为 `1.25 pt` 细曲线时对比度偏低，打印或投影时容易丢失。因此模板默认线条循环按以下 7 色顺序排列：

1. Blue `#0072B2`
2. Vermilion `#D55E00`
3. Bluish Green `#009E73`
4. Orange `#E69F00`
5. Reddish Purple `#CC79A7`
6. Sky Blue `#56B4E9`
7. Black `#000000`

亮黄 `#F0E442` 仍保留在 `tokens/design_tokens.json` 中，适合用于带深色描边的色块填充或深色画布。

### 连续场与热图配色建议

绘制热图、流场云图或残差矩阵时，请勿使用 `jet`、`rainbow`、`hsv`。可直接读取 `tokens/design_tokens.json` 中的 `tolYlOrBr` / `tolSunset` / `tolBuRd`，或安装 MIT 开源包 `cmcrameri`（v2.0.2，对应 Fabio Crameri Scientific Colour Maps v9.0.0）使用 `batlow`、`lipari`、`glasgow`、`vik`、`roma`、`bam`。

---

## 3. 使用 `tokens_brand_override.example.json` 锁定品牌 VI

设计部正式核定公司品牌色与品牌字体后，按以下三步完成从 v0.1 占位到 v1.0 正式规范的升级：

1. 复制 `templates/tokens_brand_override.example.json`，替换 `color.brand.*`（5 个颜色）与 `font.family.brandDisplay`（1 个字体栈）。
2. 为每个修改后的颜色同时更新 6 位小写 `hex` 与精确 sRGB `components`（`[r/255, g/255, b/255]` 保留 4 位小数），并将 `lockStatus` 改为 `"locked_by_design_team"`。
3. 确认 `color.semantic.text.onBrand`（`#ffffff`）在 `color.brand.primary` 上对比度 `>= 4.5:1`，且任何新增品牌字体均具备正式商用授权或 SIL OFL 1.1 开源许可，随后将变更合入 `tokens/design_tokens.json`。

---

## 4. 版权与开源协议声明

- 本目录模板不包含任何闭源商业字体或内部项目素材；模板自身采用 **Apache-2.0** 协议（见仓库根目录 `LICENSE`）。
- 首选字体为 **SIL OFL 1.1** 免费可商用开源字体（Inter、IBM Plex Sans、Source Han Sans SC、Noto Sans SC）；列表末尾的系统/期刊回退字体（Helvetica、Arial 等）不随仓分发；默认科学色板基于 Okabe & Ito (2008) 公开学术色坐标（无版权限制）与 Paul Tol SRON（`© 2009–2026 Paul Tol`，**BSD-3-Clause**）。
