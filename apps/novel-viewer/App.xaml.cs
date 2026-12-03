using System.IO;
using System.Windows;
#if DEBUG
using System.Text.Json;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Microsoft.Web.WebView2.Core;
#endif

namespace NovelViewer;

public partial class App : Application
{
    protected override void OnStartup(StartupEventArgs eventArgs)
    {
        base.OnStartup(eventArgs);
#if DEBUG
        if (eventArgs.Args is ["--verify-html", var html, var htmlOutput])
        {
            VerifyHtmlPreview(html, htmlOutput);
            return;
        }
        if (eventArgs.Args is ["--verify", var input, var output, var page])
        {
            RenderVerification(input, output, page);
            return;
        }
#endif
        var root = LocateWorkspace(eventArgs.Args.FirstOrDefault());
        var window = new MainWindow(root);
        MainWindow = window;
        window.Show();
    }

    private static string LocateWorkspace(string? supplied)
    {
        if (!string.IsNullOrWhiteSpace(supplied) && Directory.Exists(supplied))
        {
            return Path.GetFullPath(supplied);
        }

        var executable = new DirectoryInfo(AppContext.BaseDirectory);
        if (FindWorkspace(executable) is { } project)
        {
            return project;
        }
        if (FindWorkspace(new DirectoryInfo(Environment.CurrentDirectory)) is { } current)
        {
            return current;
        }
        return executable.FullName;
    }

    private static string? FindWorkspace(DirectoryInfo start)
    {
        for (DirectoryInfo? candidate = start; candidate is not null; candidate = candidate.Parent)
        {
            if (Directory.Exists(Path.Combine(candidate.FullName, "scenarios")) ||
                Directory.Exists(Path.Combine(candidate.FullName, ".ai-novel")) ||
                Directory.Exists(Path.Combine(candidate.FullName, "apps", "novel-viewer")))
            {
                return candidate.FullName;
            }
        }
        return null;
    }

#if DEBUG
    private async void VerifyHtmlPreview(string input, string output)
    {
        var preview = new HtmlPreview(Path.GetFullPath(input));
        var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        preview.VerificationReady += success => completion.TrySetResult(success);
        var view = new Window
        {
            Title = "HTML 预览验证",
            Width = 1260,
            Height = 780,
            Content = preview,
            WindowStartupLocation = WindowStartupLocation.CenterScreen
        };
        MainWindow = view;
        view.Show();

        try
        {
            var ready = await completion.Task.WaitAsync(TimeSpan.FromSeconds(20));
            if (!ready || preview.BrowserForVerification?.CoreWebView2 is not { } core)
            {
                throw new InvalidOperationException("HTML preview did not finish navigation.");
            }
            Directory.CreateDirectory(output);
            var title = JsonSerializer.Deserialize<string>(await core.ExecuteScriptAsync("document.title"));
            var shotCount = JsonSerializer.Deserialize<int>(await core.ExecuteScriptAsync(
                "document.querySelectorAll('article.shot').length"));
            var bodyTextLength = JsonSerializer.Deserialize<int>(await core.ExecuteScriptAsync(
                "document.body ? document.body.innerText.length : 0"));
            await using (var image = File.Create(Path.Combine(output, "html-preview.png")))
            {
                await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, image);
            }
            var hasShotIndex = JsonSerializer.Deserialize<bool>(await core.ExecuteScriptAsync(
                "Boolean(document.getElementById('shot-index'))"));
            if (hasShotIndex)
            {
                await core.ExecuteScriptAsync(
                    "document.getElementById('shot-index').scrollIntoView({block:'start'})");
                await Task.Delay(500);
                await using var indexImage = File.Create(Path.Combine(output, "html-preview-shot-index.png"));
                await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, indexImage);
            }
            await core.ExecuteScriptAsync("window.scrollTo(0, Math.floor(document.documentElement.scrollHeight * 0.45))");
            await Task.Delay(500);
            var scrollY = JsonSerializer.Deserialize<double>(await core.ExecuteScriptAsync("window.scrollY"));
            var scrollHeight = JsonSerializer.Deserialize<double>(await core.ExecuteScriptAsync(
                "document.documentElement.scrollHeight"));
            await using (var image = File.Create(Path.Combine(output, "html-preview-scrolled.png")))
            {
                await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, image);
            }
            var report = new { ready, title, shotCount, bodyTextLength, hasShotIndex, scrollY, scrollHeight };
            await File.WriteAllTextAsync(Path.Combine(output, "html-preview.json"),
                JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
        }
        finally
        {
            view.Close();
            Shutdown();
        }
    }

    private void RenderVerification(string workspace, string output, string page)
    {
        var snapshot = WorkspaceCatalog.Load(Path.GetFullPath(workspace));
        var view = new MainWindow(snapshot.Root, snapshot);
        view.ShowForVerification(page);
        if (view.Content is not FrameworkElement surface)
        {
            throw new InvalidOperationException("The verification window has no content.");
        }
        var size = new Size(1260, 780);
        surface.Measure(size);
        surface.Arrange(new Rect(size));
        surface.UpdateLayout();

        var pixels = new RenderTargetBitmap((int)size.Width, (int)size.Height, 96, 96, PixelFormats.Pbgra32);
        pixels.Render(surface);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(pixels));

        Directory.CreateDirectory(output);
        using (var image = File.Create(Path.Combine(output, $"viewer-{page}.png")))
        {
            encoder.Save(image);
        }
        File.WriteAllText(Path.Combine(output, "catalog.json"), JsonSerializer.Serialize(snapshot,
            new JsonSerializerOptions { WriteIndented = true }));
        Shutdown();
    }
#endif
}
