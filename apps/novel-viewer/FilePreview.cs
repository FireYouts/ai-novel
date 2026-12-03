using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace NovelViewer;

public sealed class FilePreview : UserControl
{
    private const int PreviewCharacters = 180_000;
    private const long MaximumImageBytes = 48 * 1024 * 1024;
    private const int MaximumRenderDimension = 1800;

    private static readonly FontFamily BodyFont = new("Microsoft YaHei UI, Segoe UI");
    private static readonly FontFamily MonoFont = new("Consolas, Microsoft YaHei UI");
    private static readonly Brush Ink = BrushFrom("#182A28");
    private static readonly Brush Muted = BrushFrom("#526561");
    private static readonly Brush Accent = BrushFrom("#176C5B");
    private static readonly Brush Rule = BrushFrom("#D8E3DF");
    private static readonly Brush Tint = BrushFrom("#EEF5F2");
    private static readonly Brush CodeBackground = BrushFrom("#F4F6F4");

    private static readonly HashSet<string> TextFormats = new(StringComparer.OrdinalIgnoreCase)
    {
        ".txt", ".md", ".markdown", ".mdown", ".json", ".jsonl", ".ndjson", ".yaml", ".yml",
        ".csv", ".tsv", ".toml", ".ini", ".xml", ".html", ".htm", ".log", ".rst", ".text",
        ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".css", ".ps1", ".bat", ".cmd", ".sh",
        ".cs", ".csproj", ".xaml", ".sql", ".srt", ".vtt"
    };

    private static readonly HashSet<string> ImageFormats = new(StringComparer.OrdinalIgnoreCase)
    {
        ".png", ".jpg", ".jpeg", ".jpe", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".ico"
    };

    private static readonly Regex Heading = new(@"^ {0,3}(#{1,6})[ \t]+(.*)$");
    private static readonly Regex ShortStorySection = new(
        @"^ {0,3}(?:(?:###)?(?<title>[0-9]+\.)|###(?<title>第[0-9〇零一二两三四五六七八九十百千万]+[章节]))[ \t]*$");
    private static readonly Regex EpisodeHeading = new(@"^ {0,3}#[ \t]+EP[0-9]+(?:[ \t]+\S|[ \t]*$)");
    private static readonly Regex SceneHeading = new(@"^ {0,3}##[ \t]+场[ \t]*[0-9]+-[0-9]+(?:[ \t]|$)");
    private static readonly Regex Dialogue = new(
        @"^(?<speaker>[\p{L}\p{N}_·-]{1,24})(?:\([^()\r\n]*\)|（[^（）\r\n]*）)?[：:]");
    private static readonly Regex Fence = new(@"^ {0,3}(?<fence>\x60{3,}|~{3,})");
    private static readonly Regex Bullet = new(@"^ {0,3}(?:(?<ordered>\d{1,9})[.)]|[-+*])[ \t]+(?<item>.+)$");
    private static readonly Regex Quoted = new(@"^ {0,3}>[ \t]?(?<body>.*)$");
    private static readonly Regex Divider = new(@"^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$");
    private static readonly Regex TableRule = new(@"^:?-{3,}:?$");
    private static readonly Regex InlineMarkup = new(
        @"(?<image>!)?\[(?<label>[^\]\r\n]+)\]\((?<target>[^()\r\n]*(?:\([^()\r\n]*\)[^()\r\n]*)*)\)|" +
        @"(?<delimiter>\x60+)(?<code>[^\r\n]+?)\k<delimiter>|" +
        @"\*\*(?<bold>[^*\r\n]+)\*\*|__(?<bold>[^_\r\n]+)__|" +
        @"(?<!\w)\*(?<italic>[^*\r\n]+)\*(?!\w)|(?<!\w)_(?<italic>[^_\r\n]+)_(?!\w)|" +
        @"~~(?<strike>[^~\r\n]+)~~|\\(?<escaped>[\\\x60*_{}\[\]()#+\-.!>|~])",
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(300));

    public FilePreview()
    {
        Background = Brushes.White;
        HorizontalContentAlignment = HorizontalAlignment.Stretch;
        VerticalContentAlignment = VerticalAlignment.Stretch;
    }

