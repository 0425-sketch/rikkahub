# RikkaHub 个人自用 fork 维护指南

**本 fork 仅供仓库所有者个人使用。唯一交付方式是通过本仓库的 GitHub Releases 发布固定签名的 ARM64 `githubRelease` APK，覆盖更新原应用，保留聊天记录、媒体、记忆和设置。ChatGPT 使用上游 SIWC，升级后可能需要重新登录。**

本地 Codex 负责开发、审查、整合、构建、测试、排障和验收，协调现有 GitHub Actions 完成获准的签名与发布。无需云端 Codex。即使仓库和 Release 公开可见，也只按个人使用需求维护。其他用户支持、商店分发和上游发版均不在维护范围内。

## 仓库与开发基线

| 对象 | 如何使用 |
| --- | --- |
| [个人 fork](https://github.com/0425-sketch/rikkahub) | `0425-sketch/rikkahub` 是开发、推送、Actions 和应用内更新的目标。主仓 `origin` 的读取和推送地址都应指向这里。当前默认分支 `custom-3.2.0` 是长期分支，分支名不能用来推断应用版本。 |
| [上游项目](https://github.com/rikkahub/rikkahub) | `rikkahub/rikkahub` 是代码来源，默认分支为 `master`。整合前从这里核实正式标签。主仓的 `origin/master` 属于个人 fork，供 Spotless 比较，不能用作上游最新代码或整合基线。 |
| [已公开的个人版](https://github.com/0425-sketch/rikkahub/releases/latest) | 核对发布提交、构建证明、APK 和实际安装版本。工作树、默认分支最新提交、已发布构建与设备安装可能各不相同。 |

## 新会话接手

**[Release 2 交接](docs/release-2.md)** 记录了 2026-12-30 的正式发布。`211 / 3.5.0-personal.11` 构建于 `c5d8ed4e`，已从公开 210 [实测应用内覆盖升级](docs/release-2.md#线上覆盖升级验收)。旧 14 项计划已作废，本次签名和发布已结束。无需重发 211，也不要复用本轮授权。

1. 先读[源码基线与个人改动](docs/release-2.md#源码基线与个人改动)、[本地维护手册](docs/local-maintenance.md)和[个人发布约定](docs/personal-release.md)。接续本机任务时，从 `%USERPROFILE%\AppData\Local\RikkaHubSetup\handover-*\` 查阅最新的 `RESUME.md` 和验收报告。历史任务、计划和授权只用于了解背景。
2. 用 `git --no-optional-locks status --short --branch --untracked-files=all`、`git rev-parse HEAD`、`git diff --stat`、`git diff --cached --stat` 和 `git worktree list` 核对现场，包括未跟踪文件。确认远端读写目标、跟踪关系和实际默认分支。新开发以个人仓库默认分支的最新提交为起点。有未提交工作、分叉或远端变化时先比较并保留现场，禁止直接重置或覆盖。
3. 进入子目录先读适用的 `AGENTS.md`。若 Windows 上 `web-ui/AGENTS.md` 仅含链接目标，继续读 [web-ui/CLAUDE.md](web-ui/CLAUDE.md)。隔离副本的远端可能指向本机，勿从副本推送。若本地手册或 `tools/local/` 缺失，先核对 Windows 主仓及本机交接记录。
4. 额外权限按全局 `AGENTS.md` 用简体中文事先说明范围与风险并申请。重启、账号登录和设备操作前先告知用户。不得在对话、日志或提交中暴露凭据、授权码、私钥、真实聊天或个人备份。测试使用合成数据，设备操作只指定本项目的隔离模拟器，避免触及日用手机。

## 区分上游实现与个人改动

- Release 2 直接从[上游 3.5.0 正式标签](https://github.com/rikkahub/rikkahub/tree/94a1c7f2e6b99ed03b3127b3f95956f9409e10ba)开始。登录、注册、刷新、撤销、会话请求和工具路由跟随上游。模型目录只额外保存增强界面要用的思考档位。
- 个人功能为 [OpenAI Platform 图像](mediagen/README.md)和[提示词增强](docs/prompt-enhancement.md)。保留个人安装与更新、数据迁移、恢复和凭据脱敏。公开 Release 1 来自 `f7d267a2`。`859ac94e` 是移植时的旧个人分支头，旧版诊断、搜索和登录实现仅用于追溯。
- **个人版新增的交付流程**包括固定签名恢复、自用版本管理和应用内更新。工作流配套脚本有 `tools/personal-release.py`、`tools/chatgpt-signing.py`、`tools/release_delivery.py` 和 `tools/verify-release-runtime.py`。`tools/local/` 服务于本地维护。
- **已移除的集成**包括 Google Services 构建插件、Firebase Analytics 和 Crashlytics。不要按旧指南补回插件、依赖、`google-services.json`、通用发布工作流、Play AAB 或双渠道配置。`ai` 中的 Google/Gemini 模型接入是独立功能，应保留。

### 整合上游

收到整合任务后，核实目标正式标签及完整提交，并从合并历史确认上次整合的上游提交。以 Release 2 为起点时，用 `94a1c7f2` 比较上游差异，用 `c5d8ed4e` 查 211 的发布源码，再查默认分支上后续提交。每次重新核实基线，不自动跟进上游分支头。

1. 以上次整合的上游提交为共同基线。用 `git diff <基线> HEAD -- <路径>` 查个人改动，用 `git diff <基线> <目标> -- <路径>` 查上游变化。结合 `git log -- <路径>` 追溯意图，另查暂存、未暂存和新增文件。
2. 按功能逐项合并。即使 Git 自动合并成功，也要检查行为是否改变。重点复核本指南、签名与版本、更新来源、依赖、会话、迁移、备份和下列个人功能。保留用户已选的设置，避免新默认值覆盖。不要整份覆盖双方都改过的文件或恢复已移除的服务。
3. 记录上游标签与提交、个人基线、取舍、回归结果和未验证项。整合完成不自动触发签名或发布。

## 开发时要保留的行为

模块以 [settings.gradle.kts](settings.gradle.kts) 为准。`app` 负责原生 Android 多模型聊天客户端（Kotlin、Jetpack Compose）、服务与持久化，`ai` 负责模型和消息，`oauth` 负责授权基础设施，`mediagen` 负责媒体生成。`search`、`speech`、`document` 分别处理搜索、语音和文档，`common`、`ui`、`material3` 提供公共能力。

### 会话和模型

- 新会话从助手取得默认值。首次保存后，[ConversationConfig](app/src/main/java/me/rerere/rikkahub/data/model/ConversationConfig.kt) 中的模型、推理、搜索、MCP、工作区和技能等设置只随当前会话变更。通过 `Settings.getAssistantOf(conversation)` 和 `Settings.getChatModelOf(conversation)` 读取。
- 加载后以 `ConversationSession` 的内存状态为准。通过 `ChatService` 对最新状态执行 `session.update { latest -> … }` 和 `flush()`，删除也走同一服务。勿将旧快照整份写回，以免覆盖流式内容或让已删会话重新出现。
- `MessageNode` 用 `selectIndex` 选择 `UIMessage` 分支。修改[生成流程](docs/references/chat-generation-pipeline.md)时核对请求前的 `InputMessageTransformer`、流式合并及 `OutputMessageTransformer` 的 `visualTransform()` 与 `onGenerationFinish()`。保留多轮工具调用、推理回传和会话隔离。升级时保留旧记录中区分缺报和明确零值的字段。新请求按上游统计。
- 维护 Sign in with ChatGPT（SIWC）的动态注册、身份校验、续期、撤销和会话关联。诊断日志须脱敏，脱敏处理不能改动实际请求。不得重新引入 Release 1 登录实现。
- 分清 OpenAI Platform 生图与 `SiwcImageHistory.kt` 处理历史图片时各自使用的账号和模型。保留[聊天与生图提示词增强](docs/prompt-enhancement.md)各自的规则、思考设置和撤销行为，增强后由用户决定是否发送或生成。

### 数据与备份

- 上游和个人版的 Room 33、35 结构不同。[按实际列迁移至 37](app/src/main/java/me/rerere/rikkahub/data/db/migrations/PersonalMigrations.kt)，保留两套历史样本及上游导出结构。
- 修改 Room、DataStore 或备份时，验证原地升级、普通及安全模式备份、`PendingRestore` 恢复旧备份和失败回滚。覆盖更新保留原安装标识，新 SIWC 使用 `noBackupFilesDir/chatgpt_agent_host_id`，可重新登录，导出的备份须排除 ChatGPT 凭据。不得用清数据或卸载重装解决迁移问题。

### 界面、终端与 Web

- 界面沿用 [MaterialExpressiveTheme](app/src/main/java/me/rerere/rikkahub/ui/theme/Theme.kt) 和 Material 3 Expressive 的形状、强调字体与动效。设置页优先使用分段 [CardGroup](app/src/main/java/me/rerere/rikkahub/ui/components/ui/CardGroup.kt) 和整行点击。复用所属模块 `values*/strings.xml` 与 `stringResource`，新键沿用页面前缀。按需使用 `tools/i18n`（Bun），不主动扩展为全语言翻译。
- `workspace` 隔离文件和命令执行。[terminal](terminal/README.md) 保持 `com.termux.terminal` 与 `terminal-view` 的二进制兼容。`TerminalSession` 通过 `TerminalTransport` 接入本地 PRoot 的 `LocalPtyTransport` 或 SSH 的 `RemoteTerminalTransport`。
- React 前端在 `web-ui/`，Ktor 服务在 `web/`。`web/src/main/resources/static` 由前端构建重新生成，勿直接编辑。使用锁文件和 `web-check`，注意 `pnpm run lint` 会自动改文件。

## 本地验证

Windows 主仓用于开发。先在根目录运行 `.\tools\local\RikkaHub.cmd doctor` 做离线检查。需要联网核对且 GitHub CLI 已登录时，`doctor --online --github` 可只读核对仓库权限和工作流，不能证明写入或发布已成功。

构建和测试使用隔离副本。Windows 用 `.\tools\local\RikkaHub.cmd --repo <副本路径> <动作>`，WSL2 在 Linux 原生目录的副本内用 `rh` 或 `bash tools/local/rh`。两端入口无参数时均显示帮助。确认副本的提交及待测改动与主仓一致，包含新增、删除和未跟踪文件。不要在 `/mnt/c` 下跑 Linux 回归或跨系统复用构建目录。优先利用现有缓存，重负载串行执行。

| 变更范围 | 验证方法 |
| --- | --- |
| 仅文档 | 核对事实、链接和 `git diff --check`，无需构建 APK。 |
| 日常开发 | `test-target --module <模块> --tests <用例>` 定位问题。Gradle 任务 `:app:assembleGithubDebug` 仅供本地调试，包名带 `.debug`。`web-check` 检查前端构建和静态文件。`lint` 分别检查 `:app:lintGithubRelease` 和 `spotlessCheck`，不批量改格式。 |
| 完整回归 | 首次在隔离副本用 `web-check` 准备前端依赖。依赖就绪后在 WSL2 用 `rh --offline test-linux`。按 `tools/local/results.py` 核对 13 个模块的 JVM 测试，另查 Python 测试、Web 复制校验和 `:app:compileGithubDebugAndroidTestKotlin`。`test-windows` 用于 Windows 诊断。对照 `report.json` 和新生成的 JUnit XML 逐项查失败及跳过原因，不以历史失败数作为通过标准。 |
| 设备行为 | 仪器测试须按[设备手册](docs/local-device-qa.md)用 `tools/local/instrument.py` 在指定空白模拟器上运行。不能把源码编译成功当作设备测试通过。区分模拟响应、真实账号和真实服务的验证结果。 |
| 正式版构建检查 | `release-check --repeat` 使用 `-PpersonalUnsigned=true :app:assembleGithubRelease`。检查 ARM64、版本、R8、运行时依赖、Manifest、资源、DEX 与重复构建摘要。无签名包不能安装或交付。 |

保留既有构建及报告。交接时说明基线、本轮改动、实际通过和失败的检查、未验证项及下一步。机器路径、原始日志和临时状态留在仓库外的本机记录中。

## 个人 Release 覆盖更新

- 保持包名 `me.rerere.rikkahub.personal` 和[固定签名证书指纹](docs/chatgpt-personal-signing.json)不变。[应用构建脚本](app/build.gradle.kts) 会为 `githubRelease` 覆盖 `defaultConfig` 的包名和版本，须核验最终 APK。
- 准备发布时递增 [gradle.properties](gradle.properties) 的 `personalVersionCode` 和 `personalVersionName`（`X.Y.Z-personal.N`），确保版本码高于已发布和日用设备已安装版本。Debug 209 是最后一个公开的 Debug 包，也是签名核验依据，保留原标签及附件，不再分发。
- [PersonalReleaseFeed.kt](app/src/main/java/me/rerere/rikkahub/utils/PersonalReleaseFeed.kt) 只从个人 fork 的公开稳定发布中选择版本码更高且证明有效的版本。[PersonalUpdateInstaller.kt](app/src/main/java/me/rerere/rikkahub/utils/PersonalUpdateInstaller.kt) 在私有缓存 `personal-updates` 校验 APK，经 FileProvider 交给系统安装器。保留来源、提交、包名、证书、版本、架构、大小和 SHA-256 校验，验证错误包会被拒绝，取消后仍能重试。

**制作签名候选和公开发布各需用户本次明确授权。** 只使用个人仓库默认分支的[手动工作流](.github/workflows/chatgpt-test-apk.yml)。不得在开发机恢复真实私钥，签名恢复失败时禁止生成替代密钥。

1. 获准 `stage` 后核对提交、主备两次独立签名恢复和草稿附件。草稿仅供验收，应用不会从公开更新源发现它。
2. 按设备手册用合成数据，在受控更新源连续实测「已发布版 → 主候选 → 高一版的非公开后继」。每次都要经过应用内发现、下载和系统覆盖安装，复核 UID、首次安装时间、登录标识、聊天、图片、设置与用量。脚本回放或同版本覆盖不能替代两次升级。
3. 验收通过并另获 `publish` 授权后，核对同一提交、`stage_run`、`stage_attempt` 和主候选的 `tested_sha256`。只发布实际验收的主 APK 原件，禁止重建或改用备用包、后继包。发布后回读 Latest 的 APK、`.sha256`、`build-provenance.json` 与 `signing-restoration-verification.json`，从原公开版复验线上更新。将发布标签、构建提交、运行号和尝试次数、主包摘要、线上升级结果与未验证项同步到交接记录，更新“新会话接手”中的入口。
