// The window: accepts the files, runs the installer and starts the game.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Forms = System.Windows.Forms;

namespace Sw2Launcher
{
    public class Item : INotifyPropertyChanged, ICommand
    {
        string title, text, state = "Empty";
        public Action Clicked;
        public Geometry Shape { get; set; }
        public Geometry Detail { get; set; }
        public string Title { get { return title; } set { title = value; Changed("Title"); } }
        public string Text { get { return text; } set { text = value; Changed("Text"); } }
        public string State { get { return state; } set { state = value; Changed("State"); } }
        public ICommand Browse { get { return this; } }

        public event PropertyChangedEventHandler PropertyChanged;
        void Changed(string name) { if (PropertyChanged != null) PropertyChanged(this, new PropertyChangedEventArgs(name)); }

        event EventHandler ICommand.CanExecuteChanged { add { } remove { } }
        public bool CanExecute(object parameter) { return true; }
        public void Execute(object parameter) { if (Clicked != null) Clicked(); }
    }

    // Choices of the settings page. Each one becomes options of run.ps1.
    public class Settings
    {
        public class Choice
        {
            public string Key, Default;
            public string[] Values;
            public Func<string, string> Label;
        }

        public static readonly Choice[] Choices =
        {
            new Choice { Key = "texts", Default = "original", Values = new[] { "original", "es" }, Label = v => Texts.Get("texts." + v) },
            new Choice { Key = "voices", Default = "en", Values = new[] { "en", "ja" }, Label = v => Texts.Get("voices." + v) },
            new Choice { Key = "mode", Default = "window", Values = new[] { "window", "borderless", "exclusive" }, Label = v => Texts.Get("mode." + v) },
            new Choice { Key = "size", Default = "1280x720", Values = new[] { "1280x720", "1600x900", "1920x1080", "2560x1440", "3840x2160" }, Label = v => v.Replace("x", " × ") },
            new Choice { Key = "monitor", Default = "0", Label = v => Texts.Get("monitor.item", int.Parse(v) + 1),
                Values = Enumerable.Range(0, Math.Min(Forms.Screen.AllScreens.Length, 16)).Select(i => i.ToString()).ToArray() },
            new Choice { Key = "scale", Default = "1", Values = new[] { "1", "2", "3", "4" },
                Label = v => string.Format("{0}× ({1} × {2})", v, 1280 * int.Parse(v), 720 * int.Parse(v)) },
            new Choice { Key = "aa", Default = "none", Values = new[] { "none", "fxaa", "fxaa_extreme" },
                Label = v => v == "fxaa" ? "FXAA" : Texts.Get(v == "none" ? "aa.none" : "aa.extreme") },
            new Choice { Key = "aniso", Default = "3", Values = new[] { "-1", "1", "2", "3", "4", "5" },
                Label = v => v == "-1" ? Texts.Get("aniso.auto") : (1 << (int.Parse(v) - 1)) + "×" },
            new Choice { Key = "api", Default = "d3d12", Values = new[] { "d3d12", "vulkan" }, Label = v => v == "d3d12" ? "Direct3D 12" : "Vulkan" },
            new Choice { Key = "pad", Default = "xinput", Values = new[] { "xinput", "sdl3" }, Label = v => Texts.Get(v == "sdl3" ? "pad.sdl" : "pad.xinput") },
            new Choice { Key = "vsync", Default = "true", Values = new[] { "true", "false" } },
            new Choice { Key = "keyboard", Default = "true", Values = new[] { "true", "false" } },
            new Choice { Key = "mute", Default = "false", Values = new[] { "true", "false" } }
        };

        readonly string file;
        readonly Dictionary<string, string> values = new Dictionary<string, string>();

        public Settings(string file)
        {
            this.file = file;
            if (!File.Exists(file)) return;
            foreach (var line in File.ReadAllLines(file))
            {
                int at = line.IndexOf('=');
                if (at > 0) values[line.Substring(0, at).Trim()] = line.Substring(at + 1).Trim();
            }
        }

