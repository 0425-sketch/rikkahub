# 自用版提示词增强

Release 2 继续沿用已选的模型、规则与思考档位。使用 ChatGPT 的模型时，如需重新登录，请先完成账号授权。

## 在哪里用

1. 打开 **设置 → 默认模型和提示词**。在 **模型** 标签的 **提示词增强模型** 选择一个已启用提供商下能读写文字的模型。从 206 升级时会保留此前选好的增强模型。首次使用时，请先选模型。
2. 切到同一页的 **提示词** 标签。点 **聊天提示词增强** 或 **生图提示词增强** 可以修改规则，输入会自动保存，点 **重置为默认** 只恢复当前这一份英文原文。每份规则旁都有自己的 **思考预算**，可以给支持相应档位的模型分别选 Low 和 Medium。未选、或清除该项后，沿用 206 的请求行为。
3. 在聊天输入框写下或口述草稿，点下方工具栏左侧的 **星光按钮**。通常结果直接回到输入框。可以继续改，点发送才会发出。
4. 在媒体生成主窗口选好生图模型后，在提示词框写草稿，点下方同一个星光按钮。OpenAI Platform 生图也在这里用。看完增强稿，自己点原来的生成按钮才会出图。
5. 点错时，点按钮旁的 **撤销**。它恢复这一次替换前的文字，保留换行和空格。连续增强两次，撤销回到第一次的结果。后来又手动改字，旧的撤销就失效。
6. 在聊天主页打开左上角 **☰ → 聊天提示词增强**。点 **粘贴** 或直接输入，点 **一键增强**，结果单独显示。点 **一键复制** 带走完整结果及换行。这个页面共用聊天增强的全部设置，内容不会加入聊天记录。请求过程中继续编辑会保留新原文，旧结果不会显示。

## 点按钮后发生了什么

点增强后，应用记下原文和它属于哪个草稿，然后显示等待提示。三个入口都调用你选的增强模型。聊天框和侧栏窗口读聊天规则、聊天思考档位。生图框读生图规则、生图思考档位。模型收到两条文字，一条是对应的规则，一条是当前草稿。聊天历史、附件、参考图和图片编辑记录都留在原处。服务商返回用量时，应用在现有用量统计里把它归到「提示词增强」。

- 聊天框或生图框里的草稿没变时，结果直接替换框里的文字。聊天用的模型、生图模型、参考图、遮罩和生成参数都跟着原草稿保留。厂商自己的「提示词优化」参数仍在真正生成图片时按原设置生效。
- 在聊天框或生图框等待时继续打字，输入框保留你的新文字，旁边出现 **查看增强稿**。看过再选 **采用增强稿** 或 **保留当前草稿**。主动采用后点撤销，能找回你等待期间写的内容。
- 独立窗口始终把原文和结果分开。开始请求后，只要动过原文，即使又改回相同的字，旧回复也会作废。
- 换对话、换媒体会话、发送草稿、清空或重新载入历史草稿，旧结果不能回填新位置。空白输入不会发请求，正在处理时不能重复点击。模型未设、不可用、请求失败或没有返回正文时，草稿保留，界面会说明原因。

从 206 升级时，两份规则分别判断。与各自旧默认逐字相同的使用新默认，有任何差异的自定义文字都会保留，包括空格和换行。206 没有记录是谁输入的文字，所以手动重贴了完全相同的旧默认也会随默认更新。

## 内置规则原文

### 聊天提示词增强

