using System.IO;
using System.Windows;
using System.Windows.Controls;

namespace NovelViewer;

public partial class MainWindow
{
    private static readonly string[] WorkArtifactNames =
        ["正文.md", "正文", "小节大纲.md", "大纲", "设定.md", "设定", "追踪"];

    private static readonly string[] TaskArtifactFolders = ["results", "conclusions", "exports"];
    private const int PrimaryArtifactLimit = 6;

    private sealed record TaskArtifactLink(string Path, string Label, int Priority, int? Episode = null);

    private void AddTaskArtifactSections(List<FrameworkElement> panels, TaskEntry task, WorkEntry? work)
    {
        var entries = TaskArtifactFolders
            .SelectMany(folder => ProjectFiles.List(root, Path.Combine(task.Path, folder)))
            .DistinctBy(entry => entry.Path, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var recorded = FindTaskArtifactLinks(task);
        var visibleFiles = entries.Where(entry => !entry.IsDirectory)
            .Select(entry => entry.Path).ToHashSet(StringComparer.OrdinalIgnoreCase);
        if (recorded.Any(link => !visibleFiles.Contains(link.Path)))
        {
            var primary = recorded.Take(PrimaryArtifactLimit).ToArray();
            panels.Add(PrimaryArtifactSection(task, primary, recorded));
            var primaryPaths = primary.Select(link => link.Path).ToHashSet(StringComparer.OrdinalIgnoreCase);
            entries = entries.Where(entry => !primaryPaths.Contains(entry.Path)).ToArray();
        }

        if (entries.Length > 0)
        {
            panels.Add(Section("任务产物", entries.Select(entry => ArtifactRow(
                task.Path, task.Title, entry, Path.GetRelativePath(task.Path, entry.Path)))));
        }

        if (work is not null)
        {
            AddWorkArtifactSection(panels, work, "关联作品 · 当前文件");
        }
    }

    private IReadOnlyList<TaskArtifactLink> FindTaskArtifactLinks(TaskEntry task)
    {
        var links = new Dictionary<string, TaskArtifactLink>(StringComparer.OrdinalIgnoreCase);
        foreach (var step in task.Steps)
        {
            if (step.Output is null || FindOutput(task.Path, step.Output) is not { } path || !File.Exists(path))
            {
                continue;
            }

            path = Path.GetFullPath(path);
            if (SamePath(path, Path.Combine(task.Path, "brief.md")))
            {
                continue;
            }
            links.TryAdd(path, DescribeTaskArtifact(path));
        }

        var scriptFolders = links.Values.Where(link => link.Label == "剧本正文")
            .Select(link => Path.GetDirectoryName(link.Path)!)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .Take(PrimaryArtifactLimit)
            .ToArray();
        foreach (var folder in scriptFolders)
        {
            const string bundleSuffix = "-漫剧剧本";
            var name = Path.GetFileName(folder);
            if (!name.EndsWith(bundleSuffix, StringComparison.Ordinal) || name.Length == bundleSuffix.Length)
            {
                continue;
            }
            var compilation = Path.Combine(folder, $"{name[..^bundleSuffix.Length]}-剧本合集.md");
            if (ProjectFiles.IsSafe(root, compilation) && Within(task.Path, compilation) && File.Exists(compilation))
            {
                links.TryAdd(compilation, DescribeTaskArtifact(compilation));
            }
        }

        return links.Values.OrderBy(link => link.Priority).ThenBy(link => link.Episode)
            .ThenBy(link => link.Path, StringComparer.OrdinalIgnoreCase).ToArray();
    }

    private FrameworkElement PrimaryArtifactSection(TaskEntry task, TaskArtifactLink[] primary,
        IReadOnlyList<TaskArtifactLink> recorded)
    {
        var repeated = recorded.GroupBy(link => link.Label)
            .Where(group => group.Count() > 1).Select(group => group.Key).ToHashSet();
        var shortcuts = new WrapPanel { Margin = new Thickness(11, 7, 4, 0) };
        foreach (var link in primary)
        {
            var title = link.Label;
            if (link.Episode is int number && repeated.Contains(title))
            {
                title = title == "剧本正文" ? $"第 {number} 集剧本" : $"第 {number} 集审核报告";
            }

            var button = Action(title, () => Browse(task.Path, task.Title, link.Path, false));
            button.Margin = new Thickness(0, 0, 8, 7);
            button.ToolTip = Path.GetRelativePath(task.Path, link.Path);
            shortcuts.Children.Add(button);
        }
        return Section("主要产物", [shortcuts]);
    }

    private static TaskArtifactLink DescribeTaskArtifact(string path)
    {
        var name = Path.GetFileName(path);
        if (name.StartsWith("ep-", StringComparison.OrdinalIgnoreCase) &&
            name.EndsWith(".md", StringComparison.OrdinalIgnoreCase) &&
            int.TryParse(name.AsSpan(3, name.Length - 6), out var episode))
        {
            return new(path, "剧本正文", 0, episode);
        }
        if (name.StartsWith("review-ep-", StringComparison.OrdinalIgnoreCase) &&
            name.EndsWith(".md", StringComparison.OrdinalIgnoreCase) &&
            int.TryParse(name.AsSpan(10, name.Length - 13), out var reviewEpisode))
        {
            return new(path, "审核报告", 2, reviewEpisode);
        }

        return name.ToLowerInvariant() switch
        {
            "cutting-table.md" => new(path, "切集表", 1),
            "format-report.md" => new(path, "格式校验", 3),
            "剧本交付记录.md" => new(path, "交付记录", 5),
            _ when name.EndsWith("-剧本合集.md", StringComparison.OrdinalIgnoreCase) => new(path, "剧本合集", 4),
            _ => new(path, name, 6)
        };
    }

    private void AddWorkArtifactSections(List<FrameworkElement> panels, WorkEntry work) =>
        AddWorkArtifactSection(panels, work, "作品文件");

    private void AddWorkArtifactSection(List<FrameworkElement> panels, WorkEntry work, string heading)
    {
        var entries = ProjectFiles.List(root, work.Path).ToDictionary(entry => entry.Name, StringComparer.Ordinal);
        var rows = new List<FrameworkElement>();
        foreach (var name in WorkArtifactNames)
        {
            if (entries.TryGetValue(name, out var entry))
            {
                rows.Add(ArtifactRow(work.Path, work.Title, entry, Relative(entry.Path)));
            }
        }
        if (rows.Count > 0)
        {
            panels.Add(Section(heading, rows));
        }
    }

    private FrameworkElement ArtifactRow(string origin, string title, BrowserEntry entry, string location) =>
        Row(entry.Name, location, entry.IsDirectory ? "\uE8B7" : "\uE8A5",
            () => Browse(origin, title, entry.Path, false));
}