        public string this[string key]
        {
            get
            {
                string value;
                values.TryGetValue(key, out value);
                var choice = Choices.FirstOrDefault(c => c.Key == key);
                return choice == null ? value ?? "" : choice.Values.Contains(value) ? value : choice.Default;
            }
            set
            {
                values[key] = value;
                Save();
            }
        }

        public void Reset()
        {
            foreach (var choice in Choices) values.Remove(choice.Key);
            Save();
        }

        void Save()
        {
            File.WriteAllLines(file, values.OrderBy(v => v.Key).Select(v => v.Key + "=" + v.Value), new UTF8Encoding(false));
        }

        public string[] GameOptions()
        {
            var size = this["size"].Split('x');
            return new[]
            {
                "--ui.fullscreen=" + (this["mode"] == "window" ? "false" : "true"),
                "--ui.fullscreen_exclusive=" + (this["mode"] == "exclusive" ? "true" : "false"),
                "--ui.window_width=" + size[0], "--ui.window_height=" + size[1],
                "--ui.monitor=" + this["monitor"],
                "--gpu.resolution_scale_x=" + this["scale"], "--gpu.resolution_scale_y=" + this["scale"],
                "--gpu.xenos.swap_post_effect=" + this["aa"],
                "--gpu.anisotropic_override=" + this["aniso"],
                "--gpu.driver=" + this["api"],
                "--gpu.vsync=" + this["vsync"],
                "--hid.drivers=" + this["pad"],
                "--hid.mnk_mode=" + this["keyboard"],
                "--apu.mute_unfocused=" + this["mute"]
            };
        }
    }

    public class LauncherWindow
    {
        readonly Project project;
        readonly Settings settings;
        public readonly Window Window;
        readonly Item iso = new Item(), tu = new Item(), dlc = new Item();
        readonly Dictionary<SourceKind, Item> cards;
        readonly Dictionary<SourceKind, Source> sources = new Dictionary<SourceKind, Source>();
        List<Item> stepItems = new List<Item>();
        List<Step> steps = new List<Step>();
        readonly Queue<string> logLines = new Queue<string>();
        CancellationTokenSource work;
        string logPath, message, version = "";
        Tools tools;  // Null until they are checked.
        bool installingTools, showSettings, playing, checking, translating, voicing, updating, closing;

        T Find<T>(string name) where T : class { return (T)Window.FindName(name); }
        TextBlock Text(string name) { return Find<TextBlock>(name); }
        Button Button(string name) { return Find<Button>(name); }

