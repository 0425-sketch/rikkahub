# 个人版的本地维护

## 新会话先核实现场

1. 读根目录 [AGENTS.md](../AGENTS.md)、[Release 2 交接](release-2.md)首节、[个人发布约定](personal-release.md)和[设备验收手册](local-device-qa.md)。区分这次任务的授权、历史做法和未来计划。找到本机专用记录时，核对日期、源提交和未提交内容。
2. 在项目根执行以下只读检查。`doctor` 默认离线，不启动 adb。`--online` 对照公开仓库默认分支的 HEAD。`--github` 需已获授权的 GitHub CLI，会向 GitHub 查询账号是否匹配、权限、工作流与第一页草稿数。它不测试写入或触发工作流。若需重新登录，先告知用户，由用户完成授权。不要显示令牌或复制凭据到 WSL。

```powershell
git --no-optional-locks status --short --branch --untracked-files=all
git rev-parse HEAD
git branch -vv
git remote get-url --all origin
git remote get-url --push --all origin
git diff --stat
git diff --cached --stat
git worktree list
.\tools\local\RikkaHub.cmd doctor

# 需要联网时核实远端，先确认 origin 的读取和推送均指向个人 fork
git ls-remote --symref origin HEAD refs/heads/custom-3.2.0
.\tools\local\RikkaHub.cmd doctor --online --github
gh release view --repo 0425-sketch/rikkahub --json tagName,targetCommitish,isDraft,isPrerelease,url
```

3. 开发主仓应为 `0425-sketch/rikkahub`，接手时默认分支为 `custom-3.2.0`。独立副本的 origin 可能指向本机，勿在这些副本推送。核对 Git 作者、提交者、远端读取与推送目标、主仓分支跟踪、`origin/master` 和 GitHub 最新公开交付。存量改动、额外远端地址、远端前进或历史分叉均应先分析。不要覆盖未提交工作、重置分支、删除旧报告或用新构建冲掉旧证据。
4. 记录当前工作起点、用户本轮允许的操作、待验收项和最后一个可复现命令。只在获准范围内同步、切换和写入。不要把私密工作日志、扫码信息、授权码、账号配置、真实备份或签名材料加入项目。需要额外权限时遵守全局说明规则。

沙盒有时能读取公开 Git 分支，却不能访问 Windows 凭据管理器。如果 `--github` 单独失败，先按全局权限规则在普通用户环境复核现有授权，避免把沙盒限制误判为需要重新登录。GitHub CLI 和本仓库专用 HTTPS 凭据助手均使用 Windows 账号下的现有登录，本地验证副本和 WSL 不需要复制凭据。

## 从 Release 2 继续开发

