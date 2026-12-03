using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;
using Microsoft.Win32;

namespace NovelViewer;

public partial class MainWindow : Window
{
    private sealed record Route(string Page, string? Key = null, string? Location = null, string? Title = null);
    private sealed record SearchHit(string Title, string Detail, string Icon, Route Route);

    private static readonly Brush Ink = Paint("#182A28");
    private static readonly Brush Muted = Paint("#556862");
    private static readonly Brush Line = Paint("#DEE5DE");
    private static readonly Brush Accent = Paint("#176C5B");
    private static readonly Brush Pale = Paint("#EAF3EC");
    private static readonly Brush RailText = Paint("#DCE9E3");
    private static readonly Brush RailMuted = Paint("#A8C5BA");

    private readonly Stack<Route> history = new();
    private readonly DispatcherTimer refreshTimer;
    private WorkspaceSnapshot? snapshot;
    private FileSystemWatcher? watcher;
    private Route current = new("home");
    private string root;
    private int refreshVersion;
    private bool closing;
    private bool suppressSearch;

    public MainWindow(string workspaceRoot) : this(workspaceRoot, null)
    {
    }

    internal MainWindow(string workspaceRoot, WorkspaceSnapshot? initialSnapshot)
    {
        root = workspaceRoot;
        InitializeComponent();
        refreshTimer = new DispatcherTimer(DispatcherPriority.Background)
        {
            Interval = TimeSpan.FromMilliseconds(420)
        };
        refreshTimer.Tick += async (_, _) =>
        {
            refreshTimer.Stop();
            await RefreshWorkspace();
        };
        PreviewKeyDown += HandleShortcuts;
        Closed += (_, _) =>
        {
            closing = true;
            refreshTimer.Stop();
            watcher?.Dispose();
        };
        snapshot = initialSnapshot;
        Render();
        if (initialSnapshot is null)
        {
            Loaded += async (_, _) =>
            {
                WatchWorkspace();
                await RefreshWorkspace();
            };
        }
    }

    private void WatchWorkspace()
    {
        watcher?.Dispose();
        watcher = null;
        try
        {
            watcher = new FileSystemWatcher(root)
            {
                IncludeSubdirectories = true,
                NotifyFilter = NotifyFilters.FileName | NotifyFilters.DirectoryName | NotifyFilters.LastWrite
            };
            watcher.Changed += (_, eventArgs) => QueueRefresh(eventArgs.FullPath);
            watcher.Created += (_, eventArgs) => QueueRefresh(eventArgs.FullPath);
            watcher.Deleted += (_, eventArgs) => QueueRefresh(eventArgs.FullPath);
            watcher.Renamed += (_, eventArgs) =>
            {
                QueueRefresh(eventArgs.OldFullPath);
                QueueRefresh(eventArgs.FullPath);
            };
            watcher.Error += (_, _) => QueueRefresh();
            watcher.EnableRaisingEvents = true;
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException or ArgumentException)
        {
            watcher?.Dispose();
            watcher = null;
        }
    }

    private void QueueRefresh(string? changedPath = null)
    {
        if (changedPath is not null)
        {
            var relative = Path.GetRelativePath(root, changedPath);
            var top = relative.Split(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar)[0];
            if (top is "apps" or "output" or ".git" || top == ".ai-novel" && relative != top &&
                !relative.StartsWith(Path.Combine(".ai-novel", "works"), StringComparison.OrdinalIgnoreCase) &&
                !relative.StartsWith(Path.Combine(".ai-novel", "characters"), StringComparison.OrdinalIgnoreCase))
            {
                return;
            }
        }
        Dispatcher.BeginInvoke(() =>
        {
            if (closing)
            {
                return;
            }
            refreshTimer.Stop();
            refreshTimer.Start();
        });
    }

    private async Task RefreshWorkspace()
    {
        var version = ++refreshVersion;
        var selectedRoot = root;
        StatusText.Text = "正在读取工作区…";
        try
        {
            var loaded = await Task.Run(() => WorkspaceCatalog.Load(selectedRoot));
            if (closing || version != refreshVersion)
            {
                return;
            }
            snapshot = loaded;
            Render();
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException or ArgumentException)
        {
            if (!closing && version == refreshVersion)
            {
                StatusText.Text = $"无法读取工作区 · {exception.Message}";
                if (snapshot is null)
                {
                    PageHost.Content = ScrollingPage(Header("工作区无法读取", selectedRoot),
                        EmptyState("目录暂时不可用", "切换工作区，或在文件可用后按 F5 刷新。"));
                }
            }
        }
    }