        public LauncherWindow(Project project)
        {
            this.project = project;
            settings = new Settings(Path.Combine(project.Root, "launcher.ini"));
            if (project.Translated) Settings.Choices.First(c => c.Key == "texts").Default = "es";
            if (project.HasVoices) Settings.Choices.First(c => c.Key == "voices").Default = "ja";
            Texts.Spanish = settings["language"] == "" ? CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "es" : settings["language"] == "es";
            Window = (Window)XamlReader.Load(Resource("Window.xaml"));
            Find<Image>("Logo").Source = BitmapFrame.Create(Resource("logo.png"), BitmapCreateOptions.None, BitmapCacheOption.OnLoad);
            Window.Icon = BitmapFrame.Create(Resource("launcher.ico"), BitmapCreateOptions.None, BitmapCacheOption.OnLoad);

            iso.Shape = Geometry.Parse("M32,2 A30,30 0 1 1 31.99,2 Z");
            iso.Detail = Geometry.Parse("F1 M32,21 A11,11 0 1 0 32.01,21 Z M32,28 A4,4 0 1 1 31.99,28 Z M14,20 A22,22 0 0 1 24,11 L26,15 A18,18 0 0 0 18,22 Z");
            tu.Shape = Geometry.Parse("M10,2 L42,2 L56,16 L56,62 L10,62 Z");
            tu.Detail = Geometry.Parse("M28,22 L38,22 L38,36 L47,36 L33,52 L19,36 L28,36 Z M42,2 L42,16 L56,16 L53,13 L45,13 L45,5 Z");
            dlc.Shape = Geometry.Parse("M4,10 L25,10 L31,17 L60,17 L60,56 L4,56 Z");
            dlc.Detail = Geometry.Parse("M29,26 L35,26 L35,33.5 L42.5,33.5 L42.5,39.5 L35,39.5 L35,47 L29,47 L29,39.5 L21.5,39.5 L21.5,33.5 L29,33.5 Z");
            cards = new Dictionary<SourceKind, Item> { { SourceKind.Iso, iso }, { SourceKind.Update, tu }, { SourceKind.Dlc, dlc } };
            Find<ItemsControl>("Cards").ItemsSource = new[] { iso, tu, dlc };
            iso.Clicked = () => PickFile("filter.iso");
            tu.Clicked = () => PickFile("filter.tu");
            dlc.Clicked = PickFolder;

            Button("LanguageButton").Click += (s, e) =>
            {
                Texts.Spanish = !Texts.Spanish;
                settings["language"] = Texts.Spanish ? "es" : "en";
                message = null;
                BuildSettings();
                Refresh();
            };
            Button("SettingsButton").Click += (s, e) => { showSettings = !showSettings; Refresh(); };
            Button("MainButton").Click += (s, e) => MainAction();
            Button("OtherButton").Click += (s, e) => { if (showSettings) { settings.Reset(); BuildSettings(); } else Install(true); };
            Button("PatchButton").Click += (s, e) => InstallPatch();
            Button("VoicesButton").Click += (s, e) => PickVoices();
            Button("UpdateLauncherButton").Click += (s, e) => UpdateLauncher();
            Button("UpdateSdkButton").Click += (s, e) => UpdateSdk();
            Button("LogButton").Click += (s, e) => { if (logPath != null) Process.Start("notepad.exe", Tools.Quote(logPath)); };
            Button("GetToolsButton").Click += (s, e) => InstallTools();
            Button("CheckButton").Click += async (s, e) => { await CheckTools(); };

            Window.DragOver += (s, e) =>
            {
                e.Effects = !Busy && e.Data.GetDataPresent(DataFormats.FileDrop) ? DragDropEffects.Copy : DragDropEffects.None;
                e.Handled = true;
            };
            Window.Drop += async (s, e) =>
            {
                e.Handled = true;
                var paths = e.Data.GetData(DataFormats.FileDrop) as string[];
                if (!Busy && paths != null) await Add(paths);
            };
            Window.Closing += (s, e) =>
            {
                if (work == null) return;
                e.Cancel = true;  // Closes by itself once the commands have stopped.
                if (!closing && MessageBox.Show(Window, Texts.Get("close.text"), Texts.Get("close.title"),
                    MessageBoxButton.YesNo, MessageBoxImage.Warning) != MessageBoxResult.Yes) return;
                closing = true;
                if (work != null) work.Cancel(); else Window.Close();
            };
            BuildSettings();
            Refresh();
        }

        static Stream Resource(string name) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(name); }

        bool Busy { get { return work != null || playing || checking || installingTools || translating || voicing || updating; } }
        bool Spanish { get { return settings["texts"] == "es" && project.CanTranslate; } }
        bool Japanese { get { return settings["voices"] == "ja" && project.HasVoices; } }
        bool HasNewDlc { get { return sources.ContainsKey(SourceKind.Dlc); } }

        public async Task Start(string[] paths, bool updated)
        {
            try { await Task.Run(() => Installer.Recover(project)); }
            catch (Exception error) { MessageBox.Show(Window, Explain(error), "sw2xl-recomp", MessageBoxButton.OK, MessageBoxImage.Error); }
            await CheckTools();
            var saved = new[] { "iso", "tu", "dlc" }.Select(k => settings[k]).Where(p => p != "" && (File.Exists(p) || Directory.Exists(p)));
            if (!project.Built) await Add(saved.ToArray());
            message = updated && !project.SdkOutdated && settings["rebuild"] != "true" ? Texts.Get("status.updated", version) : null;
            Refresh();
            if (paths.Length > 0) await Add(paths);
        }