[上游标签、个人旧分支、开发分支和发布提交](release-2.md#源码基线与个人改动)各有用途。先比较本地与远端默认分支，保留未提交工作。核对公开标签与 `build-provenance.json` 的 `source_commit`。发布之后默认分支可以有交接文档等新提交，勿将分支回退到发布提交。`origin/master` 只用于 Spotless 比较。

在有完整历史的主仓中，用以下只读命令复核 211。前两行需联网。若本地缺少标签或提交，先核实远端仓库和目标对象。

```powershell
git ls-remote https://github.com/rikkahub/rikkahub.git 'refs/tags/3.5.0' 'refs/tags/3.5.0^{}'
git ls-remote origin refs/tags/custom-3.5.0-personal-c5d8ed4e22f2-52696159267-1
git rev-parse '3.5.0^{commit}'
git show -s --format="%H %P" c5d8ed4e
git diff --stat 94a1c7f2 c5d8ed4e
git diff --stat c5d8ed4e HEAD
```

第一份差异是上游 3.5.0 到公开 211 的个人改动，第二份是发布后本地分支已提交的变化。整合下一个正式标签时，以 `94a1c7f2` 为共同起点，分别比较个人默认分支最新提交和已核实的上游目标。按功能核对两边都改过的文件，尤其是模型、媒体、迁移、备份、签名和更新器。完成下一次整合后记录新的共同基线。

## 两套执行环境

开发、GitHub CLI、Android SDK 和正式包设备验收在 Windows。完整 JVM 回归在 WSL2 Ubuntu 24.04 的 Linux 文件系统。两边用各自的 JDK 21、Android SDK、Gradle 用户目录、Node 22、pnpm、Python 虚拟环境和生成物。避免在 `/mnt/c` 构建或跨系统复用 `node_modules`、`.gradle` 工作目录、`build`、本地路径配置及原生工具。验证机可从已验证的本地归档恢复依赖缓存，仍需核对 Wrapper、Robolectric 两个 JAR 和实际解析的依赖。

Windows 的安装根从 `$env:USERPROFILE\AppData\Local\RikkaHubSetup` 查找。沙盒的 `LOCALAPPDATA` 可能重定向。`RikkaHub.cmd` 只为子进程设置路径，默认显示帮助。当前目录或显式的 `--repo` 决定实际操作的仓库。脚本不切换到主仓。Linux 的 `rh` 可从已安装的独立工具目录执行，也可在包含这些工具的源码根使用 `bash tools/local/rh`。使用前检查实际路径及提交。

从 PowerShell 调用 WSL 时，按本机交接记录核实发行版名、Linux 用户和隔离副本的 Linux 绝对路径，分别设置 `$distro`、`$linuxUser`、`$linuxCopy`。以下命令使用副本内的 `tools/local/rh`，不依赖某个固定用户名。

```powershell
$setup = Join-Path $env:USERPROFILE 'AppData\Local\RikkaHubSetup'
$rh = Join-Path $setup 'RikkaHub.cmd'
$copy = Join-Path $env:USERPROFILE 'Projects\RHVerify'
& $rh
& $rh --repo $copy doctor
wsl.exe -l -v
wsl.exe --distribution $distro --user $linuxUser --cd $linuxCopy --exec bash tools/local/rh doctor
```

- 对新任务优先使用干净的独立源码副本。先在主仓检查历史，把所需提交同步到副本并核对完整 SHA。首次克隆还要确认 Spotless 所需的 `origin/master` 指向正确历史，不能把默认分支伪装成 master。已有副本有改动时先保留，禁止强制覆盖。
- 测未提交工作时列出经审查的文件清单，包括新增、删除、执行位和符号链接。在目标副本确认同一基线和原文件状态，只同步这份变更。用 `git diff --check`、`git diff --stat HEAD`、`git ls-files --others --exclude-standard` 和文件摘要复核，文本跨系统仅允许预期的行尾转换。记录改动清单和工具版本，单凭 HEAD 不能代表工作树内容相同。
- 工具要求 Python 3.11 以上和测试环境中的 PyNaCl。当前脚本从 `ci-python` 和 `robolectric-sdks` 查找依赖，Linux 安装根为 `~/.local/share/rikkahub`。SDK 应有 37.0 和 37.2 两个平台、36.0.0 和 37.0.0 两版 Build Tools、NDK 28.2.13676358、CMake 3.22.1、Ninja、命令行工具和平台工具。工具版本变更以项目和工作流为准。核对当前解析路径，缺哪项再补哪项。
- 先用已有缓存。`--offline` 传给 Gradle 和 pnpm 安装步骤，Robolectric 单独校验并使用本地 SDK。离线选项不会隔离整个操作系统的网络。若缺依赖，定位制品后在允许的网络环境下载。仅在当前代理确实可用时给当前命令传 `--proxy-port <端口>`。WSL2 的 localhost 与 Windows 代理可能不通。直接网络可用就无需更改系统代理或网络模式。

## 运行与判断

下列命令会写入**指定副本**的构建目录、依赖缓存及独立报告目录。Web 构建会按项目脚本清空并重建该副本的 `web/src/main/resources/static`。先核对它是生成目录。使用全新副本时先安装 Web 依赖。切勿在含固定签名环境变量、持久个人构建覆盖项或未知 Gradle 初始化脚本的环境运行。

```powershell
& $rh --repo $copy --offline web-check
& $rh --repo $copy python
& $rh --repo $copy --offline test-target --module app --tests '*.SettingsStoreTest'
& $rh --repo $copy --offline test-windows
& $rh --repo $copy --offline release-check --repeat
& $rh --repo $copy lint
wsl.exe --distribution $distro --user $linuxUser --cd $linuxCopy --exec bash tools/local/rh --offline test-linux
```

在 Linux 内也可直接执行 `rh --offline web-check`、`rh --offline test-linux`。若只有第一次配置需要下载依赖，去掉 `--offline`。运行前检查可用内存和磁盘。默认采用 4 GiB 堆、2 workers、进程内 Kotlin 编译，重负载优先串行。Windows 全量测试会在 R 盘空闲时临时映射短目录，并在退出时核对映射再撤销。遇到占用立即停止。进程异常中断时先用 `subst.exe` 查归属，切勿释放别人的盘符。

| 入口 | 应看到的证据 |
| --- | --- |
| `web-check` | 冻结安装、类型生成和检查、实际构建、静态文件逐一比对、无修复的 oxlint 和格式检查。每一步记录退出码。`pnpm run lint` 含自动修复，不能代替检查。 |
| `test-windows` / `test-linux` | 13 模块强制重跑、新生成的 JUnit XML、按模块统计和异常清单、Python、`:app:compileGithubDebugAndroidTestKotlin` 与 Web 复制检查。编译仪器测试源码不代表在设备上执行。 |
| `test-target` | 单模块按测试名称定向重跑，用于定位，不能替代全量回归。 |
| `release-check --repeat` | 显式 `-PpersonalUnsigned=true :app:assembleGithubRelease`，ARM64 包名、版本、对齐、缺签名诊断，R8 配置、映射与裁减记录，运行时依赖、合并及包内 Manifest、资源、权限、Provider 和 DEX。增量重建比较同一副本的 APK 摘要。无签名包不可安装或交付。 |
| `lint` | `:app:lintGithubRelease` 与 `spotlessCheck` 独立退出码。查看报告和存量差异，不批量修复。 |
| `verify-public` | 按独立来源给定的 SHA-256、版本号、版本名验证固定证书、单签名、包结构和架构。参见[设备手册](local-device-qa.md)。 |

默认报告保存在各安装根的 `runs/<UTC 时间>-<动作>/`。可用全局参数 `--out` 指定源码树之外的父目录。`report.json` 保存源提交、改动摘要、工具摘要、每步结果及源文件是否改变。`success=false` 表示未通过或未完成，必须检查退出码、步骤、日志、数量及跳过项。`compare` 接收两份全量 `report.json`，比较失败集合、测试名摘要及新跳过项。样本集改变时不得仅以失败数减少判定修复。XML 和构建日志可能含路径或测试内容，只在本机受控目录保留。

## 本地回归的已知边界

[Release 2 回归及遗留项](release-2.md#发布前回归及遗留项)记录了本次各环境结果。Linux 全量覆盖 Actions 的 `oauth ai common mediagen ui search speech workspace app` 及 `document material3 terminal web`。本次用合成 DeepSeek 导出包和仓库内 PDF 样本补齐外部样本测试。Windows 的 JVM 测试只做定向验证与更新回放。复验时单独记录 Android Lint、Spotless 与 Web 格式检查的失败明细，按文件和规则比较。

- Android DataStore 测试需要真实的 SDK 分支。普通 JVM 的 Android 桩可能给出 SDK 0，令文件替换走旧路径。相关测试使用 Robolectric API 35 与真实 DataStore，保留账号刷新、迁移和并发断言。下载器测试按 URI 分段断言。Python 显式关闭 SQLite 连接，同时保留事务提交或回滚。独占创建、拒绝覆盖及类 Unix 权限位分别检查，Windows 安全性另查 ACL。
- Windows 的本机 Shell、SFTP 路径、符号链接和 Android 共用存储语义不能用统一跳过来解决。Linux 负责 POSIX 行为与完整回归，文件分享、备份恢复、媒体和安装连续性还需 Android 实测。任何新增失败、跳过或原有偶发异常都要单独排查。
- 旧版 `44063132` 的 1,503 项集合及后续兼容复测中的 Windows 38 项失败（workspace 28 项、app 10 项）仅用于追溯历史差异。复核失败清单时比较完整的模块、用例和异常类型，不设历史允许失败数。
- Android 仪器测试另用 `tools/local/instrument.py`。在独立副本先 `build`，再按[设备手册](local-device-qa.md)指定报告并运行 `run`。它只允许专用空白模拟器，避免 `connectedAndroidTest` 自动触及日用手机。按本轮源码发现的用例逐项核对执行记录。
- Release 编译成功仅说明构建及相应检查通过。使用固定签名、两跳安装、原账号登录连续性和线上回读仍需各自的证据。公开版与待发布源码、主候选与高一版后继要分开记录。

## 交接和恢复

本机交接记录与验收汇总保存在安装根下的 `handover-*/`。查最新 `RESUME.md` 和验收报告，交叉检查实际目录。追溯 Release 2 时，按 `c5d8ed4e` 和主包 SHA-256 找到 `公开发布验收报告.md`。较早的草稿验收报告仅记录正式发布前的状态。将本次目标、已完成与未完成项、证据位置、异常、实际版本和下一步写入私有记录。不要把临时草稿、历史任务状态或已过期的授权当成新任务指令。

维护工具更新后，核对本机 `RikkaHub.cmd` 始终指向预期的 `verify.py`。Linux 的 `~/.local/bin/rh` 是指向已验证版本的链接，Windows 工作区的改动不会自动同步。用 `readlink -f ~/.local/bin/rh` 核对，按验收目录的 `helpers.sha256` 检查工具集。新版本另存目录，保留相对路径、LF 行尾及入口执行权限。先检查新入口，再切换属于本项目的链接，随后重跑验证。保留上一版用于回退。

若需要恢复辅助工具，先保存当前版本，核对旧备份 SHA 后只恢复指定脚本。保留原始报告和签名工作流。不要通过注销发行版、清空缓存、移除凭据、关闭系统功能、硬重置 Git 或重装手机应用来解决单次故障。签名备份与仓库访问恢复的责任分工见[个人发布约定](personal-release.md)。