    private async void ChooseFolder_Click(object sender, RoutedEventArgs eventArgs)
    {
        var dialog = new OpenFolderDialog { Title = "选择小说项目根目录", InitialDirectory = root };
        if (dialog.ShowDialog(this) != true || string.Equals(root, dialog.FolderName, StringComparison.OrdinalIgnoreCase))
        {
            return;
        }
        root = dialog.FolderName;
        snapshot = null;
        history.Clear();
        current = new Route("home");
        SetSearch("");
        WatchWorkspace();
        Render();
        await RefreshWorkspace();
    }

    private async void Refresh_Click(object sender, RoutedEventArgs eventArgs)
    {
        refreshTimer.Stop();
        await RefreshWorkspace();
    }

    private void Back_Click(object sender, RoutedEventArgs eventArgs) => GoBack();

    private void HandleShortcuts(object sender, KeyEventArgs eventArgs)
    {
        if (eventArgs.Key == Key.F5)
        {
            eventArgs.Handled = true;
            _ = RefreshWorkspace();
        }
        else if (eventArgs.Key == Key.F && Keyboard.Modifiers == ModifierKeys.Control)
        {
            eventArgs.Handled = true;
            SearchBox.Focus();
            SearchBox.SelectAll();
        }
        else if (eventArgs.Key == Key.Escape && SearchBox.Text.Length > 0)
        {
            eventArgs.Handled = true;
            SearchBox.Clear();
        }
        else if (eventArgs.SystemKey == Key.Left && Keyboard.Modifiers == ModifierKeys.Alt)
        {
            eventArgs.Handled = true;
            GoBack();
        }
    }

    private void SearchBox_TextChanged(object sender, TextChangedEventArgs eventArgs)
    {
        if (SearchHint is null || suppressSearch)
        {
            return;
        }
        SearchHint.Visibility = SearchBox.Text.Length == 0 ? Visibility.Visible : Visibility.Collapsed;
        Render();
    }

    private void SetSearch(string value)
    {
        suppressSearch = true;
        SearchBox.Text = value;
        SearchHint.Visibility = value.Length == 0 ? Visibility.Visible : Visibility.Collapsed;
        suppressSearch = false;
    }

    private void Navigate(Route destination)
    {
        if (destination != current)
        {
            history.Push(current);
            current = destination;
        }
        SetSearch("");
        Render();
    }

    private void GoBack()
    {
        if (SearchBox.Text.Length > 0)
        {
            SetSearch("");
        }
        else if (history.TryPop(out var previous))
        {
            current = previous;
        }
        Render();
    }