        async Task CheckTools()
        {
            tools = await Task.Run(() => Tools.Find());
            version = await Task.Run(() => new Updater(project, tools).Version());
            Refresh();
        }

        async void InstallTools()
        {
            if (Busy) return;
            installingTools = true;
            message = null;
            Refresh();
            try { await Task.Run(() => tools.InstallMissing(Path.Combine(project.Root, @"out\launcher"))); }
            catch (Exception error) { message = Explain(error); }
            await CheckTools();
            installingTools = false;
            Refresh();
        }

        async void UpdateLauncher()
        {
            if (Busy) return;
            updating = true;
            message = null;
            Refresh();
            try
            {
                var rebuild = await Task.Run(() => new Updater(project, tools).Update());
                if (rebuild == null) message = Texts.Get("status.current");
                else
                {
                    if (rebuild == true) settings["rebuild"] = "true";
                    // launcher.cmd compiles the new one, which needs this one closed.
                    var command = "Wait-Process -Id " + Process.GetCurrentProcess().Id + " -ErrorAction SilentlyContinue; & '" +
                        Path.Combine(project.Root, "launcher.cmd").Replace("'", "''") + "' --updated";
                    Process.Start(new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -Command " + Tools.Quote(command))
                        { UseShellExecute = false, WorkingDirectory = project.Root });
                    Window.Close();
                    return;
                }
            }
            catch (Exception error) { message = Explain(error); }
            updating = false;
            Refresh();
        }

        async void UpdateSdk()
        {
            if (Busy) return;
            if (project.SdkOutdated) { Install(true, true); return; }
            updating = true;
            message = null;
            Refresh();
            try
            {
                string tag = project.SdkTag, newest = await Task.Run(() => new Updater(project, tools).NewestSdk());
                message = newest == tag ? Texts.Get("status.sdkcurrent", tag) : Texts.Get("status.sdknewer", tag, newest);
            }
            catch (Exception error) { message = Explain(error); }
            updating = false;
            Refresh();
        }

        async void InstallPatch()
        {
            if (Busy) return;
            translating = true;
            message = null;
            Refresh();
            try
            {
                await Task.Run(() => tools.Translate(project, true));
                settings["texts"] = "es";
                BuildSettings();
                message = Texts.Get("status.patched");
            }
            catch (Exception error) { message = Explain(error); }
            translating = false;
            Refresh();
        }

        // Asks for the Japanese game, as a folder or as an ISO.
        async void PickVoices()
        {
            if (Busy) return;
            string game = null;
            var answer = MessageBox.Show(Window, Texts.Get("voices.need") + "\n\n" + Texts.Get("voices.answers"), Texts.Get("voices.install"),
                MessageBoxButton.YesNoCancel, MessageBoxImage.Question);
            if (answer == MessageBoxResult.Yes)
            {
                using (var dialog = new Forms.FolderBrowserDialog { Description = Texts.Get("voices.pick"), ShowNewFolderButton = false })
                    if (dialog.ShowDialog() == Forms.DialogResult.OK) game = dialog.SelectedPath;
            }
            else if (answer == MessageBoxResult.No)
            {
                var dialog = new Microsoft.Win32.OpenFileDialog { Title = Texts.Get("voices.pick"), Filter = Texts.Get("filter.iso") };
                if (dialog.ShowDialog(Window) == true) game = dialog.FileName;
            }
            if (game == null) return;
            bool spanish = Spanish;
            voicing = true;
            message = null;
            Refresh();
            try
            {
                await Task.Run(() =>
                {
                    if (spanish) tools.Translate(project, false);
                    tools.SetVoices(project, spanish, true, game);
                });
                settings["voices"] = "ja";
                BuildSettings();
                message = Texts.Get("status.voiced");
            }
            catch (Exception error) { message = Explain(error); }
            voicing = false;
            Refresh();
        }

