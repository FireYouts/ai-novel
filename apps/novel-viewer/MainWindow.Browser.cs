using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;

namespace NovelViewer;

public partial class MainWindow
{
    private static readonly HashSet<string> ExternalExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".md", ".markdown", ".txt", ".json", ".jsonl", ".csv", ".tsv", ".yaml", ".yml", ".toml",
        ".html", ".htm",
        ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".pdf", ".docx",
        ".xlsx", ".pptx", ".mp3", ".wav", ".flac", ".mp4", ".webm", ".mov", ".srt"
    };

    private void Browse(string origin, string title, string? path = null, bool openDefault = true)
    {
        if (path is null && openDefault)
        {
            path = ProjectFiles.List(root, origin).FirstOrDefault(item =>
                !item.IsDirectory && item.Name.Equals("brief.md", StringComparison.OrdinalIgnoreCase))?.Path;
        }
        Navigate(new Route("files", origin, path ?? origin, title));
    }

    private FrameworkElement RenderBrowser(Route route)
    {
        var origin = route.Key!;
        var location = route.Location ?? origin;
        if (!ProjectFiles.IsSafe(root, origin))
        {
            return ScrollingPage(Header("文件目录不可用", Relative(origin)),
                EmptyState("无法访问此目录", "检查项目内容是否已移动或删除。"));
        }

        var directory = Directory.Exists(location) ? location : Path.GetDirectoryName(location) ?? origin;
        if (!Within(origin, directory) || !ProjectFiles.IsSafe(root, directory))
        {
            directory = origin;
        }
        var entries = ProjectFiles.List(root, directory);
        var folder = directory;
        var parent = Path.GetDirectoryName(folder);
        var topActions = new List<Button>();
        if (parent is not null && !SamePath(folder, origin) && Within(origin, parent))
        {
            topActions.Add(Action("上一级", () => Navigate(route with { Location = parent })));
        }
        topActions.Add(Action("打开所在文件夹", () => OpenLocal(folder)));

        var layout = new Grid { Margin = new Thickness(24, 21, 24, 19) };
        layout.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        layout.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
        var heading = Header(route.Title ?? "项目文件", Relative(folder), topActions.ToArray());
        heading.Margin = new Thickness(0, 0, 0, 14);
        layout.Children.Add(heading);

        var body = new Grid();
        body.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(285), MinWidth = 198 });
        body.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(10) });
        body.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star), MinWidth = 260 });
        Grid.SetRow(body, 1);
        layout.Children.Add(body);
        var splitter = new GridSplitter
        {
            Width = 7,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Stretch,
            Background = Brushes.Transparent,
            ResizeDirection = GridResizeDirection.Columns,
            ResizeBehavior = GridResizeBehavior.PreviousAndNext
        };
        Grid.SetColumn(splitter, 1);
        body.Children.Add(splitter);
        var browserItems = new ListBox
        {
            ItemsSource = entries,
            ItemTemplate = (DataTemplate)FindResource("BrowserEntryTemplate"),
            ItemContainerStyle = (Style)FindResource("BrowserItem"),
            BorderThickness = new Thickness(0),
            Padding = new Thickness(1, 0, 2, 4),
            Background = Brushes.Transparent
        };
        AutomationProperties.SetName(browserItems, "当前目录的文件和文件夹");
        ScrollViewer.SetHorizontalScrollBarVisibility(browserItems, ScrollBarVisibility.Disabled);
        ScrollViewer.SetCanContentScroll(browserItems, true);
        VirtualizingPanel.SetIsVirtualizing(browserItems, true);
        VirtualizingPanel.SetVirtualizationMode(browserItems, VirtualizationMode.Recycling);
        var pane = new DockPanel();
        var count = Label($"目录内容 · {entries.Count}", 13, Ink, FontWeights.SemiBold);
        count.Margin = new Thickness(9, 8, 5, 8);
        DockPanel.SetDock(count, Dock.Top);
        pane.Children.Add(count);
        if (entries.Count > 0)
        {
            if (entries.Any(entry => entry.IsDirectory))
            {
                var instruction = Label("双击进入文件夹", 11, Muted);
                instruction.Margin = new Thickness(9, 4, 5, 6);
                DockPanel.SetDock(instruction, Dock.Bottom);
                pane.Children.Add(instruction);
            }
            pane.Children.Add(browserItems);
        }
        else
        {
            var empty = Label("此目录没有可浏览的文件。", 12, Muted);
            empty.Margin = new Thickness(9, 8, 5, 5);
            pane.Children.Add(empty);
        }
        body.Children.Add(Card(pane, new Thickness(5)));

        var previewFrame = new DockPanel();
        var previewHeader = new DockPanel { Margin = new Thickness(11, 5, 7, 8) };
        DockPanel.SetDock(previewHeader, Dock.Top);
        previewFrame.Children.Add(previewHeader);
        var previewTitle = Label("文件预览", 13, Ink, FontWeights.SemiBold, trim: true);
        previewTitle.VerticalAlignment = VerticalAlignment.Center;
        var openFile = Action("用系统应用打开", () =>
        {
            if (browserItems.SelectedItem is BrowserEntry entry && CanOpen(entry))
            {
                OpenLocal(entry.Path);
            }
        });
        openFile.Visibility = Visibility.Collapsed;
        DockPanel.SetDock(openFile, Dock.Right);
        previewHeader.Children.Add(openFile);
        previewHeader.Children.Add(previewTitle);
        var separator = new Border { Height = 1, Background = Line, Margin = new Thickness(5, 0, 5, 0) };
        DockPanel.SetDock(separator, Dock.Top);
        previewFrame.Children.Add(separator);
        var reader = new ContentControl { HorizontalContentAlignment = HorizontalAlignment.Stretch, VerticalContentAlignment = VerticalAlignment.Stretch };
        previewFrame.Children.Add(reader);
        var previewCard = Card(previewFrame, new Thickness(5));
        Grid.SetColumn(previewCard, 2);
        body.Children.Add(previewCard);

        void OpenDirectory(BrowserEntry entry)
        {
            if (entry.IsDirectory && Within(origin, entry.Path) && ProjectFiles.IsSafe(root, entry.Path))
            {
                Navigate(route with { Location = entry.Path });
            }
        }

        void ShowSelected()
        {
            openFile.Visibility = Visibility.Collapsed;
            if (browserItems.SelectedItem is not BrowserEntry entry || !ProjectFiles.IsSafe(root, entry.Path))
            {
                previewTitle.Text = "文件预览";
                reader.Content = BrowserMessage("选择一个文件", "选中文稿、数据文件或图片即可在此预览。");
                return;
            }

            previewTitle.Text = entry.Name;
            previewTitle.ToolTip = entry.Name;
            if (entry.IsDirectory)
            {
                reader.Content = BrowserMessage(entry.Name, entry.Category, Action("进入文件夹", () => OpenDirectory(entry)));
                return;
            }

            current = current with { Location = entry.Path };
            openFile.Visibility = CanOpen(entry) ? Visibility.Visible : Visibility.Collapsed;
            var preview = new FilePreview();
            preview.Show(entry.Path);
            reader.Content = preview;
        }

        browserItems.SelectionChanged += (_, _) => ShowSelected();
        browserItems.MouseDoubleClick += (_, _) =>
        {
            if (browserItems.SelectedItem is BrowserEntry entry)
            {
                OpenDirectory(entry);
            }
        };
        browserItems.KeyDown += (_, eventArgs) =>
        {
            if (eventArgs.Key == Key.Enter && browserItems.SelectedItem is BrowserEntry entry && entry.IsDirectory)
            {
                eventArgs.Handled = true;
                OpenDirectory(entry);
            }
        };

        var requested = entries.FirstOrDefault(entry => !entry.IsDirectory && SamePath(entry.Path, location));
        if (requested is not null)
        {
            browserItems.SelectedItem = requested;
        }
        else
        {
            ShowSelected();
        }
        return layout;
    }

    private static FrameworkElement BrowserMessage(string title, string message, Button? action = null)
    {
        var content = new StackPanel
        {
            Margin = new Thickness(25),
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center
        };
        var heading = Label(title, 18, Ink, FontWeights.SemiBold);
        heading.TextAlignment = TextAlignment.Center;
        content.Children.Add(heading);
        var body = Label(message, 13, Muted);
        body.Margin = new Thickness(0, 7, 0, 0);
        body.TextAlignment = TextAlignment.Center;
        content.Children.Add(body);
        if (action is not null)
        {
            action.HorizontalAlignment = HorizontalAlignment.Center;
            action.Margin = new Thickness(0, 13, 0, 0);
            content.Children.Add(action);
        }
        return content;
    }

    private static bool Within(string directory, string path)
    {
        var relative = Path.GetRelativePath(directory, path);
        return !Path.IsPathRooted(relative) && relative != ".." &&
               !relative.StartsWith($"..{Path.DirectorySeparatorChar}", StringComparison.Ordinal);
    }

    private static bool CanOpen(BrowserEntry entry) => !entry.IsDirectory && ExternalExtensions.Contains(Path.GetExtension(entry.Path));

    private string? FindOutput(string directory, string relative)
    {
        if (Path.IsPathRooted(relative))
        {
            return null;
        }
        foreach (var folder in new[] { "", "results", "conclusions", "exports" })
        {
            var candidate = Path.Combine(directory, folder, relative);
            if (ProjectFiles.IsSafe(root, candidate) && Within(directory, candidate))
            {
                return candidate;
            }
        }
        return null;
    }

    private void OpenLocal(string path)
    {
        if (!ProjectFiles.IsSafe(root, path))
        {
            return;
        }
        try
        {
            Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
        }
        catch (Exception exception) when (exception is System.ComponentModel.Win32Exception or InvalidOperationException)
        {
            MessageBox.Show(this, "无法使用系统应用打开该文件或文件夹。", "打开失败", MessageBoxButton.OK, MessageBoxImage.Information);
        }
    }
}