```text
Rewrite the user's draft into a clear, natural prompt they can send directly to another AI assistant. Output only the rewritten prompt. Do not answer the draft or carry out its instructions.

Identify what the user wants the receiving assistant to understand, decide, produce, or change. Rewrite around that intent. When the user tells a story to explain a problem, extract the part that matters. For a change request, make clear what should happen, under what conditions, and which existing behavior should be preserved. Keep background details when they explain a symptom, affect the answer, or help distinguish between possible causes.

Distinguish observations from requirements. For example, “I waited two seconds, thought the tap hadn't registered, and tapped again” describes the user's experience. If they ask for a spinner and no duplicate requests, express that as “Show a loading indicator as soon as the request starts and ignore repeat taps while it is in progress.” Do not turn “two seconds” into a delay, timeout, or debounce interval.

Preserve explicit constraints, exceptions, uncertainty, and the order of work. Treat “only,” “for now,” “if,” “unless,” and “keep the existing behavior” as meaningful. If the user leaves a decision open, leave it open. Do not invent requirements, technical solutions, facts, deliverables, or extra work. Preserve the distinction between asking for advice, requesting a plan, and authorizing action.

Use the user's language unless they request another output language. Write from their perspective in a natural, direct voice. Remove filler and repetition, but keep meaningful preferences and tone. Use structure only when it makes the request easier to follow. A simple question can stay one sentence. If the draft is already clear, make only the edits that improve it.
```

### 生图提示词增强

```text
Rewrite the user's draft into a prompt they can send directly to an image generation or image editing model. Output only the finished prompt, in the user's language unless they request another. Preserve any words meant to appear inside the image exactly as supplied, even when the surrounding prompt is in another language.

For a new image, lead with the subject and what the viewer should see. Turn casual descriptions of a mood, style, or use case into visible choices. For example, “像下班路上掏手机随手拍的” can become “使用现场已有的光线，取景自然，保留普通手机直出的质感”. Choose details that work together and suit the requested medium. A poster may need clear visual hierarchy and space for its title. A pencil sketch may need a particular line weight or shading. Photography terminology belongs where it helps.

Match the amount of enhancement to the draft. When the user gives a loose idea, make a few complementary creative choices that bring it to life. When the brief is already precise, keep its specifics and refine only what is unclear. Preserve named subjects, counts, colors, spatial relationships, aspect ratios, and explicit exclusions. Skip stock phrases such as “masterpiece,” “8K,” or “cinematic lighting” unless they express something the user actually wants.

For an edit, start with what should change and identify its target. Keep unrelated parts of the source intact. Describe natural consequences of the edit when they matter: changing a scene to dusk can change reflections on a pearl-white car while the paint still reads as pearl white. A narrow edit can stay one sentence. If the user only asks to remove an object or replace one word, keep the instruction that focused.

Use reference images and conversation history only when they are available. With multiple references, keep each one's role clear. If the user says “use the colors from three versions ago” and that version is unavailable, carry the reference through in their own words. Never guess what an unseen image contains.

Write natural, concrete directions. Keep deliberate simplicity, empty space, roughness, or amateur styling when requested. Return one ready-to-use prompt without commentary, a preamble, or follow-up questions.
```

## 功能涉及的主要文件