        async void PickFile(string filter)
        {
            if (Busy) return;
            var dialog = new Microsoft.Win32.OpenFileDialog { Filter = Texts.Get(filter) };
            if (dialog.ShowDialog(Window) == true) await Add(new[] { dialog.FileName });
        }

        async void PickFolder()
        {
            if (Busy) return;
            using (var dialog = new Forms.FolderBrowserDialog { Description = Texts.Get("pick.dlc"), ShowNewFolderButton = false })
                if (dialog.ShowDialog() == Forms.DialogResult.OK) await Add(new[] { dialog.SelectedPath });
        }

        async Task Add(string[] paths)
        {
            if (paths.Length == 0) return;
            message = null;
            showSettings = false;
            checking = true;
            Refresh();
            var errors = new List<string>();
            foreach (var path in paths)
            {
                try
                {
                    foreach (var source in await Task.Run(() => Inspector.Inspect(path)))
                    {
                        sources[source.Kind] = source;
                        settings[source.Kind == SourceKind.Iso ? "iso" : source.Kind == SourceKind.Update ? "tu" : "dlc"] = source.Path;
                    }
                }
                catch (Exception error) { errors.Add(Explain(error)); }
            }
            checking = false;
            if (errors.Count > 0) message = string.Join("\n", errors.Distinct());
            Refresh();
        }

        static string Explain(Exception error)
        {
            var known = error as UserError;
            return known == null ? error.Message : Texts.Get(known.Key, known.Args).Trim();
        }

        void MainAction()
        {
            if (work != null)
            {
                work.Cancel();
                Text("Status").Text = Texts.Get("canceling");
                Button("MainButton").IsEnabled = false;
            }
            else if (showSettings) { showSettings = false; Refresh(); }
            else if (project.Built && !HasNewDlc) Play();
            else Install(false);
        }

        // The sources that the next installation needs and are not there yet.
        List<SourceKind> Missing()
        {
            var missing = new List<SourceKind>();
            if (project.Built || project.CanRebuild) return missing;
            if (!project.GameReady && !sources.ContainsKey(SourceKind.Iso)) missing.Add(SourceKind.Iso);
            foreach (var kind in new[] { SourceKind.Update, SourceKind.Dlc }) if (!sources.ContainsKey(kind)) missing.Add(kind);
            return missing;
        }

        public async void Install(bool rebuild, bool update = false)
        {
            if (Busy || Missing().Count > 0) return;
            bool dlcOnly = !rebuild && project.Built && HasNewDlc && project.CanInstallDlc;
            steps = Installer.Plan(project, project.CanRebuild, dlcOnly, update);
            stepItems = steps.Select(s => new Item { Title = Texts.Get("step." + s) }).ToList();
            Find<ItemsControl>("Steps").ItemsSource = stepItems;
            logLines.Clear();
            Find<TextBox>("LogBox").Clear();
            message = null;
            showSettings = false;
            work = new CancellationTokenSource();
            var installer = new Installer(project, tools, work.Token);
            if (sources.ContainsKey(SourceKind.Iso)) installer.Iso = sources[SourceKind.Iso].Path;
            if (sources.ContainsKey(SourceKind.Update)) installer.Update = sources[SourceKind.Update].Path;
            if (HasNewDlc) installer.Dlc = sources[SourceKind.Dlc].Path;
            int current = -1;
            installer.StepStarted = step => Ui(() =>
            {
                if (current >= 0) stepItems[current].State = "Ok";
                current = steps.IndexOf(step);
                stepItems[current].State = "Active";
            });
            installer.Progress = (value, detail) => Ui(() =>
            {
                var bar = Find<ProgressBar>("Bar");
                bar.IsIndeterminate = value < 0;
                if (value >= 0) bar.Value = value;
                if (current >= 0 && !work.IsCancellationRequested)
                    Text("Status").Text = stepItems[current].Title + (detail == "" ? "" : "  ·  " + detail);
            });
            installer.Line = line => Ui(() =>
            {
                logLines.Enqueue(line);
                if (logLines.Count > 200) logLines.Dequeue();
                var box = Find<TextBox>("LogBox");
                box.Text = string.Join("\n", logLines);
                box.ScrollToEnd();
            });
            Refresh();
            try
            {
                await Task.Run(() => installer.Run(steps));
                foreach (var item in stepItems) item.State = "Ok";
                if (!dlcOnly) settings["rebuild"] = "false";
                if (!update) sources.Clear();
                message = update ? Texts.Get("status.sdkupdated", project.SdkTag) : Texts.Get("status.done");
            }
            catch (OperationCanceledException) { message = Texts.Get(update ? "status.sdkkept" : "status.canceled"); }
            catch (Exception error)
            {
                if (current >= 0) stepItems[current].State = "Error";
                message = Explain(error) + (update ? " " + Texts.Get("status.sdkkept") : "");
            }
            logPath = installer.LogPath;
            work.Dispose();
            work = null;
            if (closing) { Window.Close(); return; }
            Refresh();
        }

