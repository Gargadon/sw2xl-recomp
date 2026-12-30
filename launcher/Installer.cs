// Finds what is already prepared and runs the steps that are missing.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using Microsoft.Win32;

namespace Sw2Launcher
{
    public enum Step { Sdk, Game, Prepare, Code, Compile, Dlc }

    public class Project
    {
        public readonly string Root;
        public Project(string root) { Root = root; }

        string At(string path) { return Path.Combine(Root, path); }
        // The manifest expects the game next to the project folder.
        public string GameDir { get { return Path.Combine(Path.GetDirectoryName(Root), "Samurai Warriors 2 (USA, Europe)"); } }
        public string LocalSdk { get { return At("rexglue-sdk"); } }
        public string LogDir { get { return At(@"out\launcher\logs"); } }

        // Keep these rules in step with build-env.ps1.
        public bool IsSdk(string path)
        {
            string version = SdkVersion(path), wanted = SdkTag;
            if (version == null || File.Exists(Path.Combine(path, VersionMark))) return version == wanted;
            // v0.16.1 calls itself 0.16.0, so the last number is not compared.
            return Regex.Replace(version, @"\.\d+$", "") == Regex.Replace(wanted, @"\.\d+$", "");
        }
        public const string VersionMark = ".sw2-version";  // Written when the launcher downloads the SDK.
        // The version of the SDK in that folder, or null when there is none.
        public static string SdkVersion(string path)
        {
            string list = Path.Combine(path, "CMakeLists.txt"), mark = Path.Combine(path, VersionMark);
            if (!File.Exists(list) || !Directory.Exists(Path.Combine(path, @"include\rex"))) return null;
            if (File.Exists(mark)) return File.ReadAllText(mark).Trim();
            var match = Regex.Match(File.ReadAllText(list), @"(?m)^ *VERSION (\d[\d.]*)");
            return "v" + (match.Success ? match.Groups[1].Value : "?");
        }
        // The folder of the SDK that the build uses, as CMake saved it.
        string BuildSdk
        {
            get
            {
                var cache = Path.Combine(BuildDir, "CMakeCache.txt");
                var match = File.Exists(cache) ? Regex.Match(File.ReadAllText(cache), @"(?m)^REXSDK_DIR:\w+=([^\r\n]+)") : Match.Empty;
                return Path.GetFullPath(match.Success ? match.Groups[1].Value : SdkDir);
            }
        }
        bool SameSdk
        {
            get { return string.Equals(BuildSdk.TrimEnd('\\'), Path.GetFullPath(SdkDir).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase); }
        }
        // The version that built the game, or the one that would be used.
        public string SdkInUse
        {
            get { return SdkVersion(BuildSdk) ?? SdkVersion(SdkDir) ?? SdkVersion(Path.GetDirectoryName(Root)); }
        }
        // The game was built with another version.
        public bool SdkOutdated { get { return Built && !(SdkReady && SameSdk); } }
        public string BuildDir { get { return At(@"out\build\win-amd64-release"); } }
        public string UpdateMark { get { return Path.Combine(BuildDir, "sw2-updated"); } }
        public string[] CodeDirs { get { return new[] { BuildDir, At(@"generated\default"), At(@"generated\sw2xl_us") }; } }
        public string SdkDir
        {
            get
            {
                var parent = Path.GetDirectoryName(Root);
                return IsSdk(parent) ? parent : LocalSdk;
            }
        }
        public string SdkTag
        {
            get
            {
                var match = Regex.Match(File.ReadAllText(At("samurai_warriors_2_manifest.toml")), "sdk_version\\s*=\\s*\"([\\d.]+)\"");
                if (!match.Success) throw new InvalidDataException("samurai_warriors_2_manifest.toml: sdk_version");
                return "v" + match.Groups[1].Value;
            }
        }
        public static IEnumerable<string> SubmodulePaths(string sdk)
        {
            var list = Path.Combine(sdk, ".gitmodules");
            if (!File.Exists(list)) return new string[0];
            return Regex.Matches(File.ReadAllText(list), @"(?m)^\s*path\s*=\s*(\S+)").Cast<Match>()
                .Select(m => m.Groups[1].Value.Replace('/', '\\'));
        }
        public static bool HasSubmodules(string sdk)
        {
            return SubmodulePaths(sdk).Select(p => Path.Combine(sdk, p))
                .All(p => Directory.Exists(p) && Directory.EnumerateFileSystemEntries(p).Any());
        }
        public bool SdkReady { get { return IsSdk(SdkDir) && HasSubmodules(SdkDir); } }
        public bool GameReady
        {
            get { return File.Exists(Path.Combine(GameDir, "default.xex")) && Directory.Exists(Path.Combine(GameDir, "data")); }
        }
        public bool Prepared
        {
            get
            {
                var update = Path.Combine(GameDir, "Samurai Warriors 2 Title Update #3");
                return GameReady && File.Exists(Path.Combine(GameDir, "SW2XL_US.dll")) &&
                       File.Exists(Path.Combine(update, "default.xex")) && File.Exists(Path.Combine(update, "default.xexp"));
            }
        }
        // The first build got past code generation, so rebuild.ps1 can finish it.
        public bool CanRebuild
        {
            get
            {
                return Prepared && SdkReady && SameSdk && new[] { @"out\build\win-amd64-release\CMakeCache.txt", @"generated\default\sources.cmake",
                    @"generated\default\dll_targets.cmake", @"generated\sw2xl_us\sources.cmake" }.All(f => File.Exists(At(f)));
            }
        }
        public bool Built
        {
            get
            {
                return Prepared && File.Exists(At(@"out\build\win-amd64-release\samurai_warriors_2.exe")) &&
                       File.Exists(At(@"out\build\win-amd64-release\samurai_warriors_2_SW2XL_US.dll"));
            }
        }
        // The Spanish patch reads the installed game and writes userdata-es.
        public string SpanishData { get { return At("userdata-es"); } }
        public string TranslationTool { get { return At(@"translation\build_translation.py"); } }
        public bool CanTranslate
        {
            get
            {
                var data = At("userdata");
                return File.Exists(TranslationTool) && Directory.Exists(data) && Directory.GetDirectories(data)
                    .Select(d => Path.Combine(d, @"4B4F07D5\00000002")).Where(Directory.Exists)
                    .Any(d => Directory.GetDirectories(d).Any(p => File.Exists(Path.Combine(p, "SW2XL_US.dll"))));
            }
        }
        public string VoicesTool { get { return At(@"voices\build_voices.py"); } }
        public bool CanChangeVoices { get { return File.Exists(VoicesTool) && CanTranslate; } }
        public bool HasVoices { get { return CanChangeVoices && File.Exists(At(@"voices-ja\ready.json")); } }
        public string Saves(bool spanish, bool japanese) { return At(spanish ? "userdata-es" : japanese ? "userdata-ja" : "userdata"); }
        public bool Translated { get { return File.Exists(Path.Combine(SpanishData, "translation.stamp")); } }
        public bool CanInstallDlc { get { return File.Exists(At(@"out\build\win-amd64-release\sw2_install_dlc.exe")); } }
    }

