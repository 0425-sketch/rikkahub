# 个人正式版的设备验收与受控回放

[Release 2 的线上验收](release-2.md#线上覆盖升级验收)已经完成。发布前在受控源验证 210 → 211 → 212，发布后另取空白副本，从公开 210 经 GitHub 更新至 211。下一次请重新核实当时的公开基准，保留一份尚未升级的环境用于发布后复验。

## 先分清三组证据

| 验证 | 能确认 | 必须另验 |
| --- | --- | --- |
| 公开包或获准草稿的本地检查 | 原始字节、固定签名、版本、构建及双恢复证据是否一致 | 最新公开状态、实际安装与数据连续性 |
| `tools/local/replay.py` | 用真实发布清单或草稿的受控本地数据，调用本仓库的 `PersonalReleaseFeed.latest` 和 `saveVerifiedBytes`。检查选择、拒绝、损坏与重试 | 已安装客户端的 HTTPS 请求、侧栏提示、安装器、用户取消、升级数据 |
| `tools/local/device.py` | 在空白 Android 11 模拟器副本安装已核对的原包、冷启动、合成资料导入、回环模型、应用备份和同版覆盖对照。按实际通过的步骤计 | 硬件 ARM64 真机、登录与令牌续期、真实模型、两跳升级、发布后公开源安装 |

上述工具分别提供局部证据。Release 2 另在隔离模拟器中运行完整的应用内升级测试。临时测试服务、界面脚本与合成资料留在本机。重做时先复核当次授权、版本、界面和预期数据，不能从回放结果推断系统安装成功。

历史依据可通过 `git show dff0338d:tools/qa-overlay/device.py` 和 `git show c6ddd141:tools/qa-device/ui.py` 查阅。当前工具复用历史的流式样本、可访问性定位和数据核对思路。测试入口接收本轮版本与文件参数，严禁直接运行旧脚本去下载旧包、恢复旧草稿或操作默认 adb 设备。

## 文件与身份

1. 从实际 GitHub Release、独立附件摘要和公开的 `docs/chatgpt-personal-signing.json` 核对本轮包。不要用待测文件自己的摘要作为唯一预期。必须是 `me.rerere.rikkahub.personal`、固定证书、单签名、非调试且仅 ARM64。保留原文件。元数据与 APK 的受控目录位于源码树外。草稿只允许获授权的协作者访问，勿把本机证据或临时文件上传仓库。
2. 公开版本的元数据目录放原始 `build-provenance.json`、`signing-restoration-verification.json`、`<正式文件名>.sha256`、发布正文 `release-notes.txt` 和精简的 `release.json`。最后一项保留真实 `tag_name`、`target_commitish`、`draft`、`prerelease`、`published_at`、`body`，以及每个附件的 `name`、`state`、`size`、`digest`、`browser_download_url`。来源应是指定发布的公开 API，既不要带登录凭据，也不要保存临时跳转链接。
3. 私有候选在授权 `stage` 且整个作业通过后，从同一次运行同一尝试的草稿取得原始证明、校验和、发布说明、`primary.apk`、`backup.apk`、`next-candidate.apk`、两份恢复回执和运行时报告。核对仓库、默认分支、完整提交、作业结论、两台运行器、草稿标签、来源及各附件大小和独立摘要。仅把主包摘要记为可提交的 `tested_sha256`。备用恢复包可以有不同构建摘要。后继只用于下一跳，必须严格高一版。验收时保留原始草稿文件，勿原地改写。

候选模式还要从已授权的 GitHub API 取得两份精简记录，按 UTF-8 保存于同一元数据目录。保持原字段类型。取错运行尝试、摘要缺失、附带多余文件或工作流结构变动时，先查明原因。

| 文件 | 来源和必需字段 |
| --- | --- |
| `stage-run.json` | 目标仓库的 `actions/runs/<run>/attempts/<attempt>`。保留 `repository.full_name`、`id`、`run_attempt`、`head_sha`、`head_branch`、`event`、`path`、`status`、`conclusion`。|
| `draft.json` | 目标仓库的 `releases/<草稿 ID>`。保留 `draft`、`tag_name`、`target_commitish` 及 `assets` 内每个附件的 `name`、`size`、`state`、`digest`。工作流当前产生 11 个附件，使用 API 给出的独立摘要。|

在项目根的 PowerShell 中先设置实际路径和预期值。下面示例从手动指定的证据文件读取版本等公开字段，`$expectedHash` 仍须取自独立核对过的附件摘要。`$meta`、`$qa`、`$apk`、`$testRepo`、`$sourceSha`、`$run`、`$attempt` 均由当次验收提供，避免写死为某一次运行。

私有候选的两份记录可以在获准访问该次草稿后按下列方式提取。`$draftId` 是准确核对过的草稿数字 ID。只保存所需字段。两个输出文件必须是新文件。读取失败时不要将空结果继续交给验证器。

```powershell
$api = 'repos/0425-sketch/rikkahub'
$runInfo = gh api --hostname github.com "$api/actions/runs/$run/attempts/$attempt" --jq '{repository:{full_name:.repository.full_name},id,run_attempt,head_sha,head_branch,event,path,status,conclusion}'
if ($LASTEXITCODE -ne 0 -or !$runInfo) { throw '无法读取候选运行' }
$draftInfo = gh api --hostname github.com "$api/releases/$draftId" --jq '{draft,tag_name,target_commitish,assets:[.assets[]|{name,size,state,digest}]}'
if ($LASTEXITCODE -ne 0 -or !$draftInfo) { throw '无法读取候选草稿' }
$runInfo | Out-File -LiteralPath (Join-Path $meta 'stage-run.json') -NoClobber -Encoding utf8
$draftInfo | Out-File -LiteralPath (Join-Path $meta 'draft.json') -NoClobber -Encoding utf8
```

公开版本不需要上述两份记录。完成本轮元数据与附件准备后，在独立测试副本上回放。

```powershell
$setup = Join-Path $env:USERPROFILE 'AppData\Local\RikkaHubSetup'
$py = Join-Path $setup 'ci-python\Scripts\python.exe'
$proof = Get-Content -LiteralPath (Join-Path $meta 'build-provenance.json') -Raw | ConvertFrom-Json
$identity = @('--apk', $apk, '--sha256', $expectedHash, '--code', $proof.version_code, '--version', $proof.version_name)
& $py -X utf8 -B tools/local/verify.py verify-public @identity
& $py -X utf8 -B tools/local/test_local.py
& $py -X utf8 -B tools/local/replay.py --mode public --repo $testRepo --metadata $meta --apk $apk --sha256 $expectedHash --commit $sourceSha --run $run --attempt $attempt
```

`replay.py` 仅为当前 Gradle 命令载入 `replay.init.gradle` 和独立 JVM 测试源码，不改变正常 CI 测试集合。先按[维护手册](local-maintenance.md)准备独立源码副本和离线依赖。公开模式用低一版的数字边界触发检查，随后验证同版和更低版本不会提示。没有安装历史 Debug 包。候选回放改用 `--mode stage --installed <当前公开版本码>`，指定 `primary.apk` 及本轮精确提交的副本。后继清单只在报告目录生成，标记 `qa_only`。受控回放将 URL 映射为本地清单和证明，不联网代理请求、不改变证书信任或系统域名解析。报告中的 `device_acceptance` 保持为 false。

## 专用模拟器

在设备操作前告知用户。只使用项目专用、空白、无私人账号的 `RH_Release_API30`，镜像为 Google APIs Android 30 x86_64，必须实际报告 ARM64 转译。`$qa` 是安装根下本机的 `android-control` 目录，包含 `avd` 子目录和本次公开 APK。先确认该目录和该模拟器的归属，避免自动选择手机。

```powershell
& $py -B -X utf8 tools/local/device.py smoke --home $qa @identity
& $py -B -X utf8 tools/local/device.py recovery --home $qa @identity
```

- 专用 ADB 使用 5098，模拟器控制与传输端口为 5584、5585。预检拒绝端口占用、错误设备、错误用户、非空白设备及错误 APK。服务端限制 USB 设备匹配，所有设备命令明确指定 `emulator-5584`。脚本使用临时只读副本，不执行清数据、卸载、root、系统证书写入或手机操作。关闭后不保留此次临时 Android 用户数据。
- `recovery` 包含 `smoke`。脚本在本机启动只绑定回环的合成模型，通过 ADB 转发连接，应用 Web 服务也只对模拟器本机开放。测试期间不要接入真实服务、账号或网络盘。备份 ZIP、图片、昵称和会话均为合成数据。自动界面操作依赖当前英文系统及项目界面，如果选择器或可访问性节点变化，检查失败时保存的专用模拟器前台信息，再修正脚本。禁止在个人设备复用该流程。
- 每次的 `runs/<时间>/steps.json` 按顺序写入已完成步骤。只有出现 `complete`、对应进程成功退出且专用服务已关闭，才能记整轮成功。失败前单步单独记录。合成测试导出的备份只在本次模拟器中使用。正常用户的备份可能含敏感数据，不能作为公开测试材料。

### Android 11 的 ZIP 选择器

若系统选择器列出 ZIP 却无法将文档交给应用，可在告知用户后为 `recovery` 加 `--qa-picker`。这会基于项目历史的 `c6ddd141:tools/qa-device/picker` 构建独立的 `org.rikkahub.qa.document`。助手不请求权限，限定调用包和只读 ZIP 路径，不访问 RikkaHub 私有目录。它使用仅用于本次助手的临时测试密钥，构建后删除该密钥。可以同时提供 `--picker-apk <旧运行目录下的 qa-picker/fixture.apk>` 和独立保存的 `--picker-sha256 <完整摘要>` 来复用已验证的助手，避免重复生成。

脚本只在专用临时虚拟设备中切换系统文档选择器并在导入后恢复。助手仅接收本次合成归档，`run-as` 只用于权限受限的测试助手。系统选择器、助手和手动导入是不同的验收路径，应分别记录。任何一处身份或字节核验失败都应停止。绝不能将助手装到日用设备或当成产品附件。

### 扩展验收

`recovery` 可加 `--checks stats reject enhance safe`。各选项按脚本固定顺序执行，任何一步失败都会保留已完成步骤并退出。只在获准的测试模拟器上用这些选项。特别是 `safe`，需事先告知会在隔离设备故意触发应用测试崩溃。

- 基础流程在新建的合成会话内生成四轮流式对话，保存原始、冷启动及恢复后的消息内容和用量。按相同文件编号和相对路径分别读回图片原始字节。普通冷启动要求摘要完全相同。导入会规范化文件目录，只允许首条消息测试图片的 `/data/user/0/` 和 `/data/data/` 两个前缀等价，包名、上传子目录、文件名、图片字节、文本和用量都必须一致。
- `stats` 从统计页核对合计、缺报标识、命中率和覆盖数。`reject` 提供设置损坏的 ZIP，核实应用明确拒绝且重启后昵称与会话仍在。
- `safe` 复制应用刚导出的测试 ZIP，仅更换合成昵称。走应用内置的测试崩溃入口，重启至安全模式，接着导入、冷启动并比对数据。不会导致 Windows 重启。
- `enhance` 在聊天和媒体页面输入测试词，只请求回环地址。图片生成接口返回固定 PNG，再次导出后按原始字节核对媒体文件。此项没有验证外部模型的可用性、效果或计费。
- 另可单独使用 `recovery --checks replace`。先通过应用在本机开放的接口创建会话副本、编辑并切换消息分支、移到另一个合成助手。确认两位助手的列表隔离、全文搜索和两份图片可读，冷启动后复核，再用 `adb install -r` 安装**同一字节的公开版本**。检查系统更新时间确实变化、UID、首次安装时间、数据目录、版本和 ABI 保持一致，复查分支与选择、昵称、消息、统计原始记录和图像。只有在已经告知用户会覆盖临时应用后使用。记录中的 `upgrade=false` 不可更改。同版覆盖检查不能证明应用内更新、不同版本间迁移或登录连续性。

### Android 仪器测试

另用一份空白临时副本运行 `githubDebug` 的 `androidTest`。不要让 Gradle 自动选择已连接设备。开发包使用本机调试证书，与个人正式版分开。先在已准备好 Web 静态文件、依赖、调试证书的 Windows 独立源码副本中执行构建。`$testRepo` 指向该副本，`$qa`、`$py` 的含义同上。第二条命令需要事先告知用户。`$buildReport` 必须是第一条命令输出目录中的 `report.json`。

```powershell
& $py -B -X utf8 tools/local/instrument.py --repo $testRepo build --offline
& $py -B -X utf8 tools/local/instrument.py --repo $testRepo run --home $qa --report $buildReport
```

构建只打包，不使用正式签名。执行时校验源码状态、开发签名、包名、目标包、运行器、安装前后字节和预期用例标识。逐项对照 AndroidJUnitRunner 回报，缺失、意外新增、重复、跳过、崩溃或断言失败都不能算全过。当前发现规则覆盖 `app/src/androidTest/java` 内每文件单一 Kotlin 测试类及 `@Test fun`；将来出现其他语言、参数化用例或新源集时同步审查发现规则。查看 `android-control/instrumentation/<时间>/` 内的 `steps.json`、`summary.json` 与 `instrumentation.log`。这是 x86_64 Debug 的 Android 证据，另行核对 ARM64 Release 原包。

## 公开源覆盖复验

1. 在独立空白副本安装刚被替代的公开原包。核验原包身份，准备合成资料，记录升级前的安装状态和应用导出。若更新卡片遮挡测试入口，临时关闭当前卡片，完成资料准备后再冷启动，保持更新检查启用。
2. 使用公开网络，排除受控源、域名映射、测试证书、代理和更新服务端口转发。由旧版侧栏发现已发布的新版本，核对标题、版本和 APK 文件名。点击下载，按需允许此来源安装，确认系统覆盖。升级阶段禁止用 ADB 安装目标包、卸载、清数据或重新导入备份。
3. 核对已安装 APK 摘要与公开主包一致。版本码与最后更新时间应更新，UID、首次安装时间、目录和 ABI 应保持不变。冷启动后复查实际检索、助手隔离、消息分支选择、记忆、媒体可读性与设置。以合成标识核验迁移，只留比对结果，真实登录连续性另计。
4. 在本机比对升级前后导出的数据库、设置与文件。按表核对完整性、外键和原有列的逐行值，全文索引另查记录和 Android 检索结果。逐个比较附件内容，区分旧字段保留、新增预设和设置映射。数据库结构和备份时间会改变，整份 ZIP 的摘要不能代表数据是否保留。空表标明覆盖范围，按需用带数据的历史样本补测。

## 下一次实际交付的验收单

复制下列清单到本机受控目录，逐项填入证据、时间、操作者、结果和遗留项。无对应证据标记为未测。检查失败先保全现场、定位原因，修复或换包必须重新检查受影响的步骤。

- [ ] 记录授权范围、仓库、默认分支、源码 HEAD、版本号和名称、当时最新公开基准、Wrapper 与依赖、回归报告、公开证书及当前主包独立 SHA-256。
- [ ] 核对 `stage_run`、`stage_attempt`、`qa-personal-<run>-<attempt>`、完整提交、两个独立恢复作业、主包、备份校验包、后继和证明清单。固定签名只由现有 Actions 恢复。确认候选清单、拒绝和重试测试通过。
- [ ] 在单独的长期验收会话内，保持同一隔离设备和 Android 用户。先安装当前公开版，建立可辨认的合成聊天、图片、搜索、助手隔离、记忆、设置、昵称和统计基线。记录 UID、首次安装时间、数据目录、包名、版本与文件摘要。上述一次性烟雾测试关闭后会丢弃状态，不能用两次独立运行代替原地升级。
- [ ] 第一跳由未改动的已签客户端在获准的隔离更新源中发现主候选。检查侧栏、详情、版本、取消、重试、缓存、来源授权、下载校验和系统原地更新，保留实际来源与主包摘要。私有草稿不会自动被公开更新器发现。若只有 JVM 回放或 ADB 覆盖，应用内这一项仍未通过。
- [ ] 第二跳由主候选发现并原地升级至非公开后继。逐跳复核同一用户、UID、首次安装时间、目录、消息树和图片字节、搜索、助手、记忆、配置、统计与冷启动。复核文件分享、文档授权、本地安装标识和 Android Keystore 连续性。生产包不能读取的私有状态按证据边界标记，勿导出真实数据库或令牌。后继绝不能作为正式交付物。
- [ ] 负面路径覆盖错误来源、元数据、证书、调试包、包名、字节数、摘要、同版和降级，核对升级未发生、旧数据可用。网络中断、取消、重试和错误备份应可恢复。验证 Room 当前版本的迁移、旧备份、正常与安全模式、暂存恢复和中断恢复。备份去除 ChatGPT 凭据后的重登和原地升级后的账号状态分别记录。Release 2 允许通过上游 SIWC 重新登录。
- [ ] 模拟流式和图片行为与真实服务分别验收。三次已知输入 120、输出 20、缓存 30，另一次仅报告输入 77。输入共 437，输出至少 60、缓存至少 90。缓存命中率只计算三次完整样本，为 90 / 360 = 25%。以上为 Release 1 统计界面预期。Release 2 沿用上游界面，按全部输入计算 90 / 437，显示 20.6%。另查表中旧样本的缺报标记和明确零值。真实账号、计费、相机和通知等另按授权核实。
- [ ] 独立发布授权后，在同一提交使用原始运行号、尝试次数与**验收过的主包**摘要执行 `publish`。复核 Latest 的四份公开附件、真实签名及摘要。另用未提前升级的公开基准，按[公开源覆盖复验](#公开源覆盖复验)检查发现、下载、更新、数据保留及已最新状态。记录作业整体结论、失败步骤及单独补验结果。详见[发布约定](personal-release.md)。