        async void Play()
        {
            if (Busy) return;
            var options = settings.GameOptions().ToList();
            bool spanish = Spanish, japanese = Japanese;
            if (spanish || japanese)
            {
                translating = !japanese;
                voicing = japanese;
                message = null;
                Refresh();
                try
                {
                    await Task.Run(() =>
                    {
                        if (spanish) tools.Translate(project, false);
                        if (japanese || File.Exists(project.VoicesTool)) tools.SetVoices(project, spanish, japanese, null);
                    });
                }
                catch (Exception error) { message = Explain(error); }
                translating = voicing = false;
                if (message != null) { Refresh(); return; }
                options.Add("--app.user_root=" + project.Saves(spanish, japanese));
            }
            playing = true;
            message = null;
            Refresh();
            var info = Tools.Script(project.Root, "run.ps1", options);
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.RedirectStandardError = true;
            info.RedirectStandardOutput = true;
            try
            {
                var errors = new StringBuilder();
                int code = await Task.Run(() =>
                {
                    using (var process = new Process { StartInfo = info })
                    {
                        process.OutputDataReceived += (s, e) => { };
                        process.ErrorDataReceived += (s, e) => errors.AppendLine(e.Data);
                        process.Start();
                        process.BeginOutputReadLine();
                        process.BeginErrorReadLine();
                        Ui(() => Window.WindowState = WindowState.Minimized);
                        process.WaitForExit();
                        return process.ExitCode;
                    }
                });
                if (code != 0) message = Texts.Get("err.game", errors.ToString().Split('\n')[0].Trim());
            }
            catch (Exception error) { message = Explain(error); }
            playing = false;
            Window.WindowState = WindowState.Normal;
            Window.Activate();
            Refresh();
        }

        void Ui(Action action) { Window.Dispatcher.BeginInvoke(action); }
        static Visibility When(bool shown) { return shown ? Visibility.Visible : Visibility.Collapsed; }

