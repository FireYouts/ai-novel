using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace NovelViewer;

public sealed record WorkspaceSnapshot(
    string Root,
    IReadOnlyList<ScenarioEntry> Scenarios,
    IReadOnlyList<WorkEntry> Works,
    IReadOnlyList<AssetEntry> Library,
    IReadOnlyList<AssetEntry> Documents,
    IReadOnlyList<string> Warnings);

public sealed record ScenarioEntry(
    string Id,
    string Title,
    string? Description,
    string? ManifestPath,
    IReadOnlyList<StepDefinition> Steps,
    IReadOnlyList<TaskEntry> Tasks);

public sealed record StepDefinition(
    string Id, string Title, IReadOnlyList<string> Dependencies, string? Output);

public sealed record TaskEntry(
    string Id,
    string Title,
    string ScenarioId,
    string? WorkId,
    string Path,
    string? ManifestPath,
    string Status,
    string? UpdatedAt,
    IReadOnlyList<TaskStep> Steps)
{
    public string? WorkflowManifestPath { get; init; }
    public IReadOnlyList<StepDefinition> WorkflowSteps { get; init; } = [];
    public string WorkBinding { get; init; } = "optional";
}

public sealed record TaskStep(string Id, string Status, string? Output)
{
    public string? Note { get; init; }
}

public sealed record WorkEntry(string Id, string Title, string Kind, string Path);

public sealed record AssetEntry(string Title, string Path, string Kind);

public static class WorkspaceCatalog
{
    private static readonly StringComparer Paths = StringComparer.OrdinalIgnoreCase;
    private static readonly StringComparer Titles = StringComparer.Create(
        CultureInfo.GetCultureInfo("zh-CN"), ignoreCase: true);
    private static readonly JsonDocumentOptions JsonOptions = new()
    {
        AllowTrailingCommas = true,
        CommentHandling = JsonCommentHandling.Skip,
        MaxDepth = 64
    };

    private const long MaximumManifestLength = 8 * 1024 * 1024;

    public static WorkspaceSnapshot Load(string root) => new Scanner(Path.GetFullPath(root)).Load();

    private sealed record Workflow(
        string Id,
        string Title,
        string? Description,
        string Path,
        IReadOnlyList<StepDefinition> Steps)
    {
        public string? WorkBinding { get; init; }
    }

    private sealed class Scene(string id, string folderName, string directory, Workflow? workflow)
    {
        public string Id { get; } = id;
        public string FolderName { get; } = folderName;
        public string Directory { get; } = directory;
        public Workflow? Workflow { get; } = workflow;
        public HashSet<string> TaskFolders { get; } = new(Paths);
    }

    private sealed class Scanner(string root)
    {
        private readonly List<string> warnings = [];

        public WorkspaceSnapshot Load()
        {
            if (!Directory.Exists(root))
                return new(root, [], [], [], [], ["工作区目录不存在或无法读取。"]);

            if (!HasAttributes(root, FileAttributes.Directory))
                return new(root, [], [], [], [], ["工作区目录为重解析点，无法读取。"]);

            return new(root, ReadScenarios(), ReadWorks(), ReadLibrary(), ReadDocuments(), warnings.ToArray());
        }

