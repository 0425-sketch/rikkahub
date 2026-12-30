# 个人版 Android 发布与签名恢复

## 安装身份

Debug 209 是最后一个公开的 Debug 版本。第一次正式版的标题为「RikkaHub Release 209（Release 1）」，功能基线是 `590dca0ef8ca2ea3b6d9bd45d345717e5294b013`。Android 安装版本从 `209 / 3.3.0-personal.9` 增至 `210 / 3.3.0-personal.10`。新旧 APK 的包名均须为 `me.rerere.rikkahub.personal`，签名证书 SHA-256 均须为 `882c1cc87ccf36c2ac5eb178b8d8ef13ff74a3ac8b759b41aed6e48bddb4e1fd`。Android 据此原地升级，同一用户下沿用原 UID、数据目录和 Android Keystore。FileProvider 仍为 `me.rerere.rikkahub.personal.fileprovider`，Release 2 将合法的旧 `chatgpt-host-id` 复制到上游使用的 `noBackupFilesDir/chatgpt_agent_host_id`，保留原文件和已有的新标识。升级后 ChatGPT 可能需要重新登录。

固定签名、个人版本字段和应用名由 `githubDebug` 交接给 `githubRelease`。日常构建与复验见[本地维护手册](local-maintenance.md)。[Debug 209](https://github.com/0425-sketch/rikkahub/releases/tag/custom-3.3.0-personal-590dca0ef8ca-45763808599-1) 及其附件保留在历史发布页，供工作流核验签名来源。勿删除、替换或继续分发旧包。

## 已安装 Release 1 及后续个人正式版

以 [GitHub 公开版本](https://github.com/0425-sketch/rikkahub/releases/latest)、实际设备版本和签名为准。侧栏检查已公开的稳定版本，按合法 `versionCode` 选择更高版本，读取 `build-provenance.json` 并核对来源、包名、固定证书、版本、架构、文件名、大小与摘要。草稿不会自动出现。用户选择安装后，应用将通过校验的 APK 保存在私有缓存 `personal-updates`，经 FileProvider 授予系统安装器临时读取权限。若系统提示，允许此应用安装未知应用，返回后确认更新。取消安装后可重试，缓存仍需通过校验。无需在公共下载目录寻找文件或卸载原应用。

## 制作并发布正式 APK

取得本次 `stage` 授权后再制作候选。发布前完成[设备验收清单](local-device-qa.md)，另行取得针对已验收主包的 `publish` 授权。任一包、运行号、尝试次数、提交或摘要不一致都应暂停，重新核对。旧草稿、备用恢复包与第二跳后继均不可作为上线主包。

1. 在默认分支 `custom-3.2.0` 的发布提交更新 `gradle.properties` 中的 `personalVersionCode` 与 `personalVersionName`。先核对同包名的公开版本和日用设备已安装版本。版本码须高于两者，版本名沿用 `X.Y.Z-personal.N` 并递增。Release 2 从 `210 / 3.3.0-personal.10` 升级至 `211 / 3.5.0-personal.11`。
2. 在 Actions 手动打开 **Personal Release · stage or publish a tested ARM64 APK**，选择默认分支及 `stage`。两台干净的 GitHub 托管运行器分别下载并核验原始 209，恢复固定签名，构建优化后的 GitHub Release。候选、备用恢复校验用 APK 和高一版的升级测试包暂存在仅仓库协作者可见的 `qa-personal-<run>-<attempt>` 草稿。该草稿由工作流管理。正常推送代码不会启动 APK 发布流程。
3. 在独立测试设备上用原始已发布版本建立虚构聊天、图片、记忆、设置和用量。在受控测试源按草稿中的正式元数据测试发现与下载，对照主候选的 SHA-256，再覆盖安装并检查保留的数据。用高一版的非公开候选从正式包再走一次发现、下载、系统安装和数据复核。记录包名、签名、版本、数据验证、测试源和实际用到的服务。
4. 验收通过后，在同一构建提交的默认分支再次运行该工作流，选择 `publish`，填写原始 `stage_run`、`stage_attempt` 和已在设备上验收的主 APK 的 `tested_sha256`。工作流复用该 APK，验证两次独立恢复，上传 APK、校验和、恢复证明及构建证明，正式发布为 Latest 并回读。随后使用原始旧版复核线上发现、下载与系统覆盖安装。

## 仅适用于从历史 Debug 209 首次迁移

从 209 首次迁移时，打开聊天侧栏，点新版本卡片，查看说明后点 ARM64 APK。下载完成后，用手机的文件管理器进入内部存储的「Download／下载」，点开该 APK，选择系统软件包安装程序，再点「更新」或「安装」。Android 若提示安装权限，为这个文件管理器允许安装应用后返回即可。在验收用的 Android 11 上，点下载通知会回到旧 App，通过文件管理器可以完成覆盖安装。保留原安装和数据即可。后续更新按上文的个人正式版流程操作。

## 恢复固定签名

公开指纹保存在 `docs/chatgpt-personal-signing.json`。主副副本分别位于 **同一个** GitHub 仓库 `0425-sketch/rikkahub` 的 Actions Secrets，名称为 `RIKKAHUB_PERSONAL_SIGNING` 和 `RIKKAHUB_PERSONAL_SIGNING_BACKUP`。两个独立的构建作业分别只接收自己的这份 Secret。每个作业使用以下恢复流程，其中 `SOURCE` 为 `primary` 或 `backup`。

```bash
python3 tools/chatgpt-signing.py restore --source "$SOURCE" \
  --identity docs/chatgpt-personal-signing.json --output "$RUNNER_TEMP/personal-signing"
```

恢复脚本打开 PKCS12，核对公开证书，并用密钥签名和验证本地挑战。GitHub Actions 向后续构建步骤注入原有 `CHATGPT_TEST_*` 签名配置，Gradle 的个人签名配置将它用于 `githubRelease`。工作流只保留公开恢复回执，清理临时签名文件，以 `apksigner verify --verbose --print-certs` 对两份实际 APK 验签。恢复失败时保留可验证的原副本并排查 Secret 或运行器配置，禁止生成替代密钥覆盖安装身份。

仓库中尚无维护者指定的外部安全保管目标或可用来加密恢复包的接收者公钥，现有的两个 Secrets 均依赖该仓库的访问权限。建立仓库外恢复副本时需另行确定维护者控制的目标或经核对的接收公钥，避免在聊天、Git、日志、附件或 CI 缓存中传递私钥与密码。
