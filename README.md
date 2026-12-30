<div align="center">
  <img src="docs/icon.png" alt="App Icon" width="100" />
  <h1>RikkaHub Personal</h1>

A native Android LLM chat client that supports switching between different providers for
conversations 🤖💬

[简体中文](README_ZH_CN.md) | [繁體中文](README_ZH_TW.md) | English
</div>

<div align="center">
  <img src="docs/img/poster.png" alt="RikkaHub" width="800" />
</div>

## Personal updates

This personal fork of [RikkaHub 3.5.0](https://github.com/rikkahub/rikkahub/tree/3.5.0) keeps the upstream ChatGPT sign-in flow and adds [OpenAI Platform image creation and editing](mediagen/README.md) and [prompt enhancement](docs/prompt-enhancement.md).

[GitHub Releases](https://github.com/0425-sketch/rikkahub/releases/latest) · [Release 2](docs/release-2.md)

Install the fixed-signature ARM64 APK over the existing personal installation. Keep the app and its data in place. ChatGPT may ask you to sign in again.

## ✨ Features

- 🎨 Material 3 Expressive design
- 📦 Workspace: a proot-based Linux agent environment
- 📱 Phone Use: let the AI operate your phone
- 🎬 Media generation (image and video)
- 🔄 Multiple AI Provider Support: custom API / URL / models (all OpenAI, Google, Anthropic compatible api)
- 🖥️ Web access for multi-platform use
- 🛠️ MCP and Skills support
- 📝 Markdown Rendering (with code highlighting, Latex formulas, tables, Mermaid)
- 🔍 Search capabilities (Exa, Tavily, Zhipu, LinkUp, Brave, Perplexity, etc.)
- 🧩 Prompt variables (model name, time, etc.)
- 🤳 QR code export and import for providers
- 🤖 Agent customization
- 🧠 File-based memory
- 📝 AI Translation
- 🌐 Custom HTTP request headers and request bodies
- 💌 Silly Tavern character card import

## ✨ Development

This project is developed using [Android Studio](https://developer.android.com/studio).

Technology stack documentation:

- [Kotlin](https://kotlinlang.org/) (Development language)
- [Koin](https://insert-koin.io/) (Dependency Injection)
- [Jetpack Compose](https://developer.android.com/jetpack/compose) (UI framework)
- [DataStore](https://developer.android.com/topic/libraries/architecture/datastore) (Preference data
  storage)
- [Room](https://developer.android.com/training/data-storage/room) (Database)
- [Coil](https://coil-kt.github.io/coil/) (Image loading)
- [Material 3 Expressive](https://m3.material.io/) (UI design)
- [Navigation 3](https://developer.android.com/guide/navigation/navigation-3) (Navigation)
- [Okhttp](https://square.github.io/okhttp/) (HTTP client)
- [kotlinx.serialization](https://github.com/Kotlin/kotlinx.serialization) (JSON serialization)

[Personal build and verification](docs/local-maintenance.md) · [ARM64 APK](docs/personal-release.md)

## 📄 License

This project is licensed under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0).
