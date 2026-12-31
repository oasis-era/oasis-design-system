# 安全策略

本仓是公开的设计系统仓库，包含设计令牌、样式、组件与展示站点。感谢你通过私密渠道报告安全问题。

## 报告漏洞

**请勿在公开 Issue、Pull Request、Discussion 或评论中发布漏洞细节、复现步骤、受影响资产名称或利用代码。**

请使用 GitHub 私密漏洞报告（GitHub Private Vulnerability Reporting）：

1. 打开本仓 `Security` 标签页；
2. 点击 `Report a vulnerability`；
3. 在私密公告中填写影响范围与复现信息。

如果 `Report a vulnerability` 入口不可用，请联系本仓 `CODEOWNERS` 所列维护者（`@oasis-era/design-team`），仅说明需要通过私密渠道报告安全问题，不要在公开渠道附带细节。

## 适用范围

- 设计令牌、CSS 变量、构建与校验脚本（`token_loader.py`、`visual_qa.py`、`public_hygiene_check.py` 等）；
- 展示站点与 specimen 的 HTML / CSS / JavaScript，包括 Pages 发布产物中的脚本注入、XSS、外链资源污染、构建产物被替换；
- 未公开的品牌资产、客户素材、未发布研究资料、内部设计稿或个人数据被误提交、公开暴露或经构建日志泄露；
- GitHub Actions 工作流与依赖供应链（`qa.yml`、`pages.yml`、第三方 Action 固定版本与缓存完整性）；
- 访问控制、发布流程或 CodeOwner 审批绕过。

## 报告中请提供

- 受影响的文件、页面或工作流，以及对应的 commit SHA；
- 问题描述与影响范围（是否已公开暴露、涉及哪类资产）；
- 最小复现步骤或验证方法；
- 不要附带真实的客户机密、未公开品牌原件或完整凭据；只描述类型与位置即可。

## 处理方式

- 维护者会在私密公告中确认收到并评估影响；
- 修复方案、验证方式与公开披露时间在私密公告内与报告者协商；
- 在修复发布并获得维护者同意前，请勿公开披露细节；
- 若涉及已泄露的令牌或敏感资产，维护者会优先轮换或撤回，并保留审计记录。

## 不在范围内

- 一般设计反馈、组件缺陷与功能建议：请使用仓库的 Issue 模板（`.github/ISSUE_TEMPLATE/design-feedback.yml`）；
- 已在公开文档或公开公告中明确说明的问题；
- 社会工程、物理访问或针对个人账号的攻击。

## 维护者备注

- 需在仓库 `Settings -> Security -> Private vulnerability reporting` 开启私密漏洞报告入口。
