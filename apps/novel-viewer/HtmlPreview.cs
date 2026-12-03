using System.IO;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

namespace NovelViewer;

public sealed class HtmlPreview : ContentControl
{
    private static readonly Brush Ink = BrushFrom("#182A28");
    private static readonly Brush Muted = BrushFrom("#526561");
    private static readonly Brush Tint = BrushFrom("#EEF5F2");
    private static readonly Brush Rule = BrushFrom("#D8E3DF");
    private readonly FileInfo file;
    private WebView2CompositionControl? browser;
    private bool initialized;
#if DEBUG
    private bool verificationReported;
    internal event Action<bool>? VerificationReady;
    internal WebView2CompositionControl? BrowserForVerification => browser;
#endif

    public HtmlPreview(string path)
    {
        file = new FileInfo(path);
        Background = Brushes.White;
        HorizontalContentAlignment = HorizontalAlignment.Stretch;
        VerticalContentAlignment = VerticalAlignment.Stretch;
        Content = Message("正在加载 HTML 预览", "页面将在查看器内以只读方式渲染。");
        Loaded += HandleLoaded;
        Unloaded += HandleUnloaded;
    }

    private async void HandleLoaded(object sender, RoutedEventArgs eventArgs)
    {
        if (initialized)
        {
            return;
        }
        initialized = true;

        try
        {
            if (!file.Exists)
            {
                Content = Message(file.Name, "找不到这个文件。刷新工作区后可以重新选择。");
                return;
            }
            _ = CoreWebView2Environment.GetAvailableBrowserVersionString();
            var documentUri = new Uri(file.FullName);
            var dataFolder = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "NovelViewer", "WebView2");
            Directory.CreateDirectory(dataFolder);
            var environment = await CoreWebView2Environment.CreateAsync(userDataFolder: dataFolder);

            browser = new WebView2CompositionControl
            {
                HorizontalAlignment = HorizontalAlignment.Stretch,
                VerticalAlignment = VerticalAlignment.Stretch,
                ZoomFactor = 1
            };
            Content = browser;
            await browser.EnsureCoreWebView2Async(environment);
            Configure(browser.CoreWebView2, documentUri);
            await browser.CoreWebView2.AddScriptToExecuteOnDocumentCreatedAsync(CopyBridgeScript);
#if DEBUG
            browser.NavigationCompleted += (_, args) => ReportVerification(args.IsSuccess);
#endif
            browser.CoreWebView2.Navigate(documentUri.AbsoluteUri);
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException or
            InvalidOperationException or ArgumentException or COMException or WebView2RuntimeNotFoundException)
        {
            browser?.Dispose();
            browser = null;
            Content = Message(file.Name, "无法在查看器内渲染 HTML。可使用右上角的“用系统应用打开”。");
#if DEBUG
            ReportVerification(false);
#endif
        }
    }

#if DEBUG
    private void ReportVerification(bool success)
    {
        if (verificationReported)
        {
            return;
        }
        verificationReported = true;
        VerificationReady?.Invoke(success);
    }
#endif

    private void Configure(CoreWebView2 core, Uri documentUri)
    {
        core.Settings.AreDefaultContextMenusEnabled = true;
        core.Settings.AreDevToolsEnabled = false;
        core.Settings.AreHostObjectsAllowed = false;
        core.Settings.IsBuiltInErrorPageEnabled = false;
        core.Settings.IsGeneralAutofillEnabled = false;
        core.Settings.IsPasswordAutosaveEnabled = false;
        core.Settings.IsScriptEnabled = true;
        core.Settings.IsStatusBarEnabled = false;
        core.Settings.IsZoomControlEnabled = true;

        core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
        core.WebResourceRequested += (_, args) =>
        {
            if (Uri.TryCreate(args.Request.Uri, UriKind.Absolute, out var uri) &&
                (uri.Scheme.Equals(Uri.UriSchemeHttp, StringComparison.OrdinalIgnoreCase) ||
                 uri.Scheme.Equals(Uri.UriSchemeHttps, StringComparison.OrdinalIgnoreCase)))
            {
                args.Response = core.Environment.CreateWebResourceResponse(
                    Stream.Null, 403, "Blocked", "Content-Type: text/plain; charset=utf-8");
            }
        };
        core.NavigationStarting += (_, args) =>
        {
            var isOwnDocument = Uri.TryCreate(args.Uri, UriKind.Absolute, out var uri) &&
                uri.IsFile &&
                string.Equals(Path.GetFullPath(uri.LocalPath), Path.GetFullPath(documentUri.LocalPath),
                    StringComparison.OrdinalIgnoreCase);
            if (!isOwnDocument &&
                !args.Uri.StartsWith("about:blank", StringComparison.OrdinalIgnoreCase))
            {
                args.Cancel = true;
            }
        };
        core.NewWindowRequested += (_, args) => args.Handled = true;
        core.DownloadStarting += (_, args) => args.Cancel = true;
        core.PermissionRequested += (_, args) => args.State = CoreWebView2PermissionState.Deny;
        core.WebMessageReceived += (_, args) => CopyFromPage(args.WebMessageAsJson);
    }

    private static void CopyFromPage(string payload)
    {
        try
        {
            using var message = JsonDocument.Parse(payload);
            var root = message.RootElement;
            if (!root.TryGetProperty("type", out var type) || type.GetString() != "copy" ||
                !root.TryGetProperty("text", out var textElement))
            {
                return;
            }
            var text = textElement.GetString();
            if (!string.IsNullOrEmpty(text) && text.Length <= 1_000_000)
            {
                Clipboard.SetText(text);
            }
        }
        catch (Exception exception) when (exception is JsonException or COMException or ExternalException)
        {
            // A failed copy must not break the rendered preview.
        }
    }

    private void HandleUnloaded(object sender, RoutedEventArgs eventArgs)
    {
        browser?.Dispose();
        browser = null;
    }

    private static Border Message(string title, string message) => new()
    {
        Background = Brushes.White,
        BorderBrush = Rule,
        BorderThickness = new Thickness(0),
        Child = new StackPanel
        {
            Margin = new Thickness(26),
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
            Children =
            {
                new TextBlock
                {
                    Text = title,
                    FontFamily = new FontFamily("Microsoft YaHei UI, Segoe UI"),
                    FontSize = 17,
                    FontWeight = FontWeights.SemiBold,
                    Foreground = Ink,
                    TextAlignment = TextAlignment.Center,
                    TextWrapping = TextWrapping.Wrap
                },
                new TextBlock
                {
                    Text = message,
                    Margin = new Thickness(0, 7, 0, 0),
                    FontFamily = new FontFamily("Microsoft YaHei UI, Segoe UI"),
                    FontSize = 13,
                    Foreground = Muted,
                    TextAlignment = TextAlignment.Center,
                    TextWrapping = TextWrapping.Wrap
                }
            }
        }
    };

    private static Brush BrushFrom(string color)
    {
        var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(color));
        brush.Freeze();
        return brush;
    }

    private const string CopyBridgeScript = """
        (() => {
          document.addEventListener('click', event => {
            const button = event.target.closest('button.copy, [data-copy-target]');
            if (!button) return;
            let prompt = button.nextElementSibling;
            if (!prompt || prompt.tagName !== 'PRE') {
              prompt = button.parentElement && button.parentElement.querySelector('pre');
            }
            if (!prompt) return;
            window.chrome.webview.postMessage({ type: 'copy', text: prompt.innerText });
          }, true);
        })();
        """;
}
