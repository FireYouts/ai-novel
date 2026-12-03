using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security;

namespace NovelViewer;

public sealed record BrowserEntry(string Name, string Path, bool IsDirectory, string Category, string Details);

public static class ProjectFiles
{
    private const FileAttributes NonBrowsableAttributes =
        FileAttributes.ReparsePoint | FileAttributes.Hidden | FileAttributes.System;

    private static readonly StringComparer NameComparer = StringComparer.Create(
        CultureInfo.GetCultureInfo("zh-CN"), CompareOptions.IgnoreCase | CompareOptions.NumericOrdering);

    private static readonly HashSet<string> IgnoredNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "bin", "obj", "node_modules", "__pycache__", "cache", "caches", "Thumbs.db", "desktop.ini"
    };

    private static readonly Dictionary<string, string> DirectoryCategories = new(StringComparer.OrdinalIgnoreCase)
    {
        ["inputs"] = "输入材料",
        ["drafts"] = "草稿",
        ["results"] = "任务成果",
        ["conclusions"] = "任务成果",
        ["exports"] = "交付文件",
        ["revisions"] = "修订历史",
        ["research"] = "研究材料",
        ["contexts"] = "步骤上下文",
        ["assets"] = "资产",
        ["outline"] = "大纲",
        ["原文"] = "原文",
        ["正文"] = "正文",
        ["设定"] = "设定",
        ["大纲"] = "大纲",
        ["追踪"] = "追踪记录",
        ["审核"] = "审核记录",
        ["拆文库"] = "拆文资产"
    };

    private static readonly Dictionary<string, string> FileCategories = new(StringComparer.OrdinalIgnoreCase)
    {
        ["task.json"] = "任务状态",
        ["workflow.json"] = "流程清单",
        ["brief.md"] = "任务简报",
        ["project-brief.md"] = "改编需求",
        ["voice-card.md"] = "人物卡",
        ["cutting-table.md"] = "切集表",
        ["_tracking-state.json"] = "追踪状态",
        ["_progress.md"] = "分析进度",
        ["格式审查.md"] = "审核记录"
    };

    private static readonly char[] Separators = [Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar];
    private static readonly char[] InvalidNameChars = Path.GetInvalidFileNameChars();

    public static IReadOnlyList<BrowserEntry> List(string workspaceRoot, string directory)
    {
        if (!TryGetSafePath(workspaceRoot, directory, out var root, out var folder, out var attributes) ||
            (attributes & FileAttributes.Directory) == 0 ||
            !CanBrowseDirectory(root, folder))
        {
            return [];
        }

        var entries = new List<BrowserEntry>();
        try
        {
            var options = new EnumerationOptions { AttributesToSkip = NonBrowsableAttributes };
            foreach (var item in new DirectoryInfo(folder).EnumerateFileSystemInfos("*", options))
            {
                if (IsIgnored(item.Name))
                {
                    continue;
                }

                if (item is DirectoryInfo)
                {
                    var category = DirectoryCategories.GetValueOrDefault(item.Name, "文件夹");
                    entries.Add(new BrowserEntry(item.Name, item.FullName, true, category, category));
                }
                else if (item is FileInfo file)
                {
                    var category = GetFileCategory(file);
                    entries.Add(new BrowserEntry(file.Name, file.FullName, false, category, $"{category}  ·  {GetFileSize(file)}"));
                }
            }
        }
        catch (Exception error) when (IsFileSystemError(error))
        {
            // Retain entries already read if the directory changes during enumeration.
        }

        return entries.OrderByDescending(entry => entry.IsDirectory)
            .ThenBy(entry => entry.Name, NameComparer)
            .ThenBy(entry => entry.Name, StringComparer.Ordinal)
            .ToArray();
    }

    public static bool IsSafe(string workspaceRoot, string path) =>
        TryGetSafePath(workspaceRoot, path, out _, out _, out _);

    private static bool TryGetSafePath(
        string workspaceRoot, string path, out string root, out string fullPath, out FileAttributes attributes)
    {
        root = string.Empty;
        fullPath = string.Empty;
        attributes = default;
        if (string.IsNullOrWhiteSpace(workspaceRoot) || string.IsNullOrWhiteSpace(path))
        {
            return false;
        }

        try
        {
            root = Path.TrimEndingDirectorySeparator(Path.GetFullPath(workspaceRoot));
            if (IsDevicePath(root) || IsDevicePath(path) ||
                (Path.IsPathRooted(path) && !Path.IsPathFullyQualified(path)) ||
                path.Split(Separators).Contains("..", StringComparer.Ordinal))
            {
                return false;
            }

            fullPath = Path.TrimEndingDirectorySeparator(Path.GetFullPath(path, root));
            var relative = Path.GetRelativePath(root, fullPath);
            var segments = relative.Split(Separators);
            if (IsDevicePath(fullPath) || Path.IsPathRooted(relative) || segments.Any(segment =>
                segment == ".." || segment.IndexOfAny(InvalidNameChars) >= 0))
            {
                return false;
            }

            // Check from the volume down to avoid querying a child through a junction or symlink.
            var ancestors = new Stack<string>();
            for (string? current = fullPath; current is not null; current = Path.GetDirectoryName(current))
            {
                ancestors.Push(current);
            }
            while (ancestors.TryPop(out var current))
            {
                attributes = File.GetAttributes(current);
                if ((attributes & FileAttributes.ReparsePoint) != 0 ||
                    (ancestors.Count > 0 && (attributes & FileAttributes.Directory) == 0))
                {
                    return false;
                }
            }

            return relative != "." || (attributes & FileAttributes.Directory) != 0;
        }
        catch (Exception error) when (IsFileSystemError(error))
        {
            return false;
        }
    }

    private static bool CanBrowseDirectory(string root, string directory)
    {
        var relative = Path.GetRelativePath(root, directory);
        if (relative == ".")
        {
            return true;
        }
        var parts = relative.Split(Separators);
        var inCharacterRegistry = parts is [var internalRoot, var registry, ..] &&
            internalRoot.Equals(".ai-novel", StringComparison.OrdinalIgnoreCase) &&
            registry.Equals("characters", StringComparison.OrdinalIgnoreCase);
        return !parts.Skip(inCharacterRegistry ? 2 : 0).Any(IsIgnored);
    }

    private static bool IsDevicePath(string path) => path.StartsWith(@"\\?\", StringComparison.Ordinal) ||
        path.StartsWith(@"\\.\", StringComparison.Ordinal);

    private static bool IsIgnored(string name) => name.StartsWith('.') || IgnoredNames.Contains(name);

    private static bool IsFileSystemError(Exception error) => error is
        IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or SecurityException;

    private static string GetFileCategory(FileInfo file)
    {
        if (FileCategories.TryGetValue(file.Name, out var category))
        {
            return category;
        }

        return file.Extension.ToLowerInvariant() switch
        {
            ".md" or ".markdown" => "Markdown",
            ".txt" or ".log" or ".srt" => "文本",
            ".json" or ".jsonl" or ".yml" or ".yaml" or ".toml" or ".xml" => "结构数据",
            ".csv" or ".tsv" or ".xlsx" => "表格",
            ".png" or ".jpg" or ".jpeg" or ".gif" or ".webp" or ".bmp" or ".tiff" or ".svg" => "图片",
            ".pdf" or ".docx" or ".rtf" or ".epub" => "文档",
            ".mp3" or ".wav" or ".flac" or ".m4a" or ".ogg" => "音频",
            ".mp4" or ".mkv" or ".mov" or ".webm" => "视频",
            ".zip" or ".7z" or ".rar" => "压缩包",
            "" => "文件",
            _ => file.Extension[1..].ToUpperInvariant()
        };
    }

    private static string GetFileSize(FileInfo file)
    {
        try
        {
            var length = file.Length;
            return length switch
            {
                < 1024 => FormattableString.Invariant($"{length} B"),
                < 1024L * 1024 => FormattableString.Invariant($"{length / 1024d:0.#} KB"),
                < 1024L * 1024 * 1024 => FormattableString.Invariant($"{length / (1024d * 1024):0.#} MB"),
                _ => FormattableString.Invariant($"{length / (1024d * 1024 * 1024):0.#} GB")
            };
        }
        catch (Exception error) when (IsFileSystemError(error))
        {
            return string.Empty;
        }
    }
}
