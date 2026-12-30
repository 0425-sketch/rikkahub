# RikkaHub Personal · Release 2

目标安装版本为 **211 / 3.5.0-personal.11**，包名 `me.rerere.rikkahub.personal`。实际公开版本以[个人仓库的 Latest](https://github.com/0425-sketch/rikkahub/releases/latest) 为准。仅在正式发布后，旧版才能从公开更新源发现本次更新。

## 更新前后

保留原应用和数据。在 Release 1 的聊天侧栏检查更新，确认版本后下载并交给 Android 覆盖安装。建议先在备份页导出一份含数据库和附件的 ZIP，私下保管，其中可能包含 API Key。首次启动需要升级数据库并补全会话摘要。若遇启动异常，保留现有安装，从安全模式导出数据，避免清数据、卸载或降级。

ChatGPT 使用上游 3.5.0 的 Sign in with ChatGPT。旧授权可能失效，重新登录时使用原提供商条目，以保留模型与引用。Platform API Key 和 ChatGPT 套餐分别管理。登录 ChatGPT 不会给 Platform 生图提供 API 余额。

## 个人功能

- [OpenAI Platform 图像](../mediagen/README.md)支持生成、参考图编辑、遮罩与标注、参数校验、流式预览、原文件保存和历史版本。手动选择底图即可编辑。可选历史理解只向选中的已授权 ChatGPT 视觉模型发送相关编辑记录和缩略图，原图编辑走 Platform。若匹配不唯一，先确认底图和引用。
- [提示词增强](prompt-enhancement.md)保留聊天输入、侧栏独立窗口和媒体输入三个入口。共用文本模型，规则和思考档位分别保存。支持冲突预览、撤销和复制，增强完成后由用户决定是否发送或生成。

## 源码和兼容范围

| 项目 | 依据 |
| --- | --- |
| 上游 | [正式标签 3.5.0](https://github.com/rikkahub/rikkahub/releases/tag/3.5.0) 对应 `94a1c7f2e6b99ed03b3127b3f95956f9409e10ba`。开发分支从该提交直接建立。 |
| 迁移来源 | [旧个人分支](https://github.com/0425-sketch/rikkahub/commit/859ac94ec99079d8fdcc3a1a3ba08056d61ab773) 的功能和维护工具，已发布 [Release 1](https://github.com/0425-sketch/rikkahub/releases/tag/custom-3.3.0-personal-f7d267a21e9b-45947662246-1) 为 210，构建提交 `f7d267a21e9b95220014c6607e3602ef1470119c`。 |
| 登录 | 直接使用上游账号管理器、OAuth、校验、令牌续期、撤销与请求流程。额外保留模型目录中的思考档位供增强界面选择。旧安装标识只在新文件缺失且格式合法时迁移。备份和网页设置排除 ChatGPT 凭据，含嵌套的模型提供商。 |
| 数据 | [Room 37](../app/src/main/java/me/rerere/rikkahub/data/db/migrations/PersonalMigrations.kt) 按列区分两套 33 和两套 35。补齐消息索引、预览、工作区挂载、沙箱与历史用量字段。旧的自动滚动开关映射到跟随回复或固定提问，新版已有设置优先。备份先在副本升级并验证，再经 PendingRestore 应用。 |
| 跟随上游 | 一般聊天、模型请求、搜索、统计展示和 Web 等以 3.5.0 为准。保留历史用量值和缺报标志，旧版的缓存诊断界面不再移植。 |

## 验收与发布

本次签名前，Linux 13 个模块的 1,525 项测试通过，含合成 DeepSeek 导出包和项目自带的 PDF 样本。签名与交付脚本的 44 项测试、API 30 模拟器的 61 项 Android 仪器测试通过。无签名 ARM64 构建通过运行时检查，重复构建摘要一致。Web 类型检查、构建、静态文件比对及 Oxlint 通过，格式检查报告上游原有的 16 份文件。未改动 Web 源码。

这些检查不包含真实 ChatGPT 账号授权、付费生成或日用设备操作。签名候选的检查记录与公开版本分开保留。

按[本地维护手册](local-maintenance.md)运行 Linux 全模块回归、前端检查、Android 仪器测试和无签名 Release 检查。按[设备手册](local-device-qa.md)复核已签原包从 210 到 211 再到非公开 212 的两次更新。两步都要检查安装身份、冷启动、聊天及分支、附件、记忆、媒体、设置和统计。212 仅用于验证下一次升级。

签名和发布遵循[个人发布约定](personal-release.md)。仅发布经过验收的主候选原件。源码提交、无签名验证包、私有草稿和公开发布分别记录。
