# Design Tokens 使用指南（W3C DTCG 2025.10）

[`design_tokens.json`](./design_tokens.json) 是 Oasis-Design-System 的机器可读视觉规范单一可信源，严格遵循 **W3C Design Tokens Format Module `2025.10`** 规范，同时兼容 Figma Variables、Style Dictionary v4/v5、CSS 变量生成与 Python 科研绘图脚本。

---

## 1. 文件结构与命名约定

| 顶层分组 | 覆盖内容 | DTCG `$type` | 说明 |
|---|---|---|---|
| `color.brand` | 主品牌色、悬停态、浅底色、辅助色、强调色 | `color` | v0.1 占位值，标记为 `placeholder_pending_design_team`，待设计部锁定正式 VI |
| `color.neutral` | `0`–`950` 冷灰阶 | `color` | 界面画布、面板、边框、文字与深色工作台基色 |
| `color.semantic` | `surface` / `border` / `text` / `status` | `color` | 语义化界面色；全部文字与对应背景对比度经实测均满足 WCAG 2.1 AA（`>= 4.5:1`）；注：`text.onBrand` 仅验证用于 `brand.primary`/`primaryHover`/`secondary`，不可用于 `brand.accent`（`3.87:1`，仅大号文字或图形）上的常规正文 |
| `color.chart` | `categorical` / `sequential` / `diverging` | `color` | 色盲安全科学图表色板（Okabe-Ito 2008、Paul Tol SRON，附 Fabio Crameri v9.0.0 推荐映射） |
| `font` | `family` / `weight` / `size` / `lineHeight` | `fontFamily` / `fontWeight` / `dimension` / `number` | 首选字体为 SIL OFL 1.1 免费可商用开源字体；列表末尾的系统/期刊回退字体不随仓分发；`font.family.brandDisplay` 预留品牌替换位 |
| `spacing` | `0`–`16`（4px/8px 网格） | `dimension` (`px`) | 界面间距、内边距与版式留白节奏 |
| `radius` | `none` / `sm` / `md` / `lg` / `xl` / `full` | `dimension` (`px`) | 圆角层级 |
| `journalPrint` | 栏宽、字号下限、线宽与 DPI | `number` | 物理单位（`mm` / `pt` / `dpi`）标注在 `$extensions["org.oasis"].unit`，兼容严格 DTCG 校验器 |

### 色彩格式说明

每个非引用颜色令牌均采用 DTCG 2025.10 的结构化 sRGB 对象，同时提供 6 位小写 `hex` 字段以便 Figma、Web 与 Python 直接读取：

```json
{
  "$value": {
    "colorSpace": "srgb",
    "components": [0.0, 0.4471, 0.698],
    "alpha": 1,
    "hex": "#0072b2"
  },
  "$description": "Okabe-Ito Blue — 1st default line series."
}
```

### 关于 `color.semantic.text.muted` 的对比度说明

- `color.neutral.500` 保持标准中性灰 `#64748b`，在纯白画布 `#ffffff` 上对比度为 `4.76:1`，但在浅灰面板 `#f1f5f9` 上为 `4.34:1`（低于 WCAG 2.1 AA 的 `4.5:1`）。
- 因此 `color.semantic.text.muted` 采用微调后的 `#5e6e84`，在 `surface.canvas`（`5.20:1`）、`surface.subtle`（`4.97:1`）和 `surface.panel`（`4.75:1`）三种浅色背景上均满足 WCAG 2.1 AA。

---

## 2. 设计师：如何导入 Figma Variables 与锁定品牌 VI

### 导入 Figma Variables

1. 在 Figma 中可使用已验证的 DTCG 社区插件（**Tokens Studio** 或 **Design Tokens to Variables**）导入 `tokens/design_tokens.json`；Figma 原生 Variables 对 DTCG 的导入支持请以 Figma 官方最新支持说明为准。
2. 导入后建议按以下 Collection 分组管理：
   - **Primitives**：`color.brand`、`color.neutral`、`color.chart`、`spacing`、`radius`、`font`
   - **Semantic**：`color.semantic`（保留对 `color.neutral.*` 的变量引用关系）
3. 科学图表插图或汇报排版如需直接取色，可在 Figma 中直接绑定 `color.chart.categorical.okabeIto.*` 或 `color.chart.categorical.tol*` 变量，无需手动吸色。

