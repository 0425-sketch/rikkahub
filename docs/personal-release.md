# 个人版 Android 发布与签名恢复

**[Release 2 已于 2026-12-30 发布](release-2.md#正式发布凭据)**。公开 210 → 211 的[线上覆盖验收](release-2.md#线上覆盖升级验收)已完成。下列步骤用于下一次获准的发布。历史运行号、主包摘要与授权均只供追溯。

## 安装身份

| 项目 | 固定值或核对方法 |
| --- | --- |
| 包名 / FileProvider | `me.rerere.rikkahub.personal` / `me.rerere.rikkahub.personal.fileprovider` |
| [签名证书 SHA-256](chatgpt-personal-signing.json) | `882c1cc87ccf36c2ac5eb178b8d8ef13ff74a3ac8b759b41aed6e48bddb4e1fd` |
| 交付物 | 个人 fork 的 GitHub Releases，单一 `arm64-v8a`、非调试、固定签名的 `githubRelease` APK。检查[最终构建配置](../app/build.gradle.kts)和 APK 实际身份。 |
| 公开版本沿革 | Debug 209（`3.3.0-personal.9`）→ Release 1（`210 / 3.3.0-personal.10`）→ Release 2（`211 / 3.5.0-personal.11`）。Release 1 标题中保留的「209」指其功能基线。 |
| 签名来源 | [Debug 209](https://github.com/0425-sketch/rikkahub/releases/tag/custom-3.3.0-personal-590dca0ef8ca-45763808599-1) 对应 `590dca0ef8ca2ea3b6d9bd45d345717e5294b013`。签名工作流仍核验这份历史包，保留原标签及附件，勿删除、替换或再分发。 |

覆盖安装应保持同一个 Android 用户、UID、首次安装时间和数据目录。另核对应用安装标识和能实际验证的 Keystore 状态。ChatGPT 旧标识的迁移规则见[升级兼容与交付](release-2.md#升级兼容与交付)，账号可能需按上游 SIWC 重新登录。

## 已安装 Release 1 及后续个人正式版

[侧栏更新器](../app/src/main/java/me/rerere/rikkahub/utils/PersonalReleaseFeed.kt)分页检查个人仓库的[公开发布列表](https://api.github.com/repos/0425-sketch/rikkahub/releases?per_page=100&page=1)，跳过草稿和预发布，读取 `build-provenance.json`。按有效的 `versionCode` 选择高于已安装版本的最高版本。GitHub 的 [Latest](https://github.com/0425-sketch/rikkahub/releases/latest) 用于交叉核对。

[安装器](../app/src/main/java/me/rerere/rikkahub/utils/PersonalUpdateInstaller.kt)使用私有缓存 `personal-updates`。保持来源、提交、包名、固定证书、版本、架构、文件名、大小与摘要的全程校验。经 FileProvider 临时授权系统安装器读取。若系统提示，允许此应用安装未知应用，返回后确认更新。取消后可重试，缓存需重新校验。保留原安装，无需在公共下载目录寻找文件。

## 制作并发布正式 APK

只在 `0425-sketch/rikkahub` 的默认分支 `custom-3.2.0` 手动运行 [Personal Release · stage or publish a tested ARM64 APK](../.github/workflows/chatgpt-test-apk.yml)。普通推送不会触发签名或发布。**制作签名候选与正式发布分别取得用户当次明确授权。**

1. **确定版本和提交。** 核对最新稳定公开版、实际设备版本和签名。在 [gradle.properties](../gradle.properties) 递增 `personalVersionCode` 至高于两者，递增 `personalVersionName` 的 `X.Y.Z-personal.N` 序号。[发布脚本](../tools/personal-release.py)按版本码减 209 计算 Release 序号，检查 `stage_notes`、更新提示和证明字段。按[本地维护手册](local-maintenance.md)完成回归、仪器测试与无签名重复构建，确认默认分支提交对应实际验收源码。
2. **签名并暂存。** 获准后选择 `operation=stage`。两台干净的 GitHub 托管运行器分别核验 Debug 209、独立恢复固定签名并构建。核对成功运行的完整提交、运行号、尝试次数，以及 `qa-personal-<run>-<attempt>` 私有草稿的 11 个附件。记录主包 `primary.apk` 的独立 SHA-256。`backup.apk` 用于恢复验证，`next-candidate.apk` 由 `-PpersonalNextCandidate=true` 生成，仅用于下一跳测试。
3. **连续验收。** 按[设备手册](local-device-qa.md#下一次实际交付的验收单)在同一隔离设备用合成数据完成「公开版 → 主候选 → 高一版非公开后继」。两次均由原客户端从获准的受控源发现、校验和下载，交给系统安装器确认。逐跳核对取消与重试、安装身份、已安装 APK 摘要、冷启动和数据。另验错误包拒绝与备份恢复。本轮用来验证第二次升级的 212 测试包不得作为后续正式包发布。
4. **发布验收原件。** 验收通过并另获授权后，确认默认分支仍是同一完整提交，再选 `operation=publish`。`stage_run` 和 `stage_attempt` 填签名构建的运行号和尝试次数，`tested_sha256` 填通过设备验收的主包摘要。提交、运行、附件或摘要不一致时，暂停发布并查明原因。若改用新提交，重新制作并验收相应候选。发布直接使用主包原件，禁止重建、重签或替换。
5. **回读与线上复验。** 核对公开标签、Latest 和应用使用的发布列表。匿名下载 APK、`.apk.sha256`、`build-provenance.json` 和 `signing-restoration-verification.json`，对照主包、固定证书、版本、提交及两次恢复记录。按[公开源覆盖复验](local-device-qa.md#公开源覆盖复验)在独立空白副本上从原公开版实测应用内更新，逐项对比升级前后数据。将证据摘要、未测项与新基线写入交接文档，原始材料留在本机。

## 仅适用于从历史 Debug 209 首次迁移

从 209 首次迁移时，打开聊天侧栏，点新版本卡片，查看说明后点 ARM64 APK。下载完成后，用手机的文件管理器进入内部存储的「Download／下载」，点开该 APK，选择系统软件包安装程序，再点「更新」或「安装」。Android 若提示安装权限，为这个文件管理器允许安装应用后返回即可。在验收用的 Android 11 上，点下载通知会回到旧 App，通过文件管理器可以完成覆盖安装。保留原安装和数据即可。后续更新按上文的个人正式版流程操作。

## 恢复固定签名

下列恢复命令仅在已授权的 Actions 作业内执行，禁止在开发机恢复真实私钥。主、备两份签名材料分别位于 **同一个** GitHub 仓库 `0425-sketch/rikkahub` 的 Actions Secrets，名称为 `RIKKAHUB_PERSONAL_SIGNING` 和 `RIKKAHUB_PERSONAL_SIGNING_BACKUP`。两个独立的构建作业分别只接收自己的这份 Secret。每个作业使用以下恢复流程，其中 `SOURCE` 为 `primary` 或 `backup`。

```bash
python3 tools/chatgpt-signing.py restore --source "$SOURCE" \
  --identity docs/chatgpt-personal-signing.json --output "$RUNNER_TEMP/personal-signing"
```

恢复脚本打开 PKCS12，核对公开证书，并用密钥签名和验证本地挑战。GitHub Actions 向后续构建步骤注入原有 `CHATGPT_TEST_*` 签名配置，Gradle 的个人签名配置将它用于 `githubRelease`。工作流只保留公开恢复回执，清理临时签名文件，以 `apksigner verify --verbose --print-certs` 对两份实际 APK 验签。恢复失败时保留可验证的原副本并排查 Secret 或运行器配置，禁止生成替代密钥覆盖安装身份。

仓库中尚无维护者指定的外部安全保管目标或可用来加密恢复包的接收者公钥，现有的两个 Secrets 均依赖该仓库的访问权限。建立仓库外恢复副本时需另行确定维护者控制的目标或经核对的接收公钥，避免在聊天、Git、日志、附件或 CI 缓存中传递私钥与密码。