    private void Render()
    {
        var query = SearchBox.Text.Trim();
        BackButton.IsEnabled = history.Count > 0 || query.Length > 0;
        var rootName = new DirectoryInfo(root).Name;
        WorkspaceNameText.Text = rootName;
        WorkspaceNameText.ToolTip = root;
        RenderNavigation(query.Length > 0);
        if (snapshot is null)
        {
            LocationText.Text = "工作区";
            PageHost.Content = ScrollingPage(Header(rootName, root),
                EmptyState("正在读取工作区", "正在查找工作流、作品和项目资料。"));
            return;
        }

        StatusText.Text = watcher is null
            ? "只读浏览 · F5 刷新"
            : "只读浏览 · 自动刷新已开启 · Ctrl+F 搜索";
        if (snapshot.Warnings.Count > 0)
        {
            StatusText.Text += $" · {snapshot.Warnings.Count} 项读取提示";
        }
        StatusText.ToolTip = snapshot.Warnings.Count == 0 ? null : string.Join(Environment.NewLine, snapshot.Warnings);

        if (query.Length > 0)
        {
            LocationText.Text = "工作区 / 搜索";
            PageHost.Content = RenderSearch(query);
            return;
        }

        var scene = snapshot.Scenarios.FirstOrDefault(item => item.Id == current.Key);
        var work = snapshot.Works.FirstOrDefault(item => item.Id == current.Key);
        var task = snapshot.Scenarios.SelectMany(item => item.Tasks)
            .FirstOrDefault(item => SamePath(item.Path, current.Key));
        PageHost.Content = current.Page switch
        {
            "scenes" => RenderScenes(),
            "scene" when scene is not null => RenderScene(scene),
            "works" => RenderWorks(),
            "work" when work is not null => RenderWork(work),
            "tasks" => RenderTasks(),
            "task" when task is not null => RenderTask(task),
            "library" => RenderAssets("资料库", "浏览已登记的拆文成果和可复用资料。", snapshot.Library),
            "docs" => RenderAssets("项目文档", "阅读项目说明、设计方案与使用文档。", snapshot.Documents),
            "resources" => RenderAssets("资料与文档", "浏览项目文档和资料库中的内容。",
                snapshot.Documents.Concat(snapshot.Library).ToArray()),
            "files" when current.Key is not null => RenderBrowser(current),
            "home" => RenderHome(rootName),
            _ => ScrollingPage(Header("内容暂时不可用", "该项可能已移动，返回或刷新工作区后重试。"))
        };
        LocationText.Text = current.Page switch
        {
            "home" => "工作区 / 概览",
            "scenes" => "工作区 / 工作流",
            "scene" => $"工作流 / {scene?.Title}",
            "works" => "工作区 / 作品",
            "work" => $"作品 / {work?.Title}",
            "tasks" => "工作区 / 全部任务",
            "task" => $"工作流 / 任务 / {task?.Title}",
            "library" => "工作区 / 资料库",
            "docs" => "工作区 / 项目文档",
            "resources" => "工作区 / 资料与文档",
            "files" => $"文件 / {current.Title}",
            _ => "工作区"
        };
    }

    private void RenderNavigation(bool isSearching)
    {
        NavigationItems.Children.Clear();
        NavigationItems.Children.Add(NavButton("概览", "\uE80F", new Route("home"), !isSearching && current.Page == "home"));
        NavigationItems.Children.Add(NavButton("作品", "\uE82D", new Route("works"), !isSearching && current.Page is "works" or "work"));
        NavigationItems.Children.Add(NavButton("资料库", "\uE8B7", new Route("library"), !isSearching && current.Page == "library"));
        NavigationItems.Children.Add(NavButton("项目文档", "\uE8A5", new Route("docs"), !isSearching && current.Page == "docs"));
        NavigationItems.Children.Add(new Border { Height = 1, Background = Paint("#365048"), Margin = new Thickness(3, 13, 3, 8) });
        NavigationItems.Children.Add(NavButton("全部工作流", "\uE9F3", new Route("scenes"), !isSearching && current.Page == "scenes",
            snapshot?.Scenarios.Count));
        if (snapshot is not null)
        {
            foreach (var scene in snapshot.Scenarios)
            {
                NavigationItems.Children.Add(NavButton(scene.Title, "\uE8FD", new Route("scene", scene.Id),
                    !isSearching && (current.Page == "scene" && current.Key == scene.Id ||
                    current.Page == "task" && scene.Tasks.Any(task => SamePath(task.Path, current.Key))),
                    scene.Tasks.Count));
            }
        }
    }

    private Button NavButton(string label, string icon, Route route, bool active, int? count = null)
    {
        var row = new DockPanel();
        if (count is not null)
        {
            var number = Label(count.Value.ToString(), 11, RailMuted);
            number.VerticalAlignment = VerticalAlignment.Center;
            number.Margin = new Thickness(7, 0, 0, 0);
            DockPanel.SetDock(number, Dock.Right);
            row.Children.Add(number);
        }
        var glyph = Glyph(icon, active ? Brushes.White : RailMuted);
        glyph.Margin = new Thickness(0, 0, 9, 0);
        DockPanel.SetDock(glyph, Dock.Left);
        row.Children.Add(glyph);
        row.Children.Add(Label(label, 13, active ? Brushes.White : RailText, trim: true));
        var button = ButtonFor(row, label, () => Navigate(route), "RailAction");
        button.HorizontalContentAlignment = HorizontalAlignment.Stretch;
        if (active)
        {
            button.Background = Paint("#2A594D");
            button.BorderBrush = Paint("#487D6E");
        }
        return button;
    }