        private ScenarioEntry[] ReadScenarios()
        {
            var scenes = new List<Scene>();
            var byFolder = new Dictionary<string, Scene>(Paths);
            var byId = new Dictionary<string, Scene>(Paths);

            foreach (var directory in Children(Path.Combine(root, "scenarios"), directories: true))
            {
                var name = Path.GetFileName(directory);
                var workflow = ReadWorkflow(Path.Combine(directory, "workflow.json"), name);
                var id = workflow?.Id ?? name;
                if (byId.ContainsKey(id))
                {
                    Warn(directory, $"工作流 ID 重复（{id}），本目录使用独立标识。");
                    id = name;
                    for (var suffix = 2; byId.ContainsKey(id); suffix++)
                        id = $"{name}-{suffix}";
                }

                var scene = new Scene(id, name, directory, workflow);
                scenes.Add(scene);
                byFolder.Add(name, scene);
                byId.TryAdd(id, scene);
                AddTaskFolders(scene, Path.Combine(directory, "tasks"));
                AddTaskFolders(scene, Path.Combine(directory, "task"));
            }

            foreach (var centralName in new[] { "任务", "tasks" })
            {
                foreach (var group in Children(Path.Combine(root, centralName), directories: true))
                {
                    var name = Path.GetFileName(group);
                    if (!byFolder.TryGetValue(name, out var scene) && !byId.TryGetValue(name, out scene))
                    {
                        scene = new Scene(name, name, Path.Combine(root, "scenarios", name), null);
                        scenes.Add(scene);
                        byFolder.Add(name, scene);
                        byId.TryAdd(name, scene);
                    }

                    AddTaskFolders(scene, group);
                }
            }

            return scenes.Select(scene =>
            {
                var tasks = scene.TaskFolders.Order(Paths).Select(path => ReadTask(scene, path))
                    .OrderByDescending(task => ToDate(task.UpdatedAt))
                    .ThenBy(task => task.Title, Titles)
                    .ThenBy(task => task.Path, Paths)
                    .ToArray();

                foreach (var duplicate in tasks.GroupBy(task => task.Id, Paths).Where(group => group.Count() > 1))
                    Warn(scene.Directory, $"任务 ID 重复（{duplicate.Key}），各目录分别保留。");

                return new ScenarioEntry(scene.Id, scene.Workflow?.Title ?? scene.FolderName,
                    scene.Workflow?.Description, scene.Workflow?.Path, scene.Workflow?.Steps ?? [], tasks);
            }).OrderByDescending(scene => scene.Tasks.Count)
                .ThenBy(scene => scene.Title, Titles)
                .ThenBy(scene => scene.Id, Paths)
                .ToArray();
        }

        private void AddTaskFolders(Scene scene, string parent)
        {
            foreach (var path in Children(parent, directories: true))
            {
                if (IsFile(Path.Combine(path, "task.json")) || IsFile(Path.Combine(path, "brief.md")))
                    scene.TaskFolders.Add(path);
            }
        }

        private Workflow? ReadWorkflow(string path, string fallbackId)
        {
            using var json = ReadJson(path);
            if (json is null)
                return null;

            var data = json.RootElement;
            var id = Text(data, "id", "scene_id", "scenario_id") ?? fallbackId;
            var title = Text(data, "title", "name") ?? id;
            var workBinding = Text(data, "work_binding", "workBinding")?.ToLowerInvariant();
            if (workBinding is not null && workBinding is not ("required" or "optional" or "none"))
            {
                Warn(path, $"无效的作品关联模式（{workBinding}）。");
                workBinding = null;
            }
            var steps = new List<StepDefinition>();
            var seen = new HashSet<string>(Paths);
            foreach (var (key, entry) in Entries(Property(data, "steps", "stages")))
            {
                var stepId = Text(entry, "id", "step_id", "number") ?? key;
                if (!seen.Add(stepId))
                {
                    Warn(path, $"步骤 ID 重复（{stepId}）。");
                    continue;
                }

                var stepTitle = Text(entry, "title", "name", "label") ?? Text(entry) ?? stepId;
                var dependencies = ReadIds(Property(entry, "requires", "depends_on", "dependsOn", "dependencies"));
                steps.Add(new(stepId, stepTitle, dependencies, Output(entry)));
            }

            return new(id, title, Text(data, "description", "summary"), path, steps.ToArray())
            {
                WorkBinding = workBinding
            };
        }