        void Refresh()
        {
            bool working = work != null, built = project.Built, resume = !built && project.CanRebuild;
            foreach (var card in cards)
            {
                var name = card.Key == SourceKind.Iso ? "iso" : card.Key == SourceKind.Update ? "tu" : "dlc";
                card.Value.Title = Texts.Get(name + ".title");
                Source source;
                bool done = built || resume || (card.Key == SourceKind.Iso && project.GameReady);
                if (sources.TryGetValue(card.Key, out source))
                {
                    var file = Path.GetFileName(source.Path);
                    card.Value.Text = source.Kind == SourceKind.Dlc ? Texts.Get("dlc.count", file, source.Packages) : file;
                }
                else card.Value.Text = Texts.Get(done ? "card.ready" : name + ".empty");
                card.Value.State = done || source != null ? "Ok" : "Empty";
            }
            Find<Grid>("InstallPage").Visibility = When(!working && !showSettings);
            Find<Grid>("WorkPage").Visibility = When(working && !showSettings);
            Find<Border>("SettingsPage").Visibility = When(showSettings);
            Find<ProgressBar>("Bar").Visibility = When(working);
            Text("Heading").Text = Texts.Get(built ? "heading.ready" : "heading.drop");
            Text("Intro").Text = Texts.Get(built ? "intro.ready" : "intro.drop");
            Text("WorkHeading").Text = Texts.Get("work");
            for (int i = 0; i < stepItems.Count; i++) stepItems[i].Title = Texts.Get("step." + steps[i]);
            Text("SettingsHeading").Text = Texts.Get("settings");
            Text("SettingsNote").Text = Texts.Get("settings.note") + (project.CanTranslate ? Texts.Get("texts.note") : "") + (project.HasVoices ? Texts.Get("voices.note") : "");
            bool outdated = project.SdkOutdated;
            Text("UpdatesHeading").Text = Texts.Get("updates");
            Text("LauncherVersion").Text = Texts.Get("updates.launcher", version == "" ? Texts.Get("updates.unknown") : version);
            Text("SdkVersion").Text = Texts.Get(outdated ? "updates.sdkold" : "updates.sdk", project.SdkInUse ?? "-", project.SdkTag);
            Button("UpdateLauncherButton").Content = Texts.Get("update.launcher");
            Button("UpdateSdkButton").Content = Texts.Get("update.sdk");
            Button("UpdateLauncherButton").IsEnabled = !Busy && tools != null;
            // Installing the game already downloads the right version.
            Button("UpdateSdkButton").IsEnabled = built && !Busy && tools != null && (!outdated || tools.VisualStudio != null);
            Button("LanguageButton").Content = Texts.Get("language");
            Button("SettingsButton").Content = Texts.Get("settings");
            Button("SettingsButton").Visibility = When(!showSettings);

            var needed = new List<string>();
            if (tools != null && !built)
            {
                if (tools.VisualStudio == null) needed.Add(Texts.Get("need.vs"));
                if (tools.Git == null) needed.Add("Git");
                if (tools.Python == null) needed.Add("Python 3");
            }
            Find<Border>("NeedBox").Visibility = When(needed.Count > 0);
            Text("NeedText").Text = Texts.Get("need", string.Join(", ", needed));
            Button("GetToolsButton").Content = Texts.Get("get.tools");
            Button("GetToolsButton").IsEnabled = Button("CheckButton").IsEnabled = !Busy;
            Button("CheckButton").Content = Texts.Get("check");

            var missing = Missing();
            var main = Button("MainButton");
            main.Content = Texts.Get(working ? "cancel" : showSettings ? "back" : built ? (HasNewDlc ? "install.dlc" : "play") : resume ? "resume" : "install");
            main.IsEnabled = working || showSettings || (!Busy && missing.Count == 0 && (built || (tools != null && needed.Count == 0)));
            var other = Button("OtherButton");
            other.Content = Texts.Get(showSettings ? "reset" : "rebuild");
            other.Visibility = When(showSettings || (built && !Busy && tools != null && tools.VisualStudio != null && project.CanRebuild));
            Button("PatchButton").Content = Texts.Get(project.Translated ? "patch.again" : "patch.install");
            Button("PatchButton").Visibility = When(built && !Busy && !showSettings && tools != null && project.CanTranslate);
            Button("VoicesButton").Content = Texts.Get(project.HasVoices ? "voices.again" : "voices.install");
            Button("VoicesButton").Visibility = When(built && !Busy && !showSettings && tools != null && project.CanChangeVoices);
            Button("LogButton").Content = Texts.Get("openlog");
            Button("LogButton").Visibility = When(!working && !showSettings && logPath != null);

            if (working) return;  // The installer writes its own status.
            Text("Status").Text = checking ? Texts.Get("checking") : installingTools ? Texts.Get("status.tools") : voicing ? Texts.Get("status.voicing") : translating ? Texts.Get("status.translating") : playing ? Texts.Get("status.playing") : updating ? Texts.Get("status.updating") : showSettings ? message ?? "" : message ??
                (built ? HasNewDlc ? Texts.Get("status.dlc") : outdated ? Texts.Get("status.sdkold", project.SdkTag) : settings["rebuild"] == "true" ? Texts.Get("status.rebuild") : Texts.Get("status.ready", project.Saves(Spanish, Japanese))
                : resume ? Texts.Get("status.resume")
                : missing.Count > 0 ? Texts.Get("status.missing", string.Join(", ", missing.Select(k => cards[k].Title)), 3 - missing.Count)
                : needed.Count > 0 ? Texts.Get("status.needtools") : Texts.Get("status.install", project.GameDir));
        }

