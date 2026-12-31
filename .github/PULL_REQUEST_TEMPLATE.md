## 变更摘要

<!-- 一两句话说明本 PR 改了什么、为什么改。 -->

## 变更类型

- [ ] 设计令牌 / CSS 变量
- [ ] 组件 / specimen
- [ ] 文档 / 规范（含 `rules/HANDOFF_SPEC.md`）
- [ ] CI / 工具脚本
- [ ] 其他

## 设计审查包与交接（按 `rules/HANDOFF_SPEC.md`）

- [ ] 已按 `docs/DESIGN_REVIEW_PACKAGE.md` 准备设计审查包（变更前后对照、受影响组件/页面清单、令牌变更表）
- [ ] 如涉及设计交付，已附 `rules/HANDOFF_SPEC.md` 要求的交接说明
- [ ] 已确认不包含未公开品牌资产、客户素材、未发布研究资料或个人信息

## 本地与 CI 检查

- [ ] `qa.yml` 全部作业通过
- [ ] `tools/public_hygiene_check.py` 通过（无敏感信息、内部路径或未授权资产）
- [ ] `tools/token_loader.py check-css` 通过（令牌定义与 CSS 一致）
- [ ] `tools/visual_qa.py check tokens/design_tokens.json` 通过
- [ ] `tools/visual_qa.py check specimen/index.html` 通过
- [ ] 相关文档已同步更新

## 视觉验证（Visual QA）

<!-- 必填：取消下方注释并填写结果（pass / fail / not_applicable）；为 pass 时请附 tools/visual_qa.py 检查结果与截图/预览链接。 -->
<!-- visual_qa: pass -->

## 评审

- [ ] 已请求 `@oasis-era/design-team`（CODEOWNERS）评审

## 关联 Issue（Linked Issue）

<!-- 必填：取消下方注释并填入关联 Issue 编号（若无关联 Issue 填 none）。 -->
<!-- linked_issue: Fixes #123 -->

## 备注

<!-- 无 -->
