using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media;

namespace NovelViewer;

public partial class MainWindow
{
    private static Brush Paint(string value)
    {
        var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(value));
        brush.Freeze();
        return brush;
    }

    private static TextBlock Label(string text, double size = 14, Brush? color = null,
        FontWeight? weight = null, bool trim = false) =>
        new()
        {
            Text = text,
            FontSize = size,
            Foreground = color ?? Ink,
            FontWeight = weight ?? FontWeights.Normal,
            TextWrapping = trim ? TextWrapping.NoWrap : TextWrapping.Wrap,
            TextTrimming = trim ? TextTrimming.CharacterEllipsis : TextTrimming.None
        };

    private static TextBlock Glyph(string value, Brush color, double size = 14) =>
        new()
        {
            Text = value,
            FontFamily = new FontFamily("Segoe MDL2 Assets"),
            Foreground = color,
            FontSize = size,
            VerticalAlignment = VerticalAlignment.Center
        };

    private Button ButtonFor(object content, string label, Action action, string style)
    {
        var button = new Button
        {
            Style = (Style)FindResource(style),
            Content = content
        };
        AutomationProperties.SetName(button, label);
        button.Click += (_, _) => action();
        return button;
    }

    private Button Action(string text, Action action) => ButtonFor(text, text, action, "Action");

    private FrameworkElement Header(string title, string? description = null, params Button[] actions)
    {
        var frame = new DockPanel { LastChildFill = true };
        if (actions.Length > 0)
        {
            var tools = new StackPanel { Orientation = Orientation.Horizontal, VerticalAlignment = VerticalAlignment.Top };
            foreach (var button in actions)
            {
                button.Margin = new Thickness(8, 1, 0, 0);
                tools.Children.Add(button);
            }
            DockPanel.SetDock(tools, Dock.Right);
            frame.Children.Add(tools);
        }
        var lines = new StackPanel();
        lines.Children.Add(Label(title, 28, Ink, FontWeights.Bold));
        if (!string.IsNullOrWhiteSpace(description))
        {
            var subtitle = Label(description, 13, Muted, trim: true);
            subtitle.ToolTip = description;
            subtitle.Margin = new Thickness(0, 5, 0, 0);
            lines.Children.Add(subtitle);
        }
        frame.Children.Add(lines);
        return frame;
    }

    private static Border Card(UIElement child, Thickness padding) => new()
    {
        Background = Brushes.White,
        BorderBrush = Line,
        BorderThickness = new Thickness(1),
        CornerRadius = new CornerRadius(12),
        Padding = padding,
        Child = child
    };

    private static FrameworkElement ScrollingPage(params FrameworkElement[] content)
    {
        var rows = new StackPanel { Margin = new Thickness(24, 21, 24, 24), MaxWidth = 1250 };
        foreach (var element in content)
        {
            rows.Children.Add(element);
            rows.Children.Add(new Border { Height = 14 });
        }
        return new ScrollViewer
        {
            VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
            Content = rows
        };
    }

    private static FrameworkElement EmptyState(string heading, string detail)
    {
        var message = new StackPanel();
        message.Children.Add(Label(heading, 16, Ink, FontWeights.SemiBold));
        var body = Label(detail, 13, Muted);
        body.Margin = new Thickness(0, 6, 0, 0);
        message.Children.Add(body);
        return Card(message, new Thickness(17, 15, 17, 16));
    }

    private static FrameworkElement Section(string title, IEnumerable<FrameworkElement> rows)
    {
        var table = new StackPanel();
        var heading = Label(title, 16, Ink, FontWeights.SemiBold);
        heading.Margin = new Thickness(11, 6, 11, 8);
        table.Children.Add(heading);
        foreach (var row in rows)
        {
            table.Children.Add(new Border { Background = Line, Height = 1, Margin = new Thickness(10, 0, 10, 0) });
            table.Children.Add(row);
        }
        return Card(table, new Thickness(7, 9, 7, 7));
    }

    private FrameworkElement Metric(string name, int count, string icon, Action select)
    {
        var digit = Label(count.ToString("N0"), 28, Ink, FontWeights.Bold);
        var symbol = Glyph(icon, Accent, 15);
        var badge = new Border
        {
            Background = Pale,
            CornerRadius = new CornerRadius(8),
            Padding = new Thickness(8),
            Child = symbol,
            HorizontalAlignment = HorizontalAlignment.Right,
            VerticalAlignment = VerticalAlignment.Top
        };
        DockPanel.SetDock(badge, Dock.Right);
        var lines = new StackPanel();
        lines.Children.Add(digit);
        lines.Children.Add(Label(name, 12, Muted));
        var metric = new DockPanel();
        metric.Children.Add(badge);
        metric.Children.Add(lines);
        var button = ButtonFor(metric, $"{name}，{count}", select, "Action");
        button.HorizontalContentAlignment = HorizontalAlignment.Stretch;
        button.Padding = new Thickness(14, 11, 14, 12);
        return button;
    }

    private FrameworkElement Row(string title, string info, string icon, Action select, string? trailing = null)
    {
        var row = new DockPanel();
        var arrow = Glyph("\uE76C", Muted, 11);
        arrow.Margin = new Thickness(12, 0, 1, 0);
        DockPanel.SetDock(arrow, Dock.Right);
        row.Children.Add(arrow);
        if (!string.IsNullOrWhiteSpace(trailing))
        {
            var badge = Badge(trailing, true);
            badge.VerticalAlignment = VerticalAlignment.Center;
            DockPanel.SetDock(badge, Dock.Right);
            row.Children.Add(badge);
        }

        var tile = new Border
        {
            Background = Pale,
            CornerRadius = new CornerRadius(8),
            Width = 33,
            Height = 33,
            Margin = new Thickness(0, 0, 11, 0),
            Child = Glyph(icon, Accent)
        };
        ((TextBlock)tile.Child).HorizontalAlignment = HorizontalAlignment.Center;
        DockPanel.SetDock(tile, Dock.Left);
        row.Children.Add(tile);

        var labels = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
        labels.Children.Add(Label(title, 14, Ink, FontWeights.SemiBold, trim: true));
        if (!string.IsNullOrWhiteSpace(info))
        {
            labels.Children.Add(Label(info, 12, Muted, trim: true));
        }
        row.Children.Add(labels);
        var button = ButtonFor(row, title, select, "RowAction");
        button.ToolTip = title;
        return button;
    }

    private static string DisplayStatus(string state) => state switch
    {
        "pending" or "draft" => "待开始",
        "running" or "in_progress" => "进行中",
        "waiting" or "blocked" => "等待输入",
        "completed" or "accepted" or "done" => "已验收",
        "failed" => "失败",
        "needs_review" or "stale" => "需复核",
        "archived" => "已归档",
        "unrecorded" or "unknown" or "" => "未登记",
        _ => state
    };

    private static Border Badge(string value, bool status = false)
    {
        var text = status ? DisplayStatus(value) : value;
        var (background, foreground) = text switch
        {
            "已验收" => (Paint("#E4F3E8"), Paint("#23633F")),
            "进行中" => (Paint("#E8F0FF"), Paint("#304F89")),
            "等待输入" or "需复核" => (Paint("#FBF1DB"), Paint("#7A531A")),
            "失败" => (Paint("#FDEBE5"), Paint("#8C342A")),
            _ => (Pale, Accent)
        };
        var label = Label(text, 11, foreground, FontWeights.SemiBold, trim: true);
        label.MaxWidth = 164;
        return new Border
        {
            Background = background,
            CornerRadius = new CornerRadius(6),
            Padding = new Thickness(8, 4, 8, 4),
            Child = label,
            MaxWidth = 180
        };
    }
}