        private TaskEntry ReadTask(Scene scene, string path)
        {
            var manifest = Path.Combine(path, "task.json");
            var hasManifest = IsFile(manifest);
            using var json = ReadJson(manifest);
            var data = json?.RootElement ?? default;
            var folder = Path.GetFileName(path);
            var workflow = FindTaskWorkflow(scene, path, data);
            var recorded = new Dictionary<string, TaskStep>(Paths);
            var archived = Property(data, "archived")?.ValueKind == JsonValueKind.True;
            var state = Property(data, "state");
            var rawTaskStatus = Text(data, "status", "state") ?? Text(state, "status");
            foreach (var (key, entry) in Entries(Property(data, "steps", "stages", "step_states", "stepStates")
                         ?? Property(state, "steps", "stages")))
            {
                var id = Text(entry, "id", "step_id", "number") ?? key;
                var status = Text(entry, "status", "state") ?? Text(entry);
                var step = new TaskStep(id, Status(status), TaskOutput(path, Output(entry)))
                {
                    Note = Text(entry, "note")
                };
                if (!recorded.TryAdd(id, step))
                    Warn(manifest, $"步骤记录重复（{id}）。");
            }

            var steps = new List<TaskStep>();
            foreach (var definition in workflow?.Steps ?? [])
            {
                recorded.Remove(definition.Id, out var taskStep);
                var output = taskStep?.Output ?? TaskOutput(path, definition.Output);
                steps.Add(new TaskStep(definition.Id, taskStep?.Status ?? "pending", output)
                {
                    Note = taskStep?.Note
                });
            }
            steps.AddRange(recorded.Values);

            var declaredScene = Text(data, "scene_id", "scenario_id", "scene", "scenario");
            if (declaredScene is not null && !Paths.Equals(declaredScene, scene.Id) &&
                !Paths.Equals(declaredScene, scene.FolderName))
                Warn(manifest, $"声明的工作流为 {declaredScene}，任务按所在目录 {scene.Id} 展示。");

            var statusText = archived ? "archived"
                : rawTaskStatus is not null ? Status(rawTaskStatus)
                : json is null ? "unrecorded" : Summarize(steps);

            return new(Text(data, "id", "task_id", "taskId") ?? folder,
                Text(data, "title", "name", "task_name", "product", "label") ?? BriefTitle(path) ?? folder,
                scene.Id, Text(data, "work_id", "workId", "book_id", "bookId")
                    ?? Text(Property(data, "work"), "id", "work_id"),
                path, hasManifest ? manifest : null, statusText,
                Text(data, "updated_at", "updatedAt", "updated", "created_at", "createdAt"),
                steps.ToArray())
            {
                WorkflowManifestPath = workflow?.Path,
                WorkflowSteps = workflow?.Steps ?? [],
                WorkBinding = workflow?.WorkBinding ?? scene.Workflow?.WorkBinding ?? "optional"
            };
        }

        private Workflow? FindTaskWorkflow(Scene scene, string taskPath, JsonElement data)
        {
            var nested = Property(data, "workflow");
            var manifestName = Text(data, "workflow_manifest", "workflowManifest", "manifest_path", "manifest")
                ?? Text(nested, "manifest", "path");
            if (manifestName is null)
                return scene.Workflow;

            var candidatePaths = new[]
            {
                Resolve(scene.Directory, manifestName),
                Resolve(taskPath, manifestName),
                Resolve(root, manifestName)
            };
            var resolved = candidatePaths.FirstOrDefault(path => path is not null &&
                (IsWithin(scene.Directory, path) || IsWithin(taskPath, path)) && IsFile(path));
            if (resolved is null)
            {
                Warn(Path.Combine(taskPath, "task.json"), $"找不到已登记的工作流清单（{manifestName}）。");
                return null;
            }
            if (Paths.Equals(resolved, scene.Workflow?.Path))
                return scene.Workflow;
            return ReadWorkflow(resolved, scene.Id);
        }