    // The programs that build the game. The Visual Studio installer has them all.
    public class Tools
    {
        const string BootstrapperUrl = "https://aka.ms/vs/stable/vs_community.exe";
        const string Component = "Microsoft.VisualStudio.Component.";
        static readonly string[] BuildParts = { "Microsoft.VisualStudio.Workload.NativeDesktop", Component + "VC.Tools.x86.x64",
            Component + "VC.Llvm.Clang", Component + "VC.CMake.Project" };

        public string VisualStudio, Git, Python;  // Null when missing.

        static string ProgramFilesX86 { get { return Environment.GetEnvironmentVariable("ProgramFiles(x86)") ?? @"C:\Program Files (x86)"; } }
        static string InstallerDir { get { return Path.Combine(ProgramFilesX86, @"Microsoft Visual Studio\Installer"); } }

        public static Tools Find()
        {
            var tools = new Tools { VisualStudio = FindVisualStudio(true), Python = FindPython() };
            tools.Git = FindGit(tools.VisualStudio);
            return tools;
        }

        // Finds Visual Studio 2026, with every part that the build needs or in any state.
        static string FindVisualStudio(bool complete)
        {
            var vswhere = Path.Combine(InstallerDir, "vswhere.exe");
            if (!File.Exists(vswhere)) return null;
            const string product = " Microsoft.VisualStudio.Product.";
            var info = new ProcessStartInfo(vswhere, "-version [18.0,19.0) -latest -utf8 -property installationPath -products" +
                product + "Community" + product + "Professional" + product + "Enterprise" + product + "BuildTools" +
                (complete ? " -requires " + string.Join(" ", BuildParts.Skip(1)) : ""))
            { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, StandardOutputEncoding = Encoding.UTF8 };
            using (var process = Process.Start(info))
            {
                var path = process.StandardOutput.ReadToEnd().Trim();
                process.WaitForExit();
                return Directory.Exists(path) ? path : null;
            }
        }