    private FrameworkElement RenderHome(string rootName)
    {
        var data = snapshot!;
        var tasks = data.Scenarios.SelectMany(scene => scene.Tasks).ToArray();
        var hero = new StackPanel();
        hero.Children.Add(Label("项目概览", 12, Paint("#C4E0D3"), FontWeights.SemiBold));
        var heroTitle = Label(rootName, 34, Brushes.White, FontWeights.Bold, trim: true);
        heroTitle.Margin = new Thickness(0, 6, 0, 5);
        hero.Children.Add(heroTitle);
        var path = Label(root, 13, Paint("#D7E9E2"), trim: true);
        path.ToolTip = root;
        hero.Children.Add(path);
        var banner = new Border
        {
            Background = new LinearGradientBrush(Color.FromRgb(25, 54, 46), Color.FromRgb(38, 102, 85), 17),
            CornerRadius = new CornerRadius(14),
            Padding = new Thickness(25, 23, 25, 25),
            Child = hero
        };

        var metrics = new Grid { Margin = new Thickness(0, 14, 0, 0) };
        var stats = new (string Name, int Count, string Icon, Route Target)[]
        {
            ("作品", data.Works.Count, "\uE82D", new("works")),
            ("工作流", data.Scenarios.Count, "\uE9F3", new("scenes")),
            ("任务", tasks.Length, "\uE9D5", new("tasks")),
            ("资料与文档", data.Library.Count + data.Documents.Count, "\uE8A5", new("resources"))
        };
        for (var index = 0; index < stats.Length; index++)
        {
            var item = stats[index];
            metrics.ColumnDefinitions.Add(new ColumnDefinition());
            var metric = Metric(item.Name, item.Count, item.Icon, () => Navigate(item.Target));
            metric.Margin = new Thickness(index == 0 ? 0 : 7, 0, index == stats.Length - 1 ? 0 : 7, 0);
            Grid.SetColumn(metric, index);
            metrics.Children.Add(metric);
        }

        var page = new List<FrameworkElement> { banner, metrics };
        if (tasks.Length > 0)
        {
            var rows = tasks.OrderByDescending(task => task.UpdatedAt, StringComparer.Ordinal).ThenBy(task => task.Title)
                .Take(6).Select(TaskRow);
            page.Add(Section("最近更新的任务", rows));
        }
        if (data.Documents.Count > 0)
        {
            page.Add(Section("项目文档", data.Documents.Take(5).Select(AssetRow)));
        }
        if (data.Scenarios.Count == 0)
        {
            page.Add(EmptyState("等待项目内容", "添加工作流清单、作品或任务后，内容会自动出现在对应栏目。"));
        }
        if (data.Warnings.Count > 0)
        {
            page.Add(Section("读取提示", data.Warnings.Take(8).Select(message => Label(message, 13, Muted))));
        }
        return ScrollingPage(page.ToArray());
    }

    private FrameworkElement RenderScenes()
    {
        var data = snapshot!;
        return ScrollingPage(Header("工作流", $"{data.Scenarios.Count} 个场景"),
            data.Scenarios.Count == 0
                ? EmptyState("还没有工作流", "在 scenarios 下加入场景清单，查看器会自动读取名称、步骤和任务。")
                : Section("场景", data.Scenarios.Select(scene => Row(scene.Title,
                    scene.Description ?? $"{scene.Steps.Count} 个步骤", "\uE9F3",
                    () => Navigate(new Route("scene", scene.Id)), $"{scene.Tasks.Count} 个任务"))));
    }

    private FrameworkElement RenderScene(ScenarioEntry scene)
    {
        var buttons = new List<Button>();
        if (scene.ManifestPath is not null && Path.GetDirectoryName(scene.ManifestPath) is { } directory)
        {
            buttons.Add(Action("场景文件", () => Browse(directory, scene.Title, scene.ManifestPath, false)));
        }
        var panels = new List<FrameworkElement>
        {
            Header(scene.Title, scene.Description ?? scene.Id, buttons.ToArray()),
            scene.Tasks.Count == 0 ? EmptyState("还没有任务", "该场景下的任务会在这里列出。")
                : Section($"任务 · {scene.Tasks.Count}", scene.Tasks.Select(TaskRow))
        };
        if (scene.Steps.Count > 0)
        {
            panels.Add(Section($"流程步骤 · {scene.Steps.Count}", scene.Steps.Select(step =>
                StepRow(step.Title, step.Id, step.Dependencies, step.Output, null))));
        }
        return ScrollingPage(panels.ToArray());
    }

