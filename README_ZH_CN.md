<div align="center">
  <img src="docs/icon.png" alt="App 图标" width="100" />
  <h1>RikkaHub Personal</h1>

一个原生Android LLM 聊天客户端，支持切换不同的供应商进行聊天 🤖💬

[English](README.md) | [繁體中文](README_ZH_TW.md) | 简体中文

</div>

<div align="center">
  <img src="docs/img/poster.png" alt="RikkaHub" width="800" />
</div>

## 自用版更新

此自用版基于 [RikkaHub 3.5.0](https://github.com/rikkahub/rikkahub/tree/3.5.0)，使用上游 ChatGPT 登录流程。额外保留 [OpenAI Platform 图像生成与编辑](mediagen/README.md)和[提示词增强](docs/prompt-enhancement.md)。

[GitHub Releases](https://github.com/0425-sketch/rikkahub/releases/latest) · [Release 2](docs/release-2.md)

在已安装的自用版中检查更新，或下载固定签名的 ARM64 APK 并选择更新。保留原安装和应用数据。ChatGPT 可能需要重新登录。

## ✨ 功能特色

- 🎨 现代化安卓APP设计（Material 3 Expressive / 预测性返回）
- 📦 工作区：基于 proot 的 Linux 智能体环境
- 📱 Phone Use：让 AI 操控手机
- 🎬 媒体生成（图片、视频）
- 🔄 多种类型的供应商支持，自定义 API / URL / 模型（目前支持 OpenAI、Google、Anthropic）
- 🖥️ Web多端访问支持
- 🛠️ MCP 与 Skills 支持
- 📝 Markdown 渲染（支持代码高亮、数学公式、表格、Mermaid）
- 🔍 搜索功能（Exa、Tavily、Zhipu、LinkUp、Brave、Perplexity、..）
- 🧩 Prompt 变量（模型名称、时间等）
- 🤳 二维码导出和导入提供商
- 🤖 智能体自定义
- 🧠 基于文件的记忆
- 📝 AI翻译
- 🌐 自定义HTTP请求头和请求体
- 💌 SillyTavern 角色卡导入

## ✨ 开发

本项目使用[Android Studio](https://developer.android.com/studio)开发。

技术栈文档:

- [Kotlin](https://kotlinlang.org/) (开发语言)
- [Koin](https://insert-koin.io/) (依赖注入)
- [Jetpack Compose](https://developer.android.com/jetpack/compose) (UI 框架)
- [DataStore](https://developer.android.com/topic/libraries/architecture/datastore?hl=zh-cn#preferences-datastore) (
  偏好数据存储)
- [Room](https://developer.android.com/training/data-storage/room) (数据库)
- [Coil](https://coil-kt.github.io/coil/) (图片加载)
- [Material 3 Expressive](https://m3.material.io/) (UI 设计)
- [Navigation 3](https://developer.android.com/guide/navigation/navigation-3) (导航)
- [Okhttp](https://square.github.io/okhttp/) (HTTP 客户端)
- [kotlinx.serialization](https://github.com/Kotlin/kotlinx.serialization) (Json序列化)

[自用版构建与验证](docs/local-maintenance.md) · [ARM64 APK](docs/personal-release.md)

## 📄 许可证

本项目基于 [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0) 开源。