        private WorkEntry[] ReadWorks()
        {
            var works = new List<WorkEntry>();
            var registeredPaths = new HashSet<string>(Paths);
            var registeredIds = new HashSet<string>(Paths);
            var registry = Path.Combine(root, ".ai-novel", "works");
            var files = Children(registry, directories: false)
                .Where(path => Path.GetExtension(path).Equals(".json", StringComparison.OrdinalIgnoreCase))
                .Concat(Children(registry, directories: true).Select(path => Path.Combine(path, "work.json")));
            foreach (var file in files)
            {
                using var json = ReadJson(file);
                if (json is null)
                    continue;

                var data = json.RootElement;
                var rawPath = Text(data, "path", "book_root", "bookPath", "bookRoot", "work_root", "root");
                var path = rawPath is null ? null : Resolve(root, rawPath);
                if (path is null || !IsDirectory(path))
                {
                    Warn(file, "登记的作品目录不存在，或指向工作区外部。");
                    continue;
                }

                var id = Text(data, "id", "work_id", "workId") ?? Relative(path);
                if (registeredIds.Contains(id))
                {
                    Warn(file, $"作品 ID 重复（{id}）。");
                    continue;
                }
                if (!registeredPaths.Add(path))
                {
                    Warn(file, "同一作品目录已登记。");
                    continue;
                }
                registeredIds.Add(id);

                var title = Text(data, "title", "name", "book_title", "display_title") ?? Path.GetFileName(path);
                var kind = WorkKind(Text(data, "kind", "type", "format", "length")) ?? NativeKind(path) ?? "作品";
                works.Add(new(id, title, kind, path));
            }

            void AddNative(string path, string? kind)
            {
                if (kind is not null && registeredPaths.Add(path))
                    works.Add(new(Relative(path), Path.GetFileName(path), kind, path));
            }

            foreach (var kind in new[] { "长篇", "短篇" })
            {
                var group = Path.Combine(root, kind);
                foreach (var path in Children(group, directories: true))
                    AddNative(path, NativeKind(path) ?? kind);
            }

            AddNative(root, NativeKind(root));
            foreach (var path in Children(root, directories: true))
            {
                var name = Path.GetFileName(path);
                if (name is "长篇" or "短篇" or "任务" or "拆文库" or "扫榜" || name.StartsWith("拆文库-", StringComparison.Ordinal) ||
                    Paths.Equals(name, "apps") || Paths.Equals(name, "docs") || Paths.Equals(name, "scenarios") ||
                    Paths.Equals(name, "tasks") || Paths.Equals(name, "tests") || Paths.Equals(name, "tools") ||
                    Paths.Equals(name, "assets"))
                    continue;
                AddNative(path, NativeKind(path));
            }

            return works.OrderBy(work => work.Title, Titles).ThenBy(work => work.Id, Paths).ToArray();
        }

        private AssetEntry[] ReadLibrary()
        {
            var assets = new List<AssetEntry>();
            foreach (var path in Children(Path.Combine(root, "拆文库"), directories: true))
                assets.Add(new(Path.GetFileName(path), path, "拆文"));
            foreach (var path in Children(root, directories: true))
            {
                var name = Path.GetFileName(path);
                if (name.StartsWith("拆文库-", StringComparison.Ordinal))
                    assets.Add(new(name["拆文库-".Length..], path, "拆文"));
            }
            foreach (var path in Children(Path.Combine(root, "扫榜"), directories: true))
                assets.Add(new(Path.GetFileName(path), path, "扫榜"));
            foreach (var name in new[] { "资料库", "assets" })
            {
                var path = Path.Combine(root, name);
                if (IsDirectory(path))
                    assets.Add(new(name == "assets" ? "项目资产" : name, path, "资料"));
            }
            var characters = Path.Combine(root, ".ai-novel", "characters");
            if (IsDirectory(characters))
                assets.Add(new("人物索引", characters, "人物资料"));
            return assets.OrderBy(asset => asset.Kind, Titles)
                .ThenBy(asset => asset.Title, Titles).ThenBy(asset => asset.Path, Paths).ToArray();
        }

        private AssetEntry[] ReadDocuments()
        {
            var documents = new List<AssetEntry>();
            foreach (var file in Children(root, directories: false))
            {
                var extension = Path.GetExtension(file).ToLowerInvariant();
                if (extension is ".md" or ".txt" or ".pdf" or ".docx" or ".rtf")
                    documents.Add(new(Path.GetFileNameWithoutExtension(file), file, "文档"));
            }
            var docs = Path.Combine(root, "docs");
            foreach (var file in Children(docs, directories: false))
                documents.Add(new(Path.GetFileNameWithoutExtension(file), file, "文档"));
            foreach (var directory in Children(docs, directories: true))
                documents.Add(new(Path.GetFileName(directory), directory, "文档"));
            return documents.OrderBy(asset => asset.Title, Titles).ThenBy(asset => asset.Path, Paths).ToArray();
        }

        private string? NativeKind(string path)
        {
            if (IsFile(Path.Combine(path, "设定.md")) || IsFile(Path.Combine(path, "正文.md")))
                return "短篇";
            return new[] { "设定", "大纲", "正文", "追踪" }.Any(name => IsDirectory(Path.Combine(path, name)))
                ? "长篇" : null;
        }