### 锁定正式品牌色与品牌字体（v0.1 -> v1.0）

带 `"lockStatus": "placeholder_pending_design_team"` 的令牌仅有两处：

- `color.brand.*`（5 个颜色：`primary`、`primaryHover`、`primarySoft`、`secondary`、`accent`）
- `font.family.brandDisplay`（1 个品牌标题字体栈）

设计部锁定正式 VI 时，可参考 [`../templates/tokens_brand_override.example.json`](../templates/tokens_brand_override.example.json) 修改上述令牌值，并将对应 `lockStatus` 更新为 `"locked_by_design_team"`。请确保 `color.semantic.text.onBrand`（`#ffffff`）与 `color.brand.primary` 的对比度不低于 `4.5:1`。

---

## 3. 工程师与科研人员：如何在 Python 与前端中读取

### Python 直接读取 `hex` 与解析引用

```python
import json
from pathlib import Path

tokens = json.loads(Path("tokens/design_tokens.json").read_text(encoding="utf-8"))

def resolve_token(root, dotted_path):
    node = root
    for part in dotted_path.split("."):
        node = node[part]
    val = node["$value"]
    if isinstance(val, str) and val.startswith("{") and val.endswith("}"):
        return resolve_token(root, val[1:-1])
    return val

# 读取科学图表 Okabe-Ito 线条默认顺序（已自动排除白底低对比明黄）
oi_group = tokens["color"]["chart"]["categorical"]["okabeIto"]
line_order = oi_group["$extensions"]["org.oasis"]["defaultLineOrder"]
line_hexes = [oi_group[name]["$value"]["hex"] for name in line_order]

# 读取语义色（自动解析 alias 引用）
canvas_hex = resolve_token(tokens, "color.semantic.surface.canvas")["hex"]
text_hex = resolve_token(tokens, "color.semantic.text.primary")["hex"]

# 读取期刊单栏打印宽度（mm）与线宽（pt）
single_col_mm = tokens["journalPrint"]["singleColMm"]["$value"]
axis_stroke_pt = tokens["journalPrint"]["axisStrokePt"]["$value"]
```

### 前端 / Style Dictionary 消费

使用 Style Dictionary v4/v5 可直接将 `tokens/design_tokens.json` 编译为 CSS Custom Properties、Tailwind 主题配置或 TypeScript 常量，无需手写两份色值表。

---

## 4. 开源可商用协议核验清单

本文件首选引用的全部字体与科学色板均经过开源可商用协议核验，不包含未授权商业字体或专有色库；字体栈末尾的系统/期刊回退字体（Helvetica、Helvetica Neue、Arial、Georgia、SFMono-Regular）为操作系统自带字体，不随本仓库打包或再分发：

| 资产类别 | 具体项目 | 许可协议 / 版权归属 | 备注 |
|---|---|---|---|
| 首选无衬线 / 等宽 / 中文字体 | Inter、IBM Plex Sans、IBM Plex Mono、JetBrains Mono、Source Han Sans/Serif SC、Noto Sans/Serif SC | **SIL OFL 1.1** | 首选字体允许免费商用、嵌入 PDF/Web/App 与二次分发；列表末尾的系统/期刊回退字体不随仓分发 |
| 科学离散色板（8 色） | Okabe & Ito (2008) Color Universal Design (CUD) | 公开学术色坐标，无版权限制 | 顶刊通用色盲安全默认离散色板（非标准 SPDX 条目，按学术出处引用） |
| 科学离散 / 连续 / 发散色板 | Paul Tol SRON Colour Schemes（Bright / High-Contrast / Vibrant / Muted / YlOrBr / Sunset / BuRd） | **BSD-3-Clause**（`© 2009–2026 Paul Tol`） | 色盲安全；High-Contrast 兼顾黑白灰度打印 |
| 扩展连续 / 发散科学色图（推荐外置） | Fabio Crameri Scientific Colour Maps v9.0.0（`cmcrameri==2.0.2`：`batlow`、`lipari`、`glasgow`、`vik`、`roma`、`bam`、`batlowS`） | **MIT** | 严禁使用 `jet`、`rainbow`、`hsv` 彩虹伪色图 |
| Design Tokens 文件本身 | `tokens/design_tokens.json` | **Apache-2.0** | 见仓库根目录 `LICENSE` |
