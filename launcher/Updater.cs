// Brings the project, and with it this launcher, to the published version.
using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

namespace Sw2Launcher
{
    public class Updater
    {
        const string ProjectUrl = "https://github.com/Gargadon/sw2xl-recomp.git";
        // A change in these files of the project needs a new build of the game.
        static readonly Regex BuildFiles = new Regex(@"^(src/|generated/|CMakeLists\.txt$|CMakePresets\.json$|patch-|[^/]+\.toml$)");
        readonly Project project;
        readonly string git;

        public Updater(Project project, Tools tools)
        {
            this.project = project;
            git = tools == null ? null : tools.Git;
        }

        // Without this check git would use the SDK that contains the project.
        bool IsClone
        {
            get { var data = Path.Combine(project.Root, ".git"); return Directory.Exists(data) || File.Exists(data); }
        }

        // Number of the version and, with git, its commit and date.
        public string Version()
        {
            var file = Path.Combine(project.Root, @"launcher\version.txt");
            string text, version = File.Exists(file) ? File.ReadAllText(file).Trim() : "";
            return git != null && IsClone && Git("log -1 \"--format=(%h, %cs)\"", out text) == 0 ? (version + " " + text.Trim()).Trim() : version;
        }

        // Returns null when it was up to date, true when the game has to be built again, or false.
        // It never overwrites changes of the user.
        public bool? Update()
        {
            if (git == null) throw new UserError("err.nogit");
            if (!IsClone) throw new UserError("err.notclone");
            string text;
            if (Git("fetch --quiet --no-tags " + ProjectUrl + " main", out text) != 0) throw new UserError("err.update", LastLine(text));
            if (Git("merge-base --is-ancestor FETCH_HEAD HEAD", out text) == 0) return null;
            if (Git("merge-base --is-ancestor HEAD FETCH_HEAD", out text) != 0) throw new UserError("err.diverged");
            if (Git("diff --name-only HEAD FETCH_HEAD", out text) != 0) throw new UserError("err.update", LastLine(text));
            var changed = text;
            if (Git("merge --ff-only --quiet FETCH_HEAD", out text) != 0) throw new UserError("err.changed");
            return changed.Split('\n').Any(name => BuildFiles.IsMatch(name.Trim()));
        }

        // The last official version of ReXGlue, which may be too new for this project.
        public string NewestSdk()
        {
            if (git == null) throw new UserError("err.nogit");
            string text;
            if (Git("ls-remote --tags --refs " + Installer.SdkUrl, out text) != 0) throw new UserError("err.update", LastLine(text));
            var newest = Regex.Matches(text, @"refs/tags/v(\d+\.\d+\.\d+)\s").Cast<Match>().Select(m => new Version(m.Groups[1].Value))
                .OrderByDescending(v => v).FirstOrDefault();
            return newest == null ? project.SdkTag : "v" + newest;
        }

        static string LastLine(string text) { return text.Trim().Split('\n').Last().Trim(); }

        int Git(string args, out string text)
        {
            var info = new ProcessStartInfo(git, "-C " + Tools.Quote(project.Root) + " " + args)
            {
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true,
                RedirectStandardOutput = true, RedirectStandardError = true
            };
            info.EnvironmentVariables["GIT_TERMINAL_PROMPT"] = "0";
            using (var process = Process.Start(info))
            {
                process.StandardInput.Close();
                var errors = process.StandardError.ReadToEndAsync();
                text = process.StandardOutput.ReadToEnd();
                if (text.Trim() == "") text = errors.Result;
                process.WaitForExit();
                return process.ExitCode;
            }
        }
    }
}