        private string? BriefTitle(string taskPath)
        {
            var path = Path.Combine(taskPath, "brief.md");
            if (!IsFile(path))
                return null;

            try
            {
                using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                using var reader = new StreamReader(stream);
                var buffer = new char[4096];
                var content = new string(buffer, 0, reader.ReadBlock(buffer, 0, buffer.Length));
                return content.Split('\n').Select(line => line.Trim())
                    .Where(line => line.StartsWith("# ", StringComparison.Ordinal) && line.Length > 2)
                    .Select(line => line[2..].Trim()).FirstOrDefault();
            }
            catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
            {
                Warn(path, "无法读取任务简报。");
                return null;
            }
        }

        private string? TaskOutput(string taskPath, string? declared)
        {
            if (declared is null)
                return null;
            var output = Resolve(taskPath, declared);
            if (output is null || !IsWithin(taskPath, output) || Paths.Equals(taskPath, output))
                return null;
            if (IsFile(output))
                return Path.GetRelativePath(taskPath, output);

            foreach (var scope in new[] { "results", "conclusions", "exports" })
            {
                var scoped = Resolve(Path.Combine(taskPath, scope), declared);
                if (scoped is not null && IsWithin(taskPath, scoped) && IsFile(scoped))
                    return Path.GetRelativePath(taskPath, scoped);
            }
            return null;
        }

        private JsonDocument? ReadJson(string path)
        {
            if (!IsFile(path))
                return null;
            try
            {
                using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                if (stream.Length > MaximumManifestLength)
                {
                    Warn(path, "清单超出可读取大小。");
                    return null;
                }
                using var reader = new StreamReader(stream);
                var document = JsonDocument.Parse(reader.ReadToEnd(), JsonOptions);
                if (document.RootElement.ValueKind == JsonValueKind.Object)
                    return document;

                document.Dispose();
                Warn(path, "清单应是 JSON 对象。");
                return null;
            }
            catch (Exception exception) when (exception is IOException or UnauthorizedAccessException or JsonException)
            {
                Warn(path, "无法读取 JSON 清单。");
                return null;
            }
        }

        private string[] Children(string parent, bool directories)
        {
            if (!IsDirectory(parent))
                return [];
            try
            {
                var options = new EnumerationOptions
                {
                    AttributesToSkip = FileAttributes.ReparsePoint | FileAttributes.System,
                    IgnoreInaccessible = false
                };
                var entries = directories ? Directory.EnumerateDirectories(parent, "*", options)
                    : Directory.EnumerateFiles(parent, "*", options);
                return entries.Where(path => !Path.GetFileName(path).StartsWith('.')).Order(Paths).ToArray();
            }
            catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
            {
                Warn(parent, "无法枚举目录内容。");
                return [];
            }
        }

        private bool IsFile(string path) => IsSafe(path) && HasAttributes(path, 0);

        private bool IsDirectory(string path) => IsSafe(path) && HasAttributes(path, FileAttributes.Directory);

        private bool IsSafe(string path)
        {
            if (!IsWithin(root, path))
                return false;

            var relative = Path.GetRelativePath(root, path);
            if (relative == ".")
                return true;
            var current = root;
            foreach (var part in relative.Split(Path.DirectorySeparatorChar))
            {
                current = Path.Combine(current, part);
                try
                {
                    if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                        return false;
                }
                catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
                {
                    return false;
                }
            }
            return true;
        }

        private string Relative(string path) => Path.GetRelativePath(root, path).Replace('\\', '/');

        private void Warn(string path, string message) => warnings.Add($"{Relative(path)} · {message}");
    }

    private static string? WorkKind(string? value) => value?.ToLowerInvariant() switch
    {
        "长篇" or "long" or "long-form" or "long_form" => "长篇",
        "短篇" or "short" or "short-form" or "short_form" => "短篇",
        _ => value
    };