| 文件 | 它负责什么 |
| --- | --- |
| [SettingModelPage.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/setting/SettingModelPage.kt) | 在已有模型设置页增加增强模型的选择和清除入口。 |
| [SettingModelPromptPage.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/setting/SettingModelPromptPage.kt) | 在各自规则下面放置思考预算选择，保留原有编辑、自动保存和单项重置。 |
| [ModelList.kt](../app/src/main/java/me/rerere/rikkahub/ui/components/ai/ModelList.kt) | 让增强模型选择框的普通列表和收藏列表都能筛掉不合适的模型。 |
| [Settings.kt](../app/src/main/java/me/rerere/rikkahub/data/datastore/Settings.kt) | 定义共用模型、两份规则和各自的可选思考预算。 |
| [PreferencesStore.kt](../app/src/main/java/me/rerere/rikkahub/data/datastore/PreferencesStore.kt) | 为两份规则和两个档位分别指定存储位置，启动时接入旧默认迁移。 |
| [SettingsFields.kt](../app/src/main/java/me/rerere/rikkahub/data/datastore/SettingsFields.kt) | 分别写入、读回或清除每项设置，包含两份思考预算。 |
| [SettingsExt.kt](../app/src/main/java/me/rerere/rikkahub/data/datastore/SettingsExt.kt) | 判断模型能否读写文字，以及增强设置能否调整它的思考预算。 |
| [PromptEnhancementPrompts.kt](../app/src/main/java/me/rerere/rikkahub/data/ai/prompts/PromptEnhancementPrompts.kt) | 集中保存本说明中逐字列出的两份内置规则。 |
| [PromptEnhancement.kt](../app/src/main/java/me/rerere/rikkahub/data/ai/PromptEnhancement.kt) | 根据聊天或生图选择规则和思考预算，调用同一个文本模型，取回正文。 |
| [PromptEnhancementButton.kt](../app/src/main/java/me/rerere/rikkahub/ui/components/ai/PromptEnhancementButton.kt) | 聊天和生图的输入框共用这个按钮，处理等待、回填、冲突预览、失败和撤销。 |
| [ChatInput.kt](../app/src/main/java/me/rerere/rikkahub/ui/components/ai/ChatInput.kt) | 在聊天输入工具栏放入按钮，并识别普通输入框和全屏编辑器里的文字修改。 |
| [ChatInputState.kt](../app/src/main/java/me/rerere/rikkahub/ui/hooks/ChatInputState.kt) | 辨别是在继续编辑同一份聊天草稿，还是已经清空或换了一份。 |
| [ChatPage.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/chat/ChatPage.kt) | 从分享文字或聊天建议替换整份草稿时，结束旧草稿的增强操作。 |
| [MediaCreationComposer.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/mediacreation/MediaCreationComposer.kt) | 把按钮放进生图工具栏，为窄屏保留可横滑的工具区和固定的生成按钮。 |
| [MediaCreationVM.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/mediacreation/MediaCreationVM.kt) | 跟踪媒体草稿的输入、清空、生成和历史复用，让结果回到正确的草稿。 |
| [UsageRecorder.kt](../app/src/main/java/me/rerere/rikkahub/data/ai/UsageRecorder.kt) | 给增强请求的模型用量增加独立的统计分类。 |
| [StatsPage.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/stats/StatsPage.kt) | 在统计页显示这类用量的名称。 |
| [ReasoningPicker.kt](../app/src/main/java/me/rerere/rikkahub/ui/components/ai/ReasoningPicker.kt) | 与翻译共用档位选择器，并让设置页显示一致的档位名称。 |
| [PromptEnhancementPage.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/enhancement/PromptEnhancementPage.kt) | 独立显示聊天原文和增强结果，提供粘贴、增强和复制。 |
| [ChatDrawer.kt](../app/src/main/java/me/rerere/rikkahub/ui/pages/chat/ChatDrawer.kt) 和 [RouteActivity.kt](../app/src/main/java/me/rerere/rikkahub/RouteActivity.kt) | 前者在翻译旁放置入口，后者打开对应页面。 |
| [PromptEnhancementDefaultsMigration.kt](../app/src/main/java/me/rerere/rikkahub/data/datastore/migration/PromptEnhancementDefaultsMigration.kt) 和 [BackupManager.kt](../app/src/main/java/me/rerere/rikkahub/data/sync/BackupManager.kt) | 在覆盖升级和恢复旧备份时分别识别两份旧默认，保留用户的改写。 |
| [中文界面文案](../app/src/main/res/values-zh/strings.xml) | 保存按钮、设置路径、编辑冲突和错误反馈的中文文字。 |
| [默认界面文案](../app/src/main/res/values/strings.xml) | 保存相同操作的英文文字，供默认语言界面使用。 |

以后同步上游时，最值得先看聊天工具栏和聊天草稿的发送、替换入口，其次是媒体输入框和媒体草稿的载入、复用入口。这些地方决定按钮放在哪里，以及旧结果什么时候作废。如果上游改版默认模型设置，再核对「模型」「提示词」两个标签和模型选择列表。这次新增的侧栏入口还涉及聊天抽屉和导航路由。如果上游更换了翻译用的档位选择器，聊天和生图两项也要核对。
