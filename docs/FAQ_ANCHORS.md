# FAQ 锚点与治理缺口清单（`oasis-era/oasis-design-system`）

> **建议合入路径**：`docs/FAQ_ANCHORS.md`。
> 本文件供 `github-collab-ops` 第一档白名单 FAQ 导航与人工核对使用。**只允许列出已在 `main` 分支实证存在的文件与 URL**；未合入 `main` 的路径不得加入，否则在 `require_anchor_exists_on_main=true` 下会被自动抑制并升级第二档。

## 1. 确定性 FAQ 锚点表

| Anchor ID | 标题 | 固定 URL | 关键词（`keywords`） | 状态 |
| :--- | :--- | :--- | :--- | :--- |
| `FAQ_DESIGN` | Design contribution guidance | `https://github.com/oasis-era/oasis-design-system/blob/main/docs/CONTRIBUTING_DESIGNERS.md` | `design`, `component`, `token` | 已存在于 `main`；已列入 `config/repos.example.json` 的 `faq_anchors`（与配置字段逐字一致） |
| `FAQ_REVIEW_PKG` | Design Review Package Checklist | `https://github.com/oasis-era/oasis-design-system/blob/main/docs/DESIGN_REVIEW_PACKAGE.md` | `review package`, `specimen`, `checklist` | 已存在于 `main`；当前被 `ci_error_map.QA_FAIL.doc_url` 引用（`ci_hint_v1` 使用）；预留用于后续 `faq_anchors` 扩展，尚未列入 `faq_anchors` |
| `FAQ_HANDOFF` | Handoff Spec | `https://github.com/oasis-era/oasis-design-system/blob/main/rules/HANDOFF_SPEC.md` | `handoff`, `spec`, `rules` | 已存在于 `main`；预留锚点，需配置评审后加入 `faq_anchors` |
| `FAQ_SITE` | Oasis Design System 展示站 | `https://oasis-era.github.io/oasis-design-system/` | `preview`, `specimen`, `tokens` | 已列入 `external_static_urls`（Pages 展示站） |

说明：

- `FAQ_DESIGN` 是当前 `config/repos.example.json` 中 `faq_anchors` 唯一已启用项，Anchor ID、标题与 `keywords` 必须与该配置保持逐字一致（`FAQ_DESIGN` / `Design contribution guidance` / `design`、`component`、`token`）。
- `FAQ_REVIEW_PKG` 的 URL 已在 `main` 镜像中实证存在，并作为 `ci_error_map.QA_FAIL.doc_url` 被 `ci_hint_v1` 模板引用；它当前未写入 `faq_anchors`，仅作为后续 `faq_anchors` 扩展的预留锚点。
- `FAQ_HANDOFF` 与 `FAQ_SITE` 目前未写入 `config/repos.example.json` 的 `faq_anchors`，仅在配置评审后启用；启用前不用于第一档 FAQ 回复。
- 所有 GitHub 链接必须使用 `/blob/main/` 指向当前 `main` 镜像 HEAD 中真实存在的常规文件；`external_static_urls` 仅允许精确匹配 `https://oasis-era.github.io/oasis-design-system/`。
- 禁止添加 `docs/FAQ.md` 等尚未在 `main` 存在的路径，避免产生 404 失效链接。

## 2. 待补标签清单（缺失，需维护者手动创建）

当前仓库仅有 GitHub 默认标签；以下标签被现有模板或 `github-collab-ops` 策略引用，但仓内缺失：

| 标签 | 用途 | 引用来源 | 状态 |
| :--- | :--- | :--- | :--- |
| `design-feedback` | 设计反馈 Issue 分类 | `.github/ISSUE_TEMPLATE/design-feedback.yml`（现有模板已引用，但仓内无此标签） | 缺失，待创建 |
| `needs-info` | 表单缺项催补 | `github-collab-ops` `allowed_labels` / `needs_info_v1` | 缺失，待创建 |
| `triage` | 待人工分诊 | `github-collab-ops` `allowed_labels` | 缺失，待创建 |

> 仅在克勤审批后由维护者手动在仓库 `Issues -> Labels` 创建；本模板包不自动修改远端标签。

## 3. `internal_collaborators_allowlist` 签字确认占位

`config/repos.example.json` 中 `oasis-era/oasis-design-system` 的 `internal_collaborators_allowlist` 初始为 `[]`。在克勤签字确认前，任何账号不得加入该白名单，也不得启用 `team_collab_precheck_v1` 内部协作者受限预检路径。

| GitHub login | 姓名 / 角色 | 批准状态 | 批准日期 |
| :--- | :--- | :--- | :--- |
| _（待克勤签字批准；未签字前保持 `[]`）_ | | | |

签字确认后，仅将批准账号的 GitHub login 填入对应 `config` 的 `internal_collaborators_allowlist`，并保留本表作为审计依据。

## 4. 本 PR 新增文件与合并前行为

- 本模板包为 `oasis-era/oasis-design-system` 新增：`SECURITY.md`、`.github/PULL_REQUEST_TEMPLATE.md`、`docs/FAQ_ANCHORS.md`（本文件）；不重复创建已有的 `.github/CODEOWNERS`、`.github/ISSUE_TEMPLATE/*`、`.github/workflows/*`、`docs/CONTRIBUTING_DESIGNERS.md`、`docs/DESIGN_REVIEW_PACKAGE.md`、`rules/HANDOFF_SPEC.md`、`AGENTS.md`。
- `SECURITY.md` 合入 `main` 前，`security_policy_url` 因 `anchor_missing_on_main` 被自动抑制，不会产生 404 公开链接。
- Ruleset 草案见同目录 `RULESET_DRAFT.json`；当前 `main` 无分支保护（Rulesets 为空、分支保护 404），合并后由克勤审批并在 GitHub Rulesets 页面创建。
- **启用 `RULESET_DRAFT.json` 前必须确认（防止单维护者自锁）**：草案中 `pull_request` 规则包含 `required_approving_review_count: 1`、`require_code_owner_review: true` 且 `bypass_actors: []`（无绕过角色）。克勤须先确认 `@oasis-era/design-team` 团队成员对 `oasis-era/oasis-design-system` 具备 `write` 及以上权限（CodeOwner 评审要求仅对具备写权限的成员生效），并确认存在除 PR 作者以外的第二位可评审人；任一条件不满足时，单人维护者无法满足自身 PR 的批准与 CodeOwner 评审要求而无法合并（自锁）。条件未满足前不得直接启用该草案，应先补齐评审人权限，或经克勤明确批准后调整草案对应字段。
