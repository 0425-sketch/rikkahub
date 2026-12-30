# RikkaHub 自用版 Release 2 交接

**[Release 2](https://github.com/0425-sketch/rikkahub/releases/tag/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1) 已正式发布。公开版 210 → 211 的应用内覆盖升级验收通过，受测数据保留。**

2026-12-30 08:11:11 UTC 发布，验收结束时为 [Latest](https://github.com/0425-sketch/rikkahub/releases/latest)。旧的 14 项计划已作废，签名及发布授权仅限本次，均已执行完毕。

下次从个人 fork 的默认分支 `custom-3.2.0` 接手。先按[本地维护手册](local-maintenance.md)核对工作树、远端、最新公开版与实际安装版本。后续整合从上游 **3.5.0** 比较差异，追溯 211 使用发布提交 **`c5d8ed4e`**。发布后的文档提交不改变 211 的源码归属。若仍以 211 为最新公开版，下次覆盖验收从公开 211 开始。

[线上验收](#线上覆盖升级验收) · [源码与改动](#源码基线与个人改动) · [回归与遗留项](#发布前回归及遗留项) · [后续发布](#下一次发布)

## 正式发布凭据

| 核对项 | 已验收结果 |
| --- | --- |
| 发布标签 | [`custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1`](https://github.com/0425-sketch/rikkahub/releases/tag/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1) |
| 签名构建 | [stage 52696159267](https://github.com/0425-sketch/rikkahub/actions/runs/52696159267)，第 1 次尝试。主、备独立恢复同一固定签名，两个 APK 的 403 个 ZIP 条目逐项一致。 |
| 正式发布 | [publish 52709237717](https://github.com/0425-sketch/rikkahub/actions/runs/52709237717)，第 1 次尝试。只发布已验收的 211 主包原件，跳过构建、签名和草稿准备。构建证明中的 `actions_url` 指向 stage。 |
| 安装身份 | `me.rerere.rikkahub.personal`，`211 / 3.5.0-personal.11`，`githubRelease`，仅 `arm64-v8a`。与 210 使用[同一固定证书](chatgpt-personal-signing.json)。 |
| 公开主包 | [`rikkahub-3.5.0-personal.11-c5d8ed4e22f2-arm64.apk`](https://github.com/0425-sketch/rikkahub/releases/download/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1/rikkahub-3.5.0-personal.11-c5d8ed4e22f2-arm64.apk)，16,999,206 字节 |
| APK SHA-256 | `ac3e8313b0573202272eec8c630c00a358674ad6ee0e1bbf170ef632eabefbe4` |
| 其余三个附件 | [SHA-256 校验文件](https://github.com/0425-sketch/rikkahub/releases/download/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1/rikkahub-3.5.0-personal.11-c5d8ed4e22f2-arm64.apk.sha256) · [构建证明](https://github.com/0425-sketch/rikkahub/releases/download/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1/build-provenance.json) · [双恢复证明](https://github.com/0425-sketch/rikkahub/releases/download/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1/signing-restoration-verification.json) |

匿名回读了 210 和 211 各自的四个公开附件。公开 211 与验收主包逐字节相同。三个 DEX 的标记均为 R8 9.4.24、`release`、`full`。[Release 配置](https://github.com/0425-sketch/rikkahub/blob/c5d8ed4e22f2295d5ae39c712a93b779745a4c64/app/build.gradle.kts#L86-L93)及构建检查确认开启代码裁减和优化，沿用个人版不混淆配置，包内含 `baseline.prof` 和 `baseline.profm`。

## 线上覆盖升级验收

1. 在专用空白 Android 11（API 30）模拟器副本安装[公开 Release 1](https://github.com/0425-sketch/rikkahub/releases/tag/custom-3.3.0-personal-f7d267a21e9b-45947662246-1) 原包。用合成资料建立 210 基准，核对聊天、媒体等内容并导出升级前备份。
2. 210 在聊天侧栏从 [GitHub 公开发布列表](https://api.github.com/repos/0425-sketch/rikkahub/releases?per_page=100&page=1) 发现 `3.5.0-personal.11`。点击 APK，由应用下载并交给 Android 系统安装器确认覆盖。线上这轮没有使用模拟更新源、测试证书、域名映射、代理或 ADB 安装 211。
3. 已安装 APK 的 SHA-256 与上表一致。版本码从 210 升至 211，最后更新时间变更，UID、首次安装时间、数据目录、架构保持不变。冷启动后再次核对。自建立升级基准起，未卸载、清数据、降级或重新导入备份。

| 项目 | 升级后复核 |
| --- | --- |
| 数据库 | Room 35 → 37。14 张普通业务表通过逐表完整性检查，外键检查通过。这些表与全文索引原有的 116 列逐行一致。空表只验证结构与可读性，检索另在 Android 上实测。 |
| 聊天与记忆 | 两位助手各自的对话、16 个消息节点、分支及选择、17 条全文索引、1 份记忆及其归属一致。 |
| 媒体与用量 | 2 条媒体记录、7 份文件的内容和 6 条用量记录一致，保留缓存写入、缺报与明确零值的区别。 |
| 个人设置 | 22 个原提供商保留，新增 5 个上游预设。昵称、模型、Platform 配置、两套增强规则与思考预算一致。原先关闭自动滚动的设置迁移为固定提问。 |
| 登录标识 | 随机测试标识迁移前后的摘要一致。ChatGPT 按上游 SIWC 重新授权时，优先在原提供商条目登录，保留模型引用。 |

模拟器通过 x86_64 系统的 ARM64 转译层运行签名原包。测试未使用日用手机、真实账号或付费服务，未验证实体机厂商行为、真实令牌续期或 Keystore 中的个人密钥。不能由模拟器推断手机当前版本。

**实际更新时**，建议先导出含数据库、设置和附件的 ZIP 并私下保管，备份可能含 API Key。保留原应用，从聊天侧栏按系统提示更新。首次启动需迁移数据库并补齐会话摘要。若遇启动异常，保留现场，从安全模式导出数据，避免卸载、清数据或降级。

## 源码基线与个人改动

| 用途 | 固定提交 |
| --- | --- |
| 后续整合的共同上游基线 | [rikkahub/rikkahub 正式标签 3.5.0](https://github.com/rikkahub/rikkahub/releases/tag/3.5.0) · [`94a1c7f2e6b99ed03b3127b3f95956f9409e10ba`](https://github.com/rikkahub/rikkahub/commit/94a1c7f2e6b99ed03b3127b3f95956f9409e10ba) |
| 历史来源 | 公开 210 构建于 [`f7d267a21e9b95220014c6607e3602ef1470119c`](https://github.com/0425-sketch/rikkahub/commit/f7d267a21e9b95220014c6607e3602ef1470119c)。移植功能和维护工具时的个人分支头为 [`859ac94ec99079d8fdcc3a1a3ba08056d61ab773`](https://github.com/0425-sketch/rikkahub/commit/859ac94ec99079d8fdcc3a1a3ba08056d61ab773)。 |
| Release 2 开发 | `personal/release-2` 直接从上游 3.5.0 建立，验收提交 [`64835f80ce9704abb5746cec07610e6372f66791`](https://github.com/0425-sketch/rikkahub/commit/64835f80ce9704abb5746cec07610e6372f66791)。 |
| 公开 211 构建 | 默认分支合并提交 [`c5d8ed4e22f2295d5ae39c712a93b779745a4c64`](https://github.com/0425-sketch/rikkahub/commit/c5d8ed4e22f2295d5ae39c712a93b779745a4c64)，两个父提交依次是 `859ac94e` 和 `64835f80`。保留双方历史，文件树与验收提交一致。 |

### 跟随上游

- [OAuth](../oauth/) 和[账号管理](../app/src/main/java/me/rerere/rikkahub/data/ai/account/)与 3.5.0 一致。Sign in with ChatGPT（SIWC）的注册、校验、刷新、撤销、会话请求和工具路由沿用上游。[ChatGPT 模型目录](../ai/src/main/java/me/rerere/ai/provider/providers/chatgpt/ChatGPTProvider.kt)额外读取思考档位供增强界面使用。
- 一般聊天、搜索、用量展示及 Web 跟随上游。`document`、`material3`、`search`、`speech`、`terminal`、`web`、`web-ui`、`workspace` 与 3.5.0 一致。旧登录实现和缓存诊断界面已退出维护。请求日志开关只在当前进程生效。

### 两项个人功能

- **[OpenAI Platform 媒体生成](../mediagen/README.md)** 由 [PlatformImagesProvider](../mediagen/src/main/java/me/rerere/mediagen/provider/providers/openaiplatform/PlatformImagesProvider.kt) 处理生图、参考图编辑、参数校验与流式预览。保留手动选择底图、[遮罩与标注](../ui/src/main/java/me/rerere/ui/sketch/SketchEditLayer.kt)、撤销重做、原图保存和历史版本切换。可选的[历史理解](../app/src/main/java/me/rerere/rikkahub/data/ai/imagehistory/SiwcImageHistory.kt)向选定的已授权 ChatGPT 视觉模型发送相关编辑记录和缩略图。底图或引用不明确时先确认。原图编辑使用独立的 Platform API Key，计费与 ChatGPT 套餐分开。
- **[提示词增强](prompt-enhancement.md)** 的聊天输入、侧栏独立窗口和媒体输入共用[增强逻辑](../app/src/main/java/me/rerere/rikkahub/data/ai/PromptEnhancement.kt)和文本模型。聊天与生图分别保存规则和思考预算。保留草稿冲突预览、撤销、独立复制，增强后由用户决定是否发送或生成。

### 升级兼容与交付

- [Room 迁移](../app/src/main/java/me/rerere/rikkahub/data/db/migrations/PersonalMigrations.kt)按实际列区分上游与个人版同号的 33、35，补齐索引、预览、工作区挂载、沙箱及历史用量字段。旧备份先在副本升级并验证，再经 [PendingRestore](../app/src/main/java/me/rerere/rikkahub/data/sync/PendingRestore.kt) 应用，保留失败回滚。
- [安装标识迁移](../app/src/main/java/me/rerere/rikkahub/data/datastore/migration/PersonalHostId.kt)仅在新文件缺失、旧值合法时将 `noBackupFilesDir/chatgpt-host-id` 复制到同目录的 `chatgpt_agent_host_id`。保留旧文件和已有新标识。保留[日志脱敏](../common/src/main/java/me/rerere/common/android/CredentialRedactor.kt)，备份和网页设置排除 ChatGPT 凭据，覆盖嵌套提供商。
- 保留固定签名、个人包名与版本、[更新检查](../app/src/main/java/me/rerere/rikkahub/utils/PersonalReleaseFeed.kt)和[安装包校验与系统安装](../app/src/main/java/me/rerere/rikkahub/utils/PersonalUpdateInstaller.kt)。只交付 ARM64 `githubRelease`。不引入通用发布流程、Play AAB、双渠道配置、Google Services 构建插件、Firebase Analytics 或 Crashlytics。保留独立的 Gemini 模型接入。

## 发布前回归及遗留项

| 检查 | 结果 |
| --- | --- |
| 自动回归 | Linux 13 模块 1,525 项通过，零跳过。签名与交付脚本 44 项、本地工具 21 项通过。Actions 9 模块 1,364 项通过，跳过的 DeepSeek 导入测试已在本地用合成归档执行。不同环境用例有重叠。 |
| 设备与回放 | Android 仪器测试 61 项通过，含 Room 32 至 36 的七种历史结构、备份恢复和回滚。Windows 定向 23 项、更新回放 15 项通过。 |
| 构建与 Web | 无签名 ARM64 Release 两次构建摘要一致。Web 类型检查、构建、32 份静态文件比对与 Oxlint 通过。 |
| 签名原包 | 发布前在受控 HTTPS 源实测 **210 → 211 → 212**，逐次通过应用内发现、下载、取消重试、系统安装及数据复核。另验错误包拒绝、旧 ZIP、三入口增强与撤销、图像编辑和版本切换、流式预览、普通及安全模式备份恢复。模型响应使用模拟服务。备用包和 212 仅供验证，均未公开。 |
| 尚未通过的检查 | Android Lint 报告 101 个错误、391 个警告和 1 个提示。59 个错误对应上游原有代码行，42 个涉及旧个人版其他语言缺译。Spotless 报告 46 个文件，Web 格式检查报告 16 个上游文件。未全局忽略或批量改格式。 |

## 下一次发布

按[个人发布约定](personal-release.md#制作并发布正式-apk)核对版本和安装身份，完成本地回归后为新提交取得 `stage` 授权。按[设备验收清单](local-device-qa.md#下一次实际交付的验收单)完成两次受控升级。另获 `publish` 授权后，只在同一提交发布已验收主包，再从原公开版独立验证线上升级。[本次运行号和摘要](#正式发布凭据)只供追溯。后续发布需记录自己的证据，并更新[根目录交接入口](../AGENTS.md)。