    private FrameworkElement RenderWorks()
    {
        var works = snapshot!.Works;
        return ScrollingPage(Header("作品", $"{works.Count} 部作品"),
            works.Count == 0 ? EmptyState("还没有作品", "正式长篇、短篇和已登记作品会自动出现在这里。")
                : Section("书目", works.Select(work => Row(work.Title, Relative(work.Path), "\uE82D",
                    () => Navigate(new Route("work", work.Id)), work.Kind))));
    }

    private FrameworkElement RenderWork(WorkEntry work)
    {
        var related = snapshot!.Scenarios.SelectMany(scene => scene.Tasks)
            .Where(task => FindRelatedWork(task.WorkId) == work).ToArray();
        var panels = new List<FrameworkElement>
        {
            Header(work.Title, $"{work.Kind}  /  {Relative(work.Path)}",
                Action("浏览作品文件", () => Browse(work.Path, work.Title)))
        };
        AddWorkArtifactSections(panels, work);
        panels.Add(related.Length == 0 ? EmptyState("还没有关联任务", "绑定此作品的写作、审稿和改编任务会在这里显示。")
            : Section($"关联任务 · {related.Length}", related.Select(TaskRow)));
        return ScrollingPage(panels.ToArray());
    }

    private WorkEntry? FindRelatedWork(string? id)
    {
        if (string.IsNullOrWhiteSpace(id) || snapshot is null)
        {
            return null;
        }
        var canonicalPath = id.Replace('\\', '/');
        return snapshot.Works.FirstOrDefault(work => SamePath(work.Id, id))
            ?? snapshot.Works.FirstOrDefault(work => SamePath(Relative(work.Path).Replace('\\', '/'), canonicalPath));
    }

    private FrameworkElement RenderTask(TaskEntry task)
    {
        var scene = snapshot!.Scenarios.First(item => item.Id == task.ScenarioId);
        var buttons = new List<Button> { Action("浏览任务文件", () => Browse(task.Path, task.Title)) };
        var brief = Path.Combine(task.Path, "brief.md");
        if (ProjectFiles.IsSafe(root, brief))
        {
            buttons.Add(Action("阅读简报", () => Browse(task.Path, task.Title, brief, false)));
        }
        string detail = $"{scene.Title}  /  {task.Id}";
        var work = FindRelatedWork(task.WorkId);
        if (work is not null)
        {
            if (!string.Equals(task.Title, work.Title, StringComparison.Ordinal))
            {
                detail = $"{detail}  /  {work.Title}";
            }
            buttons.Add(Action("查看关联作品", () => Navigate(new Route("work", work.Id))));
        }
        var summary = new StackPanel { Orientation = Orientation.Horizontal };
        summary.Children.Add(Badge(task.Status, true));
        if (!string.IsNullOrWhiteSpace(task.UpdatedAt))
        {
            var time = Label($"更新于 {FormatTime(task.UpdatedAt)}", 12, Muted);
            time.Margin = new Thickness(10, 0, 0, 0);
            time.VerticalAlignment = VerticalAlignment.Center;
            summary.Children.Add(time);
        }
        var rows = new List<FrameworkElement>();
        var seenOutputs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        string? UniqueOutput(string? output, string? declared = null)
        {
            if (output is null)
            {
                return declared;
            }
            return seenOutputs.Add(output) ? output : null;
        }
        var definitions = task.WorkflowSteps;
        foreach (var step in definitions)
        {
            var state = task.Steps.FirstOrDefault(item => item.Id == step.Id);
            rows.Add(StepRow(step.Title, step.Id, step.Dependencies, UniqueOutput(state?.Output, step.Output),
                state?.Status, task, state?.Note));
        }
        foreach (var step in task.Steps.Where(item => definitions.All(definition => definition.Id != item.Id)))
        {
            rows.Add(StepRow(step.Id, step.Id, Array.Empty<string>(), UniqueOutput(step.Output), step.Status, task, step.Note));
        }
        var panels = new List<FrameworkElement> { Header(task.Title, detail, buttons.ToArray()), TaskProgress(summary, task) };
        if (string.IsNullOrWhiteSpace(task.WorkId) && task.WorkBinding == "required")
        {
            panels.Add(EmptyState("尚未关联作品",
                "该工作流要求在 task.json 中登记 work_id；关联前，正文、设定和大纲不会显示。"));
        }
        else if (!string.IsNullOrWhiteSpace(task.WorkId) && work is null)
        {
            panels.Add(EmptyState("关联作品无法读取",
                $"task.json 登记的 work_id 为 {task.WorkId}，但工作区中没有唯一匹配的作品。"));
        }
        AddTaskArtifactSections(panels, task, work);
        panels.Add(rows.Count == 0 ? EmptyState("暂无步骤记录", "已登记的步骤和产物将在这里显示。")
            : Section("任务步骤", rows));
        return ScrollingPage(panels.ToArray());
    }