        void BuildSettings()
        {
            var columns = new[] { Find<StackPanel>("ColumnA"), Find<StackPanel>("ColumnB"), Find<StackPanel>("ColumnC") };
            foreach (var column in columns) column.Children.Clear();
            var places = new[] { new[] { "texts", "voices", "mode", "size" }, new[] { "monitor", "scale", "aa", "aniso" }, new[] { "api", "pad", "vsync", "keyboard", "mute" } };
            for (int i = 0; i < places.Length; i++)
                foreach (var key in places[i])
                {
                    var choice = Settings.Choices.First(c => c.Key == key);
                    if (key == "texts" && !File.Exists(project.TranslationTool)) continue;
                    if (key == "voices" && !project.HasVoices) continue;
                    if (choice.Label == null)
                    {
                        var check = new CheckBox { Content = Texts.Get(key), IsChecked = settings[key] == "true" };
                        check.Click += (s, e) => settings[choice.Key] = check.IsChecked == true ? "true" : "false";
                        columns[i].Children.Add(check);
                        continue;
                    }
                    columns[i].Children.Add(new TextBlock { Text = Texts.Get(key), Style = (Style)Window.FindResource("Label") });
                    var box = new ComboBox { Margin = new Thickness(0, 0, 0, 14), ItemsSource = choice.Values.Select(choice.Label).ToArray(),
                        SelectedIndex = Array.IndexOf(choice.Values, settings[key]) };
                    System.Windows.Automation.AutomationProperties.SetName(box, Texts.Get(key));
                    box.SelectionChanged += (s, e) => { if (box.SelectedIndex >= 0) settings[choice.Key] = choice.Values[box.SelectedIndex]; };
                    columns[i].Children.Add(box);
                }
        }
    }

    public static class Program
    {
        // Usage: sw2xl-launcher.exe [--start] [ISO, patch or DLC folder ...]
        [STAThread]
        public static void Main(string[] args)
        {
            var root = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"..\.."));
            if (!File.Exists(Path.Combine(root, "samurai_warriors_2_manifest.toml")))
            {
                Texts.Spanish = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "es";
                MessageBox.Show(Texts.Get("err.root"), "sw2xl-recomp", MessageBoxButton.OK, MessageBoxImage.Error);
                return;
            }
            var app = new Application();
            var launcher = new LauncherWindow(new Project(root));
            app.DispatcherUnhandledException += (s, e) =>
            {
                MessageBox.Show(e.Exception.Message, "sw2xl-recomp", MessageBoxButton.OK, MessageBoxImage.Error);
                e.Handled = true;
            };
            launcher.Window.Loaded += async (s, e) =>
            {
                await launcher.Start(args.Where(a => !a.StartsWith("--")).ToArray(), args.Contains("--updated"));
                if (args.Contains("--start")) launcher.Install(false);
            };
            app.Run(launcher.Window);
        }
    }
}