        static IEnumerable<string> PathFolders()
        {
            return (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';').Select(p => p.Trim().Trim('"'))
                .Where(p => p.Length > 0 && p.IndexOfAny(Path.GetInvalidPathChars()) < 0);
        }

        static string FindGit(string visualStudio)
        {
            var folders = PathFolders().ToList();
            folders.Add(Path.Combine(Environment.GetEnvironmentVariable("ProgramFiles") ?? "", @"Git\cmd"));
            if (visualStudio != null)
                folders.Add(Path.Combine(visualStudio, @"Common7\IDE\CommonExtensions\Microsoft\TeamFoundation\Team Explorer\Git\cmd"));
            return folders.Select(f => Path.Combine(f, "git.exe")).FirstOrDefault(File.Exists);
        }

        static string FindPython()
        {
            // The WindowsApps one only opens the Microsoft Store.
            var folders = PathFolders().Where(f => f.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) < 0).ToList();
            foreach (var root in new[] { Registry.CurrentUser, Registry.LocalMachine })
                using (var versions = root.OpenSubKey(@"SOFTWARE\Python\PythonCore"))
                {
                    if (versions == null) continue;
                    foreach (var version in versions.GetSubKeyNames().Where(v => v.StartsWith("3.")))
                        using (var key = versions.OpenSubKey(version + @"\InstallPath"))
                        {
                            var folder = key == null ? null : key.GetValue("") as string;
                            if (folder != null) folders.Add(folder);
                        }
                }
            var shared = Path.Combine(ProgramFilesX86, @"Microsoft Visual Studio\Shared");
            if (Directory.Exists(shared)) folders.AddRange(Directory.GetDirectories(shared, "Python3*_64"));
            return folders.Select(f => Path.Combine(f, "python.exe"))
                .FirstOrDefault(p => File.Exists(p) && FileVersionInfo.GetVersionInfo(p).FileMajorPart == 3);
        }

        // Opens the Visual Studio installer with the missing parts selected and waits for it.
        // The player reviews them, accepts the license and starts the installation there.
        public void InstallMissing(string folder)
        {
            var parts = new List<string>();
            if (VisualStudio == null)
            {
                parts.AddRange(BuildParts);
                parts.Add(Component + "Windows11SDK.26100");
            }
            if (Git == null) parts.Add(Component + "Git");
            if (Python == null) parts.Add("Component.CPython39.x64");
            var add = string.Concat(parts.Select(p => " --add " + p));
            var existing = FindVisualStudio(false);
            var info = existing != null
                ? new ProcessStartInfo(Path.Combine(InstallerDir, "setup.exe"), "modify --installPath " + Quote(existing) + add)
                : new ProcessStartInfo(DownloadBootstrapper(folder), "--wait" + add);
            info.UseShellExecute = true;
            info.Verb = "runas";
            info.WorkingDirectory = folder;
            using (var process = Process.Start(info)) process.WaitForExit();
        }