    private static string Summarize(IReadOnlyList<TaskStep> steps)
    {
        if (steps.Count == 0)
            return "unrecorded";
        if (steps.All(step => step.Status == "completed"))
            return "completed";
        foreach (var state in new[] { "failed", "needs_review", "waiting", "running" })
        {
            if (steps.Any(step => step.Status == state))
                return state;
        }
        if (steps.Any(step => step.Status == "completed"))
            return "running";
        return steps.Any(step => step.Status == "pending") ? "pending" : "unrecorded";
    }

    private static string Status(string? value)
    {
        var key = value?.Trim().ToLowerInvariant().Replace('-', '_').Replace(' ', '_');
        return key switch
        {
            "accepted" or "approved" or "complete" or "completed" or "done" or "passed" or "已完成" or "已验收" => "completed",
            "running" or "active" or "in_progress" or "started" or "进行中" => "running",
            "waiting" or "waiting_input" or "waiting_for_input" or "blocked" or "等待输入" or "待补资料" => "waiting",
            "needs_review" or "needs_revision" or "stale" or "invalidated" or "需复核" or "已失效" => "needs_review",
            "failed" or "error" or "失败" => "failed",
            "pending" or "not_started" or "todo" or "待开始" or "待执行" => "pending",
            "archived" or "已归档" => "archived",
            null or "" => "unrecorded",
            _ => value!.Trim()
        };
    }

    private static DateTimeOffset ToDate(string? value) =>
        DateTimeOffset.TryParse(value, CultureInfo.InvariantCulture, DateTimeStyles.AssumeLocal, out var date)
            ? date : DateTimeOffset.MinValue;

    private static string? Output(JsonElement entry)
    {
        var candidate = Property(entry, "output", "output_path", "outputPath", "result", "deliverable", "path");
        return Text(candidate) ?? Text(candidate, "path", "file");
    }

    private static string[] ReadIds(JsonElement? item)
    {
        if (item is not { } property)
            return [];
        if (property.ValueKind != JsonValueKind.Array)
            return Text(property) is { } value ? [value] : [];

        return property.EnumerateArray().Select(entry => Text(entry)).OfType<string>().Distinct(Paths).ToArray();
    }

    private static IEnumerable<(string Key, JsonElement Value)> Entries(JsonElement? item)
    {
        if (item is not { } property)
            yield break;
        if (property.ValueKind == JsonValueKind.Object)
        {
            foreach (var entry in property.EnumerateObject())
                yield return (entry.Name, entry.Value);
        }
        if (property.ValueKind == JsonValueKind.Array)
        {
            var index = 0;
            foreach (var entry in property.EnumerateArray())
                yield return ((++index).ToString(CultureInfo.InvariantCulture), entry);
        }
    }

    private static JsonElement? Property(JsonElement? element, params string[] names)
    {
        if (element is not { ValueKind: JsonValueKind.Object } data)
            return null;
        foreach (var name in names)
        {
            if (data.TryGetProperty(name, out var value) && value.ValueKind != JsonValueKind.Null)
                return value;
        }
        return null;
    }

    private static string? Text(JsonElement? element, params string[] names)
    {
        if (names.Length > 0)
        {
            foreach (var name in names)
            {
                if (Text(Property(element, name)) is { } value)
                    return value;
            }
            return null;
        }
        if (element is not { } property)
            return null;
        var text = property.ValueKind switch
        {
            JsonValueKind.String => property.GetString(),
            JsonValueKind.Number => property.GetRawText(),
            _ => null
        };
        return string.IsNullOrWhiteSpace(text) ? null : text.Trim();
    }

    private static bool HasAttributes(string path, FileAttributes kind)
    {
        try
        {
            return (File.GetAttributes(path) & (FileAttributes.Directory | FileAttributes.ReparsePoint)) == kind;
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException or ArgumentException)
        {
            return false;
        }
    }

    private static bool IsWithin(string parent, string path)
    {
        var relative = Path.GetRelativePath(parent, path);
        return !Path.IsPathRooted(relative) && relative != ".." &&
            !relative.StartsWith($"..{Path.DirectorySeparatorChar}", StringComparison.Ordinal);
    }

    private static string? Resolve(string parent, string path)
    {
        try
        {
            return Path.GetFullPath(path, parent);
        }
        catch (Exception exception) when (exception is ArgumentException or NotSupportedException or PathTooLongException)
        {
            return null;
        }
    }
}