    public void Show(string path)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            Content = null;
            return;
        }

        try
        {
            var file = new FileInfo(path);
            if (!file.Exists)
            {
                Content = Notice(file.Name, "找不到这个文件。刷新工作区后可以重新选择。");
                return;
            }

            var extension = file.Extension;
            if (extension.Equals(".html", StringComparison.OrdinalIgnoreCase) ||
                extension.Equals(".htm", StringComparison.OrdinalIgnoreCase))
            {
                Content = new HtmlPreview(file.FullName);
                return;
            }

            if (ImageFormats.Contains(extension))
            {
                Content = file.Length > MaximumImageBytes
                    ? Notice(file.Name, "图片超过内置预览大小。可通过默认应用打开。")
                    : ShowImage(file);
                return;
            }

            if (!TextFormats.Contains(extension) && extension.Length > 0)
            {
                Content = Notice(file.Name, "可通过默认应用查看这种格式。");
                return;
            }

            var (contents, truncated) = ReadText(file);
            if (contents.Contains('\0'))
            {
                Content = Notice(file.Name, "可通过默认应用查看这个文件。");
                return;
            }

            var preserveProse = file.Name.Equals("正文.md", StringComparison.OrdinalIgnoreCase);
            Content = extension.ToLowerInvariant() is ".md" or ".markdown" or ".mdown"
                ? Markdown(contents, truncated, preserveProse)
                : PlainText(contents, truncated);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or NotSupportedException or ArgumentException or InvalidOperationException
            or FormatException or COMException)
        {
            Content = Notice(Path.GetFileName(path), "文件暂时无法预览。可检查文件是否仍在项目目录中，或通过默认应用打开。");
        }
    }

    private static (string Text, bool Truncated) ReadText(FileInfo file)
    {
        using var stream = OpenFile(file);
        try
        {
            return ReadText(stream, new UTF8Encoding(false, true));
        }
        catch (DecoderFallbackException)
        {
            stream.Position = 0;
            var encoding = CodePagesEncodingProvider.Instance.GetEncoding(54936) ?? Encoding.Latin1;
            return ReadText(stream, encoding);
        }
    }

    private static (string Text, bool Truncated) ReadText(Stream stream, Encoding encoding)
    {
        using var reader = new StreamReader(stream, encoding, true, leaveOpen: true);
        var buffer = new char[PreviewCharacters + 1];
        var length = reader.ReadBlock(buffer);
        var truncated = length > PreviewCharacters;
        var visibleLength = Math.Min(length, PreviewCharacters);
        if (truncated && char.IsHighSurrogate(buffer[visibleLength - 1]))
            visibleLength--;

        return (new string(buffer, 0, visibleLength), truncated);
    }

    private static FileStream OpenFile(FileInfo file) =>
        file.Open(FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);

    private static UIElement ShowImage(FileInfo file)
    {
        using var stream = OpenFile(file);
        var metadata = BitmapDecoder.Create(stream, BitmapCreateOptions.DelayCreation, BitmapCacheOption.None);
        var frame = metadata.Frames[0];
        var width = frame.PixelWidth;
        var height = frame.PixelHeight;

        stream.Position = 0;
        var bitmap = new BitmapImage();
        bitmap.BeginInit();
        bitmap.CacheOption = BitmapCacheOption.OnLoad;
        bitmap.StreamSource = stream;
        if (width >= height && width > MaximumRenderDimension)
            bitmap.DecodePixelWidth = MaximumRenderDimension;
        else if (height > MaximumRenderDimension)
            bitmap.DecodePixelHeight = MaximumRenderDimension;
        bitmap.EndInit();
        bitmap.Freeze();

        return new ScrollViewer
        {
            Background = CodeBackground,
            VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
            Content = new Image
            {
                Source = bitmap,
                MaxWidth = 1200,
                Margin = new Thickness(24),
                Stretch = Stretch.Uniform,
                StretchDirection = StretchDirection.DownOnly,
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Top
            }
        };
    }

    private static UIElement PlainText(string contents, bool truncated)
    {
        var layout = new DockPanel();
        if (truncated)
        {
            var notice = new TextBlock
            {
                Text = "已显示前 18 万字。通过默认应用可查看余下内容。",
                Background = Tint,
                Foreground = Accent,
                FontSize = 12,
                Padding = new Thickness(24, 8, 24, 8)
            };
            DockPanel.SetDock(notice, Dock.Top);
            layout.Children.Add(notice);
        }

        layout.Children.Add(new TextBox
        {
            Text = contents,
            IsReadOnly = true,
            IsUndoEnabled = false,
            TextWrapping = TextWrapping.Wrap,
            HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
            VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            BorderThickness = new Thickness(0),
            Padding = new Thickness(24, 18, 24, 22),
            Background = Brushes.White,
            Foreground = Ink,
            FontFamily = MonoFont,
            FontSize = 14
        });
        return layout;
    }

    private static UIElement Markdown(string contents, bool truncated, bool preserveProse)
    {
        var document = new FlowDocument
        {
            FontFamily = BodyFont,
            Foreground = Ink,
            FontSize = 14,
            LineHeight = 24,
            PagePadding = new Thickness(34, 28, 34, 36),
            MaxPageWidth = 1000,
            Background = Brushes.White
        };

        try
        {
            WriteMarkdown(document, contents.ReplaceLineEndings("\n").Split('\n'), preserveProse);
        }
        catch (RegexMatchTimeoutException)
        {
            return PlainText(contents, truncated);
        }

        if (truncated)
        {
            var footnote = Body("已显示前 18 万字。通过默认应用可查看余下内容。");
            footnote.Foreground = Accent;
            footnote.Background = Tint;
            footnote.Padding = new Thickness(12, 5, 12, 5);
            document.Blocks.Add(footnote);
        }

        return new FlowDocumentScrollViewer
        {
            Document = document,
            IsToolBarVisible = false,
            IsSelectionEnabled = true,
            VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
            Background = Brushes.White
        };
    }

    private static void WriteMarkdown(FlowDocument document, string[] lines, bool preserveProse)
    {
        var screenplay = !preserveProse && IsScreenplay(lines);
        var inScene = false;
        var index = 0;
        while (index < lines.Length)
        {
            var line = lines[index];
            if (string.IsNullOrWhiteSpace(line))
            {
                index++;
                continue;
            }

            var fence = Fence.Match(line);
            if (fence.Success)
            {
                document.Blocks.Add(ReadFence(lines, ref index, fence.Groups["fence"].Value));
                continue;
            }

            var heading = Heading.Match(line);
            if (heading.Success)
            {
                inScene = screenplay && SceneHeading.IsMatch(line);
                var title = Title(heading.Groups[2].Value.Trim(), heading.Groups[1].Length);
                if (inScene)
                {
                    title.Margin = new Thickness(0, 17, 0, 8);
                    title.Padding = new Thickness(0, 9, 0, 0);
                    title.BorderBrush = Rule;
                    title.BorderThickness = new Thickness(0, 1, 0, 0);
                }
                document.Blocks.Add(title);
                index++;
                continue;
            }

            if (preserveProse)
            {
                var section = ShortStorySection.Match(line);
                document.Blocks.Add(section.Success ? Title(section.Groups["title"].Value, 3) : Body(line.Trim()));
                index++;
                continue;
            }

            if (inScene)
            {
                document.Blocks.Add(ScreenplayLine(line.Trim()));
                index++;
                continue;
            }

            if (Divider.IsMatch(line))
            {
                document.Blocks.Add(new BlockUIContainer(new Border { Height = 1, Background = Rule })
                {
                    Margin = new Thickness(0, 8, 0, 18)
                });
                index++;
                continue;
            }

            if (IsTable(lines, index))
            {
                document.Blocks.Add(ReadTable(lines, ref index));
                continue;
            }

            if (Quoted.IsMatch(line))
            {
                document.Blocks.Add(ReadQuote(lines, ref index));
                continue;
            }

            if (Bullet.IsMatch(line))
            {
                document.Blocks.Add(ReadList(lines, ref index));
                continue;
            }

            var paragraph = Body();
            while (index < lines.Length)
            {
                var current = lines[index];
                AppendInline(paragraph.Inlines, current.Trim());
                index++;
                if (index >= lines.Length || string.IsNullOrWhiteSpace(lines[index]) || StartsBlock(lines, index))
                    break;

                if (current.EndsWith("  ", StringComparison.Ordinal))
                    paragraph.Inlines.Add(new LineBreak());
                else
                    paragraph.Inlines.Add(new Run(" "));
            }

            document.Blocks.Add(paragraph);
        }
    }

    private static bool IsScreenplay(string[] lines)
    {
        string? fenceMarker = null;
        var hasEpisode = false;
        var inScene = false;
        var hasCast = false;
        var hasTiming = false;

        foreach (var line in lines)
        {
            if (fenceMarker is not null)
            {
                if (IsFenceClosing(line, fenceMarker))
                    fenceMarker = null;
                continue;
            }

            var fence = Fence.Match(line);
            if (fence.Success)
            {
                fenceMarker = fence.Groups["fence"].Value;
                continue;
            }

            var heading = Heading.Match(line);
            if (heading.Success)
            {
                if (heading.Groups[1].Length == 1)
                    hasEpisode = EpisodeHeading.IsMatch(line);
                inScene = hasEpisode && SceneHeading.IsMatch(line);
                hasCast = false;
                hasTiming = false;
                continue;
            }

            if (!inScene)
                continue;

            var content = line.TrimStart();
            hasCast |= content.StartsWith("[在场]", StringComparison.Ordinal);
            hasTiming |= content.StartsWith("[时长]", StringComparison.Ordinal);
            if (hasCast && hasTiming)
                return true;
        }

        return false;
    }

    private static Paragraph ScreenplayLine(string text)
    {
        var paragraph = new Paragraph { Margin = new Thickness(0, 0, 0, 3) };
        var cueEnd = text.StartsWith('[') ? text.IndexOf(']') : -1;
        if (cueEnd is > 1 and <= 16)
        {
            var cue = text[..(cueEnd + 1)];
            paragraph.FontSize = 12;
            paragraph.LineHeight = 20;
            paragraph.Foreground = Muted;
            if (cue is "[在场]" or "[时长]")
            {
                paragraph.Background = Tint;
                paragraph.Padding = new Thickness(8, 1, 8, 1);
                paragraph.Margin = new Thickness(0, 0, 0, cue == "[时长]" ? 7 : 2);
            }
            paragraph.Inlines.Add(new Run(cue) { Foreground = Accent, FontWeight = FontWeights.DemiBold });
            AppendInline(paragraph.Inlines, text[(cueEnd + 1)..]);
            return paragraph;
        }

        if (text.StartsWith('△'))
        {
            paragraph.Foreground = Muted;
            paragraph.Inlines.Add(new Run("△") { Foreground = Accent, FontWeight = FontWeights.DemiBold });
            AppendInline(paragraph.Inlines, text[1..]);
            return paragraph;
        }

        var dialogue = Dialogue.Match(text);
        if (dialogue.Success)
        {
            var speaker = dialogue.Groups["speaker"].Value;
            paragraph.Margin = new Thickness(12, 0, 0, 3);
            paragraph.Inlines.Add(new Run(speaker) { FontWeight = FontWeights.DemiBold });
            AppendInline(paragraph.Inlines, text[speaker.Length..]);
            return paragraph;
        }

        AppendInline(paragraph.Inlines, text);
        return paragraph;
    }

    private static bool StartsBlock(string[] lines, int index) =>
        Heading.IsMatch(lines[index]) || Fence.IsMatch(lines[index]) || Divider.IsMatch(lines[index])
        || Quoted.IsMatch(lines[index]) || Bullet.IsMatch(lines[index]) || IsTable(lines, index);

    private static bool IsFenceClosing(string line, string marker)
    {
        var closing = line.Trim();
        return closing.Length >= marker.Length && closing.All(character => character == marker[0]);
    }

    private static Paragraph ReadFence(string[] lines, ref int index, string marker)
    {
        index++;
        var code = new StringBuilder();
        while (index < lines.Length)
        {
            var line = lines[index++];
            if (IsFenceClosing(line, marker))
                break;
            code.AppendLine(line);
        }

        return new Paragraph(new Run(code.ToString().TrimEnd('\r', '\n')))
        {
            FontFamily = MonoFont,
            FontSize = 13,
            LineHeight = 21,
            Background = CodeBackground,
            Padding = new Thickness(14, 10, 14, 10),
            BorderBrush = Rule,
            BorderThickness = new Thickness(1),
            Margin = new Thickness(0, 4, 0, 16),
            KeepTogether = false
        };
    }

    private static Paragraph Title(string text, int level)
    {
        // Markdown permits closing hashes only when whitespace precedes them.
        text = Regex.Replace(text, @"[ \t]+#+$", string.Empty);
        var paragraph = new Paragraph
        {
            FontSize = level switch { 1 => 30, 2 => 22, 3 => 18, _ => 15 },
            FontWeight = FontWeights.DemiBold,
            Foreground = level == 1 ? Ink : Accent,
            LineHeight = level == 1 ? 41 : level == 2 ? 32 : 27,
            Margin = new Thickness(0, level == 1 ? 4 : 13, 0, level == 1 ? 17 : 8)
        };
        AppendInline(paragraph.Inlines, text);
        return paragraph;
    }

    private static Paragraph ReadQuote(string[] lines, ref int index)
    {
        var quote = Body();
        quote.Background = Tint;
        quote.BorderBrush = Accent;
        quote.BorderThickness = new Thickness(3, 0, 0, 0);
        quote.Padding = new Thickness(12, 7, 11, 7);
        quote.Foreground = Muted;

        while (index < lines.Length)
        {
            var match = Quoted.Match(lines[index]);
            if (!match.Success)
                break;
            if (quote.Inlines.Count > 0)
                quote.Inlines.Add(new LineBreak());
            AppendInline(quote.Inlines, match.Groups["body"].Value);
            index++;
        }
        return quote;
    }

    private static List ReadList(string[] lines, ref int index)
    {
        var first = Bullet.Match(lines[index]);
        var ordered = first.Groups["ordered"].Success;
        var start = ordered ? int.Parse(first.Groups["ordered"].Value, CultureInfo.InvariantCulture) : 1;
        var list = new List
        {
            MarkerStyle = ordered ? TextMarkerStyle.Decimal : TextMarkerStyle.Disc,
            StartIndex = Math.Max(1, start),
            Padding = new Thickness(25, 0, 0, 0),
            Margin = new Thickness(0, 0, 0, 11)
        };

        while (index < lines.Length)
        {
            var match = Bullet.Match(lines[index]);
            if (!match.Success || match.Groups["ordered"].Success != ordered)
                break;
            var item = Body(match.Groups["item"].Value);
            item.Margin = new Thickness(0, 0, 0, 3);
            list.ListItems.Add(new ListItem(item));
            index++;
        }
        return list;
    }

    private static bool IsTable(string[] lines, int index)
    {
        if (index + 1 >= lines.Length || !lines[index].Contains('|') || !lines[index + 1].Contains('|'))
            return false;

        var separators = Cells(lines[index + 1]);
        return separators.Length is >= 2 and <= 12
            && separators.All(cell => TableRule.IsMatch(cell))
            && separators.Length == Cells(lines[index]).Length;
    }

    private static string[] Cells(string row)
    {
        row = row.Trim();
        if (row.StartsWith('|'))
            row = row[1..];
        if (row.EndsWith('|') && !row.EndsWith(@"\|", StringComparison.Ordinal))
            row = row[..^1];

        var cells = new List<string>();
        var cellStart = 0;
        var codeDelimiter = 0;
        for (var i = 0; i < row.Length; i++)
        {
            if (row[i] == '\\' && i + 1 < row.Length)
            {
                i++;
                continue;
            }

            if (row[i] == '\u0060')
            {
                var run = 1;
                while (i + run < row.Length && row[i + run] == '\u0060')
                    run++;
                if (codeDelimiter == 0)
                    codeDelimiter = run;
                else if (codeDelimiter == run)
                    codeDelimiter = 0;
                i += run - 1;
                continue;
            }

            if (row[i] != '|' || codeDelimiter != 0)
                continue;
            cells.Add(row[cellStart..i].Trim());
            cellStart = i + 1;
        }

        cells.Add(row[cellStart..].Trim());
        return cells.ToArray();
    }

    private static Table ReadTable(string[] lines, ref int index)
    {
        var header = Cells(lines[index++]);
        var alignment = Cells(lines[index++]).Select(cell => cell.EndsWith(':')
            ? cell.StartsWith(':') ? TextAlignment.Center : TextAlignment.Right
            : TextAlignment.Left).ToArray();

        var table = new Table
        {
            CellSpacing = 0,
            Margin = new Thickness(0, 1, 0, 16)
        };
        var rows = new TableRowGroup();
        table.RowGroups.Add(rows);

        for (var column = 0; column < header.Length; column++)
            table.Columns.Add(new TableColumn { Width = new GridLength(1, GridUnitType.Star) });

        rows.Rows.Add(TableRow(header, alignment, 0));
        while (index < lines.Length && lines[index].Contains('|') && !string.IsNullOrWhiteSpace(lines[index]))
        {
            var row = Cells(lines[index]);
            if (row.Length != header.Length)
                break;
            rows.Rows.Add(TableRow(row, alignment, rows.Rows.Count));
            index++;
        }
        return table;
    }

    private static TableRow TableRow(string[] cells, TextAlignment[] alignment, int rowIndex)
    {
        var row = new TableRow();
        for (var column = 0; column < cells.Length; column++)
        {
            var paragraph = Body(cells[column]);
            paragraph.Margin = new Thickness(0);
            paragraph.FontSize = 13;
            paragraph.LineHeight = 21;
            paragraph.TextAlignment = alignment[column];
            if (rowIndex == 0)
            {
                paragraph.Foreground = Accent;
                paragraph.FontWeight = FontWeights.DemiBold;
            }

            row.Cells.Add(new TableCell(paragraph)
            {
                Background = rowIndex == 0 ? Tint : rowIndex % 2 == 0 ? CodeBackground : Brushes.White,
                BorderBrush = Rule,
                BorderThickness = new Thickness(column == 0 ? 1 : 0, rowIndex == 0 ? 1 : 0, 1, 1),
                Padding = new Thickness(9, 6, 9, 6)
            });
        }
        return row;
    }

    private static Paragraph Body(string text = "")
    {
        var paragraph = new Paragraph { Margin = new Thickness(0, 0, 0, 12) };
        AppendInline(paragraph.Inlines, text);
        return paragraph;
    }

    private static void AppendInline(InlineCollection inlines, string text)
    {
        var position = 0;
        foreach (Match match in InlineMarkup.Matches(text))
        {
            if (match.Index > position)
                inlines.Add(new Run(text[position..match.Index]));

            if (match.Groups["label"].Success)
            {
                var label = match.Groups["label"].Value;
                inlines.Add(new Run(match.Groups["image"].Success ? $"图片 {label}" : label)
                {
                    Foreground = Accent,
                    ToolTip = match.Groups["target"].Value
                });
            }
            else if (match.Groups["code"].Success)
                inlines.Add(new Run(match.Groups["code"].Value) { FontFamily = MonoFont, Background = Tint });
            else if (match.Groups["bold"].Success)
                inlines.Add(new Bold(new Run(match.Groups["bold"].Value)));
            else if (match.Groups["italic"].Success)
                inlines.Add(new Italic(new Run(match.Groups["italic"].Value)));
            else if (match.Groups["strike"].Success)
                inlines.Add(new Run(match.Groups["strike"].Value) { TextDecorations = TextDecorations.Strikethrough });
            else
                inlines.Add(new Run(match.Groups["escaped"].Value));

            position = match.Index + match.Length;
        }

        if (position < text.Length)
            inlines.Add(new Run(text[position..]));
    }

    private static UIElement Notice(string title, string message)
    {
        return new Border
        {
            Padding = new Thickness(24),
            Child = new StackPanel
            {
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
                MaxWidth = 460,
                Children =
                {
                    new TextBlock
                    {
                        Text = title,
                        FontFamily = BodyFont,
                        FontSize = 18,
                        FontWeight = FontWeights.DemiBold,
                        Foreground = Ink,
                        Margin = new Thickness(0, 0, 0, 8),
                        TextWrapping = TextWrapping.Wrap,
                        TextAlignment = TextAlignment.Center
                    },
                    new TextBlock
                    {
                        Text = message,
                        FontFamily = BodyFont,
                        FontSize = 13,
                        Foreground = Muted,
                        TextWrapping = TextWrapping.Wrap,
                        TextAlignment = TextAlignment.Center
                    }
                }
            }
        };
    }

    private static Brush BrushFrom(string color)
    {
        var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(color));
        brush.Freeze();
        return brush;
    }
}
