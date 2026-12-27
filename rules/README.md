# 规范索引（rules/）

> 一页看懂 Oasis 四大高频场景的交付要求与量化下限。完整规范、示例与交接协议见 [HANDOFF_SPEC.md](HANDOFF_SPEC.md)。

## 四大场景速览

| 场景 | 适用交付 | 关键量化下限 | 可编辑源格式 | 详细规则 |
|---|---|---|---|---|
| **场景一：顶刊科学图表** | 论文配图、科研汇报图 | 单栏 85 mm / 双栏 174 mm；正文 6–7 pt（≥ 5.5 pt）；坐标轴 0.75 pt / 数据线 1.25 pt（≥ 0.5 pt）；半色调 ≥ 300 DPI、线稿与组合图 ≥ 600 DPI；图注写明误差棒（SD / SEM / 95% CI）与 n | `.svg`（真实 `<text>`）+ `.pdf`（fonttype 42）+ `.py` 绘图源码 | [场景一](HANDOFF_SPEC.md#scenario-journal) |
| **场景二：PPT 与汇报材料** | 评审汇报、周报、方案宣讲 | 16:9（1920×1080 px / 13.333×7.5 in）；一页一个结论；正文 ≥ 14 pt（推荐 16–18 pt）、脚注 ≥ 12 pt；每页 ≤ 3 个视觉焦点；配图 ≥ 2× / 300 DPI | `.pptx`（原生文本框、表格、图表）+ `assets/` 内 `.svg` / `.py` 图表源 | [场景二](HANDOFF_SPEC.md#scenario-deck) |
| **场景三：Web 与 App 工程工作台** | 数据看板、实验工作台、内部工具界面 | WCAG 2.1 AA（正文 ≥ 4.5:1，大字 / 控件 ≥ 3.0:1）；正文 12–14 px；4/8 px 栅格；深色底 `#0B1120` / `#1E293B`，禁纯黑 `#000000`；遥测数字 `tabular-nums` | 组件源码 + CSS 变量（由 `tokens/design_tokens.json` 生成）+ Figma Variables | [场景三](HANDOFF_SPEC.md#scenario-web) |
| **场景四：3D 硬件、流场与机器人可视化** | 产品渲染、爆炸图、仿真流场、机器人构型 | 主视角 50–85 mm 等效焦距；爆炸图 / 三视图 / 剖视用正交相机；AgX（或 Filmic）+ Medium / Medium High Contrast；金属 Roughness 0.25–0.45、塑料 / 陶瓷 0.40–0.65；禁 Roughness < 0.08 与 Base Color 低于 `#141414`；1 BU = 1 m、+Y Up | `.glb`（glTF 2.0 二进制，自包含）+ `.blend`（保留 `CAM_Studio`、灯光与修改器；> 5 MB 走私有目录或 Git LFS） | [场景四](HANDOFF_SPEC.md#scenario-3d) |

## 双文件交付铁律

- **二维**：高分 `.png` 预览 + 可编辑 `.svg` / `.pdf`，文字保留真实 `<text>`，**永不转曲**（`svg.fonttype='none'`、`pdf.fonttype=42`、`svg.hashsalt='oasis-v1'`）。详见 [二维交接协议](HANDOFF_SPEC.md#handoff-2d)。
- **三维**：标准机位预览 `.png` + `.glb` + `.blend`；`1 BU = 1 m`、`+Y Up`、`Ctrl+A → All Transforms`、ORM 通道打包（`R=AO`、`G=Roughness`、`B=Metallic`）；> 5 MB 的 `.blend` / `.glb` 走私有目录或 Git LFS。详见 [三维交接协议](HANDOFF_SPEC.md#handoff-3d)。
- **反向交接**（设计部 → AI / 研发）：Figma Variables（DTCG 2025.10）→ `tokens/design_tokens.json`；SVG 导出取消 Outline text、保留 `viewBox`。详见 [反向交接](HANDOFF_SPEC.md#handoff-reverse)。

## 交付前必做

1. `python3 tools/visual_qa.py check <file> --profile <journal|web|ppt|general>`
2. 真实渲染 / 实机检查（零眩光、零重叠、外行可读）
3. `python3 tools/public_hygiene_check.py scan --strict`（客户 / 项目词表另加 `--blocklist-file <private_blocklist_path>` 并人工复核）

详见 [交付前必过校验](HANDOFF_SPEC.md#handoff-gate)。

## 配套文件

| 文件 | 用途 |
|---|---|
| [HANDOFF_SPEC.md](HANDOFF_SPEC.md) | 四大场景规范 + 双向可编辑交接协议（本目录主文档） |
| [DESIGN_PHILOSOPHY.md](../philosophy/DESIGN_PHILOSOPHY.md) | 设计理念、审美原则与明令禁止的坏品味清单 |
| [design_tokens.json](../tokens/design_tokens.json) | 机器可读 Design Tokens（DTCG）：颜色、字号、间距、色板 |
| [oasis_journal.mplstyle](../templates/oasis_journal.mplstyle) | Matplotlib 期刊图表样式模板 |
| [examples/good-vs-bad/](../examples/good-vs-bad/) | 全脱敏正反视觉判例与科学图表示范 |
| [CONTRIBUTING_DESIGNERS.md](../docs/CONTRIBUTING_DESIGNERS.md) | 设计部协作指南与反馈 Issue 模板 |
| [visual_qa.py](../tools/visual_qa.py) | 确定性视觉质检：截字、标签重叠、对比度、字号下限、CVD ΔE00 |
| [public_hygiene_check.py](../tools/public_hygiene_check.py) | 公开仓机械拦截：凭据 / 密钥、禁止的源文件扩展名、> 5 MB 二进制、本机路径与私有 IP（`--strict`）；客户词表另用 `--blocklist-file` |

## 维护

- 设计部拥有规范、模板与示例的审核 / 合并权；研发与 AI 通过 Issue / PR 反馈。
- 颜色、字号、间距以 [design_tokens.json](../tokens/design_tokens.json) 为准；期刊数值以 [oasis_journal.mplstyle](../templates/oasis_journal.mplstyle) 为准。