    private static FrameworkElement TaskProgress(StackPanel summary, TaskEntry task)
    {
        if (task.Steps.Count == 0)
        {
            return summary;
        }
        var completed = task.Steps.Count(step => DisplayStatus(step.Status) == "已验收");
        var progress = new DockPanel();
        var score = Label($"{completed} / {task.Steps.Count} 步已验收", 12, Muted);
        score.Margin = new Thickness(10, 0, 0, 0);
        DockPanel.SetDock(score, Dock.Right);
        progress.Children.Add(score);
        var bar = new ProgressBar
        {
            Value = completed,
            Maximum = task.Steps.Count,
            Height = 6,
            Background = Pale,
            Foreground = Accent,
            BorderThickness = new Thickness(0)
        };
        System.Windows.Automation.AutomationProperties.SetName(bar, "步骤验收进度");
        progress.Children.Add(bar);
        progress.Width = 248;
        progress.HorizontalAlignment = HorizontalAlignment.Right;
        var line = new DockPanel();
        DockPanel.SetDock(progress, Dock.Right);
        line.Children.Add(progress);
        line.Children.Add(summary);
        return Card(line, new Thickness(13, 10, 13, 10));
    }

    private FrameworkElement RenderTasks()
    {
        var scenes = snapshot!.Scenarios.Where(scene => scene.Tasks.Count > 0).ToArray();
        var count = scenes.Sum(scene => scene.Tasks.Count);
        var panels = new List<FrameworkElement> { Header("全部任务", $"{count} 个任务") };
        if (count == 0)
        {
            panels.Add(EmptyState("还没有任务", "工作流下的新任务会在这里按场景汇总。"));
        }
        panels.AddRange(scenes.Select(scene => Section(scene.Title, scene.Tasks.Select(TaskRow))));
        return ScrollingPage(panels.ToArray());
    }

    private FrameworkElement RenderAssets(string title, string detail, IReadOnlyList<AssetEntry> assets) =>
        ScrollingPage(Header(title, detail), assets.Count == 0
            ? EmptyState("暂无可查看内容", "项目加入相应资料后，此处会自动更新。")
            : Section($"文件与目录 · {assets.Count}", assets.Select(AssetRow)));

    private FrameworkElement RenderSearch(string query)
    {
        var data = snapshot!;
        var hits = new List<SearchHit>();
        foreach (var work in data.Works)
        {
            hits.Add(new SearchHit(work.Title, $"{work.Kind} · {Relative(work.Path)}", "\uE82D", new Route("work", work.Id)));
        }
        foreach (var scene in data.Scenarios)
        {
            hits.Add(new SearchHit(scene.Title, $"工作流 · {scene.Id}", "\uE9F3", new Route("scene", scene.Id)));
            hits.AddRange(scene.Tasks.Select(task => new SearchHit(task.Title, $"{scene.Title} · {task.Id} · {DisplayStatus(task.Status)}",
                "\uE9D5", new Route("task", task.Path))));
        }
        hits.AddRange(data.Library.Concat(data.Documents).Select(asset =>
            new SearchHit(asset.Title, $"{asset.Kind} · {Relative(asset.Path)}", "\uE8A5", AssetRoute(asset))));
        var matches = hits.Where(hit => hit.Title.Contains(query, StringComparison.OrdinalIgnoreCase)
                || hit.Detail.Contains(query, StringComparison.OrdinalIgnoreCase) || hit.Route.Key?.Contains(query, StringComparison.OrdinalIgnoreCase) == true)
            .OrderByDescending(hit => hit.Title.StartsWith(query, StringComparison.OrdinalIgnoreCase)).ToArray();
        return ScrollingPage(Header("搜索结果", $"“{query}” · {matches.Length} 项匹配"),
            matches.Length == 0 ? EmptyState("没有匹配的内容", "可以尝试书名、任务编号或文件名。")
                : Section("匹配项目", matches.Take(150).Select(item => Row(item.Title, item.Detail, item.Icon, () => Navigate(item.Route)))),
            matches.Length > 150 ? Label("显示前 150 项。可缩小搜索范围。", 12, Muted) : new Border());
    }