        public static string DownloadBootstrapper(string folder)
        {
            Directory.CreateDirectory(folder);
            var file = Path.Combine(folder, "vs_community.exe");
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            using (var client = new WebClient()) client.DownloadFile(BootstrapperUrl, file);
            // It runs as administrator, so it must be signed by Microsoft.
            var check = new ProcessStartInfo(PowerShell, "-NoProfile -Command \"$s = Get-AuthenticodeSignature -LiteralPath '" +
                file.Replace("'", "''") + "'; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') { exit 1 }\"")
            { UseShellExecute = false, CreateNoWindow = true };
            using (var process = Process.Start(check))
            {
                process.WaitForExit();
                if (process.ExitCode == 0) return file;
            }
            File.Delete(file);
            throw new UserError("err.signature");
        }

        // Installs or updates the Spanish patch. Only again repeats it when it is up to date.
        public void Translate(Project project, bool again)
        {
            RunPython(project, Quote(project.TranslationTool) + (again ? "" : " --if-needed"), "err.translation");
        }

        // Installs the Japanese voices from that game, or prepares the voices chosen before.
        public void SetVoices(Project project, bool spanish, bool japanese, string game)
        {
            RunPython(project, Quote(project.VoicesTool) + " --texts " + (spanish ? "es" : "original") + " --voices " + (japanese ? "ja" : "en") +
                (game == null ? " --if-needed" : " --from " + Quote(game)), "err.voices");
        }

        void RunPython(Project project, string arguments, string failure)
        {
            if (Python == null) throw new UserError("err.nopython");
            var info = new ProcessStartInfo(Python, "-X utf8 " + arguments)
            {
                UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = project.Root,
                RedirectStandardError = true, RedirectStandardOutput = true, StandardErrorEncoding = Encoding.UTF8
            };
            using (var process = new Process { StartInfo = info })
            {
                process.OutputDataReceived += (s, e) => { };
                process.Start();
                process.BeginOutputReadLine();
                var error = process.StandardError.ReadToEnd().Trim();
                process.WaitForExit();
                if (process.ExitCode != 0) throw new UserError(failure, error.Split('\n').Last().Trim());
            }
        }

