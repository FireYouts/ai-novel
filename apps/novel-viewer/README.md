# 小说工作区查看器

从项目的 `output/novel-viewer/` 双击 `小说工作区查看器.exe`。它会沿程序所在目录向上定位项目。移动 exe 后，可以用「切换工作区」选择项目根，也可将该目录作为启动参数。发布包是适用于 Windows x64 的自包含单文件。

首页汇总已发现的作品、工作流、任务和资料。工作流页显示步骤、依赖和任务。任务页先列主要产物，可从任务产物继续打开完整输出目录，再查看关联作品、步骤状态和备注。点击文件可预览 Markdown、常用文本、数据文件、HTML 页面和 Windows 支持的图片。HTML 使用 WebView2 在查看器内实际渲染，外部网络资源与跳转会被阻止；缺少 WebView2 Runtime 时可改用系统应用打开。识别为标准漫剧剧本的文档会按场次和原有行序排版，区分动作、对白和音效。PDF、Office 文档等可用系统关联程序打开。使用 `Ctrl+F` 搜索目录中的登记条目，`F5` 刷新，`Alt+←` 返回。

## 自动发现

| 内容 | 位置 |
| --- | --- |
| 工作流 | `scenarios/<scene>/workflow.json` |
| 任务 | `任务/<scene>/<task>/task.json`，兼容英文 `tasks/` 和场景目录内的 `tasks/` 或旧 `task/` |
| 作品 | `.ai-novel/works/` 登记，或带原生标记的 `长篇/`、`短篇/`、已有书目录 |
| 资料 | `拆文库/`、`扫榜/`、`assets/`、`.ai-novel/characters/` 等 |
| 文档 | 根目录说明和 `docs/` |

工作流清单可包含 `id`、`title`、`description`、`work_binding` 和 `steps`。`work_binding` 可为 `required`、`optional` 或 `none`。每步通过 `id` 与任务的 `steps` 对接，可声明 `dependencies` 与 `output`。任务可包含 `id`、`title`、`work_id`、`status`、`updated_at` 和按步骤 ID 保存的状态。如果任务绑定了历史清单，在 `workflow_manifest` 中保存相对清单路径。任务根里的简报、输入、草稿、成果、交付和修订均可浏览；必需关联但缺少 `work_id`，或关联无法解析时，任务页会显示原因。

例：在 `scenarios/manju/workflow.json` 登记步骤 `outline`，在 `任务/manju/试播版/task.json` 的 `steps.outline` 记录 `status` 与 `output`，再把产物放到对应结果目录。打开的查看器会自动发现清单、任务和步骤变化，无需调整导航代码。

查看器以只读方式读取项目。状态和进度依据已保存记录显示，业务验收由原工作流完成。

## 重新打包

在项目根使用 Windows 上的 .NET 10 SDK。

```powershell
dotnet publish apps/novel-viewer/NovelViewer.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true -p:DebugType=none -o output/novel-viewer
```