    private FrameworkElement TaskRow(TaskEntry task)
    {
        string detail = task.Id;
        if (!string.IsNullOrWhiteSpace(task.UpdatedAt))
        {
            detail += $"  ·  {FormatTime(task.UpdatedAt)}";
        }
        return Row(task.Title, detail, "\uE9D5", () => Navigate(new Route("task", task.Path)), task.Status);
    }

    private FrameworkElement AssetRow(AssetEntry asset) => Row(asset.Title, Relative(asset.Path), "\uE8A5",
        () => Navigate(AssetRoute(asset)), asset.Kind);

    private static Route AssetRoute(AssetEntry asset) =>
        Directory.Exists(asset.Path)
            ? new Route("files", asset.Path, asset.Path, asset.Title)
            : new Route("files", Path.GetDirectoryName(asset.Path) ?? asset.Path, asset.Path, asset.Title);

    private FrameworkElement StepRow(string title, string id, IReadOnlyList<string> dependencies, string? output, string? state,
        TaskEntry? task = null, string? note = null)
    {
        var panel = new DockPanel { Margin = new Thickness(9, 9, 9, 9) };
        if (!string.IsNullOrWhiteSpace(state))
        {
            var badge = Badge(state, true);
            badge.VerticalAlignment = VerticalAlignment.Center;
            DockPanel.SetDock(badge, Dock.Right);
            panel.Children.Add(badge);
        }
        var marker = Badge(id);
        marker.Margin = new Thickness(0, 0, 10, 0);
        marker.VerticalAlignment = VerticalAlignment.Top;
        DockPanel.SetDock(marker, Dock.Left);
        panel.Children.Add(marker);
        var lines = new StackPanel();
        lines.Children.Add(Label(title, 14, Ink, FontWeights.SemiBold));
        if (dependencies.Count > 0)
        {
            lines.Children.Add(Label($"依赖 {string.Join("、", dependencies)}", 12, Muted));
        }
        if (!string.IsNullOrWhiteSpace(note))
        {
            var summary = Label(note, 13, Ink);
            summary.Margin = new Thickness(0, 4, 0, 0);
            lines.Children.Add(summary);
        }
        if (!string.IsNullOrWhiteSpace(output))
        {
            var relative = output;
            var target = task is null ? null : FindOutput(task.Path, relative);
            if (target is not null && task is not null)
            {
                var open = Action(Path.GetFileName(target), () => Browse(task.Path, task.Title, target, false));
                open.ToolTip = relative;
                open.HorizontalAlignment = HorizontalAlignment.Left;
                open.Margin = new Thickness(0, 5, 0, 0);
                lines.Children.Add(open);
            }
            else
            {
                lines.Children.Add(Label(relative, 12, Muted));
            }
        }
        panel.Children.Add(lines);
        return panel;
    }

    private static string FormatTime(string value) => DateTimeOffset.TryParse(value, out var date)
        ? date.ToLocalTime().ToString("yyyy-MM-dd HH:mm") : value;

    private string Relative(string path) => Path.GetRelativePath(root, path);

    private static bool SamePath(string? left, string? right) =>
        string.Equals(left, right, StringComparison.OrdinalIgnoreCase);

    internal void ShowForVerification(string mode)
    {
        if (mode == "document" && snapshot?.Documents.FirstOrDefault() is { } document)
        {
            Navigate(AssetRoute(document));
        }
        else if (mode == "scene" && snapshot?.Scenarios.FirstOrDefault() is { } scene)
        {
            Navigate(new Route("scene", scene.Id));
        }
        else if (mode == "task" && snapshot?.Scenarios.SelectMany(scene => scene.Tasks).FirstOrDefault() is { } task)
        {
            Navigate(new Route("task", task.Path));
        }
        else if (mode == "results" && snapshot?.Scenarios.SelectMany(scene => scene.Tasks).FirstOrDefault() is { } resultTask)
        {
            Browse(resultTask.Path, resultTask.Title);
        }
    }
}