        static string PowerShell { get { return Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"); } }

        public static string Quote(string text)
        {
            // A backslash before the closing quote would escape it.
            return "\"" + (text.EndsWith("\\") ? text + "\\" : text) + "\"";
        }

        public static ProcessStartInfo Script(string root, string name, IEnumerable<string> args)
        {
            return new ProcessStartInfo(PowerShell, "-NoProfile -ExecutionPolicy Bypass -File " + Quote(Path.Combine(root, name)) +
                string.Concat(args.Select(a => " " + Quote(a)))) { WorkingDirectory = root };
        }
    }

    public class Installer
    {
        public const string SdkUrl = "https://github.com/rexglue/rexglue-sdk.git";
        readonly Project project;
        readonly CancellationToken cancel;
        readonly string git, python;
        readonly List<string> replaced = new List<string>();
        StreamWriter log;

        public string Iso, Update, Dlc;
        public string LogPath;
        public string Failure;                       // The line that explains a failed command.
        public Action<Step> StepStarted = s => { };
        public Action<double, string> Progress = (p, t) => { };  // Fraction, or -1 when unknown.
        public Action<string> Line = l => { };

        public Installer(Project project, Tools tools, CancellationToken cancel)
        {
            this.project = project;
            git = tools.Git;
            python = tools.Python;
            this.cancel = cancel;
        }

        public static List<Step> Plan(Project project, bool rebuild, bool dlcOnly, bool update)
        {
            var steps = new List<Step>();
            if (dlcOnly) { steps.Add(Step.Dlc); return steps; }
            if (!project.SdkReady) steps.Add(Step.Sdk);
            if (update) { steps.Add(Step.Code); steps.Add(Step.Compile); return steps; }
            if (!project.GameReady) steps.Add(Step.Game);
            if (!rebuild) steps.Add(Step.Prepare);
            steps.Add(Step.Compile);
            return steps;
        }

        // An open file while no other launcher is installing, or null.
        static FileStream Lock(Project project)
        {
            Directory.CreateDirectory(project.LogDir);
            var file = Path.Combine(Path.GetDirectoryName(project.LogDir), "install.lock");
            try { return new FileStream(file, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None); }
            catch (IOException) { return null; }
        }

        static string Old(string path) { return path + ".old"; }

        // Finishes what an update left halfway when the computer or the launcher stopped.
        public static void Recover(Project project)
        {
            var paths = project.CodeDirs.Concat(new[] { project.LocalSdk }).Where(p => Directory.Exists(Old(p))).ToList();
            if (paths.Count == 0) return;
            using (var held = Lock(project))
                // The mark is written once the new build is complete.
                if (held != null) PutBack(project, paths, File.Exists(project.UpdateMark));
        }

        static void PutBack(Project project, List<string> paths, bool finished)
        {
            foreach (var path in paths)
            {
                if (finished) { Delete(Old(path)); continue; }
                if (Directory.Exists(path))
                {
                    if (path == project.LocalSdk)
                    {
                        // The next attempt continues with it instead of downloading it again.
                        var partial = path + ".partial";
                        if (Directory.Exists(partial)) Delete(partial);
                        MoveWithRetry(path, partial);
                    }
                    else Delete(path);
                }
                MoveWithRetry(Old(path), path);
            }
        }

        // Keeps the folder until everything has finished. It comes back if something fails.
        void Replace(string path)
        {
            if (!Directory.Exists(path)) return;
            MoveWithRetry(path, Old(path));
            replaced.Add(path);
        }

        public void Run(List<Step> steps)
        {
            Directory.CreateDirectory(project.LogDir);
            using (var held = Lock(project))
            {
                if (held == null) throw new UserError("err.busy");
                RunLocked(steps);
            }
        }

        void RunLocked(List<Step> steps)
        {
            LogPath = Path.Combine(project.LogDir, "install-" + DateTime.Now.ToString("yyyyMMdd-HHmmss") + ".log");
            using (log = new StreamWriter(LogPath, false, new UTF8Encoding(false)) { AutoFlush = true })
            {
                try
                {
                    if (steps.Contains(Step.Sdk)) { Begin(Step.Sdk); DownloadSdk(); }
                    if (steps.Contains(Step.Game)) { Begin(Step.Game); ExtractGame(); }
                    if (steps.Contains(Step.Prepare))
                    {
                        Begin(Step.Prepare);
                        RunScript("build.ps1", new[] { "-TitleUpdatePackage", Update, "-DlcRoot", Dlc });
                    }
                    else if (steps.Contains(Step.Code))
                    {
                        Begin(Step.Code);
                        foreach (var folder in project.CodeDirs) Replace(folder);
                        RunScript("build.ps1", new[] { "-Prepared" });
                    }
                    else if (steps.Contains(Step.Compile)) { Begin(Step.Compile); RunScript("rebuild.ps1", new string[0]); }
                    if (steps.Contains(Step.Dlc)) { Begin(Step.Dlc); RunScript("install-dlc.ps1", new[] { "-DlcRoot", Dlc }); }
                }
                catch (Exception error)
                {
                    Write(error is OperationCanceledException ? "Canceled." : error.ToString());
                    PutBack(project, replaced, false);
                    throw;
                }
                if (replaced.Count > 0)
                {
                    File.WriteAllText(project.UpdateMark, "");
                    PutBack(project, replaced, true);
                }
            }
        }

        void Begin(Step step)
        {
            cancel.ThrowIfCancellationRequested();
            Write("== " + step);
            StepStarted(step);
            Progress(-1, "");
        }

        void Write(string line)
        {
            lock (this) log.WriteLine(line);
        }

        void DownloadSdk()
        {
            if (git == null) throw new UserError("err.nogit");
            var sdk = project.SdkDir;
            if (project.IsSdk(sdk))
            {
                if (!Directory.Exists(Path.Combine(sdk, ".git"))) throw new UserError("err.sdkincomplete", sdk);
                Submodules(sdk, false);
            }
            else
            {
                // It gets its final name when complete, so an interrupted download is never used.
                var partial = project.LocalSdk + ".partial";
                if (Directory.Exists(partial) && Command(git, "-C " + Tools.Quote(partial) + " reset --hard -q " + project.SdkTag, null) != 0)
                    Delete(partial);
                if (!Directory.Exists(partial))
                    Check(Command(git, "-c core.longpaths=true clone --progress --depth 1 --branch " + project.SdkTag + " " + SdkUrl + " " +
                        Tools.Quote(partial), GitLine), "git clone");
                RemoveBrokenSubmodules(partial);
                Submodules(partial, true);
                File.WriteAllText(Path.Combine(partial, Project.VersionMark), project.SdkTag + "\n");
                if (Project.SdkVersion(sdk) != null) Replace(sdk);  // Another version.
                else if (Directory.Exists(sdk)) Directory.Delete(sdk);  // Only succeeds when empty.
                MoveWithRetry(partial, sdk);
            }
            if (!project.SdkReady) throw new UserError("err.sdkincomplete", sdk);
        }

        // Git cannot continue a submodule that was interrupted, so it is downloaded again.
        void RemoveBrokenSubmodules(string sdk)
        {
            foreach (var path in Project.SubmodulePaths(sdk))
            {
                var data = Path.Combine(sdk, @".git\modules", path);
                if (!Directory.Exists(data)) continue;
                bool broken = Directory.EnumerateFiles(data, "*.lock", SearchOption.AllDirectories).Any() ||
                    Command(git, "-C " + Tools.Quote(data) + " rev-parse --verify -q HEAD^{commit}", null) != 0;
                if (!broken) continue;
                Write("Interrupted submodule: " + path);
                Delete(data);
                if (Directory.Exists(Path.Combine(sdk, path))) Delete(Path.Combine(sdk, path));
            }
        }

        // force restores the files of a submodule that was interrupted while writing them.
        void Submodules(string sdk, bool force)
        {
            Check(Command(git, "-c core.longpaths=true -C " + Tools.Quote(sdk) +
                " submodule update --init --recursive --depth 1 --progress" + (force ? " --force" : ""), GitLine), "git submodule update");
        }

        static void MoveWithRetry(string from, string to)
        {
            // An antivirus can hold a new file for a moment.
            for (int i = 0; ; i++)
            {
                try { Directory.Move(from, to); return; }
                catch (IOException) { if (i == 10) throw; Thread.Sleep(500); }
            }
        }

        static void Delete(string folder)
        {
            // Git marks its objects as read only.
            foreach (var file in Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories))
                File.SetAttributes(file, FileAttributes.Normal);
            Directory.Delete(folder, true);
        }

        void GitLine(string line)
        {
            var cloning = Regex.Match(line, @"^Cloning into '.*[/\\]([^/\\']+)'");
            if (cloning.Success) Progress(-1, cloning.Groups[1].Value.Replace(".partial", ""));
            var match = Regex.Match(line, @"^(Receiving objects|Resolving deltas|Updating files):\s+(\d+)%(?:.*?, ([\d.]+ \w+)( \| [\d.]+ \w+/s)?)?");
            if (match.Success) Progress(int.Parse(match.Groups[2].Value) / 100.0, match.Groups[3].Value + match.Groups[4].Value);
        }

        void ExtractGame()
        {
            using (var disc = new DiscImage(Iso))
            {
                var drive = new DriveInfo(Path.GetPathRoot(project.GameDir));
                long needed = disc.Files.Sum(f =>
                {
                    var info = new FileInfo(Path.Combine(project.GameDir, f.Path));
                    return info.Exists && info.Length == f.Size ? 0 : f.Size;
                });
                // The SDK, the build and the installed DLC take about 7 GB more in the project folder.
                bool same = string.Equals(drive.Name, Path.GetPathRoot(project.Root), StringComparison.OrdinalIgnoreCase);
                needed += (same ? 8L : 1L) << 30;
                if (drive.AvailableFreeSpace < needed) throw new UserError("err.space", drive.Name, (needed >> 30) + 1);
                long shown = -1;
                disc.Extract(project.GameDir, cancel, (done, total, file) =>
                {
                    long now = 500 * done / total;
                    if (now == shown) return;
                    shown = now;
                    Progress((double)done / total, string.Format("{0:0.0} / {1:0.0} GB", done / 1073741824.0, total / 1073741824.0));
                });
                Write("Extracted " + disc.Files.Count + " files to " + project.GameDir);
            }
        }

        void RunScript(string name, string[] args)
        {
            var info = Tools.Script(project.Root, name, args);
            Check(Command(info.FileName, info.Arguments, line =>
            {
                if (line.StartsWith("SW2-STEP compile")) { StepStarted(Step.Compile); Progress(-1, ""); }
                var match = Regex.Match(line, @"^\[(\d+)/(\d+)\]");
                if (match.Success)
                    Progress(double.Parse(match.Groups[1].Value) / double.Parse(match.Groups[2].Value),
                        match.Groups[1].Value + " / " + match.Groups[2].Value);
            }), name);
        }

        void Check(int code, string what)
        {
            if (code != 0) throw new UserError("err.command", what, code, Failure ?? "");
        }

        int Command(string file, string args, Action<string> handle)
        {
            cancel.ThrowIfCancellationRequested();
            Failure = null;
            Write("> " + Path.GetFileName(file) + " " + args);
            var info = new ProcessStartInfo(file, args)
            {
                UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = project.Root,
                RedirectStandardOutput = true, RedirectStandardError = true, RedirectStandardInput = true
            };
            // Without a console nobody could answer a question.
            info.EnvironmentVariables["GIT_TERMINAL_PROMPT"] = "0";
            if (git != null) info.EnvironmentVariables["PATH"] += ";" + Path.GetDirectoryName(git);
            // CMake takes the first Python, which could be the one that opens the Store.
            if (python != null) info.EnvironmentVariables["PATH"] = Path.GetDirectoryName(python) + ";" + info.EnvironmentVariables["PATH"];
            using (var process = new Process { StartInfo = info })
            {
                DataReceivedEventHandler received = (s, e) =>
                {
                    if (string.IsNullOrWhiteSpace(e.Data)) return;
                    var line = e.Data.TrimEnd();
                    // Git repeats its percentage hundreds of times.
                    if (!Regex.IsMatch(line, @"^(remote: )?\w+ \w+:\s+\d+%.*(?<!done\.)$")) { Write(line); Line(line); }
                    if (Failure == null && Regex.IsMatch(line, @"\b(fatal|error|FAILED)\b.*:|CMake Error|not found|cannot ", RegexOptions.IgnoreCase) &&
                        !line.StartsWith("--")) Failure = line;
                    if (handle != null) handle(line);
                };
                process.OutputDataReceived += received;
                process.ErrorDataReceived += received;
                process.Start();
                process.StandardInput.Close();
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                using (cancel.Register(() => KillTree(process.Id))) process.WaitForExit();
                cancel.ThrowIfCancellationRequested();
                return process.ExitCode;
            }
        }

        // Stops the command and the compilers it started, and nothing else.
        static void KillTree(int id)
        {
            var info = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "taskkill.exe"), "/PID " + id + " /T /F")
            { UseShellExecute = false, CreateNoWindow = true };
            using (var kill = Process.Start(info)) kill.WaitForExit();
        }
    }
}
