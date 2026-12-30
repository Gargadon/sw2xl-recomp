"""Finds what is already prepared, runs the steps that are missing and starts the game."""
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from sources import DiscImage, UserError

SDK_URL = "https://github.com/rexglue/rexglue-sdk.git"
UPDATE = "Samurai Warriors 2 Title Update #3"
BUILD = "out/build/linux-amd64-release"


class Canceled(Exception):
    pass


class Project:
    def __init__(self, root):
        self.root = Path(root)
        # The manifest expects the game next to the project folder.
        self.game = self.root.parent / "Samurai Warriors 2 (USA, Europe)"
        self.local_sdk = self.root / "rexglue-sdk"
        self.logs = self.root / "out/launcher/logs"

    def has(self, *files):
        return all((self.root / f).is_file() for f in files)

    @staticmethod
    def is_sdk(path):                           # keep in step with build.sh
        return (path / "CMakeLists.txt").is_file() and (path / "include/rex").is_dir()

    @property
    def sdk(self):
        return self.root.parent if self.is_sdk(self.root.parent) else self.local_sdk

    @property
    def sdk_tag(self):
        text = (self.root / "samurai_warriors_2_manifest.toml").read_text("utf-8")
        return "v" + re.search(r'sdk_version\s*=\s*"([\d.]+)"', text)[1]

    @staticmethod
    def submodules(sdk):
        modules = sdk / ".gitmodules"
        return re.findall(r"(?m)^\s*path\s*=\s*(\S+)", modules.read_text("utf-8")) if modules.is_file() else []

    @property
    def sdk_ready(self):
        sdk = self.sdk
        return self.is_sdk(sdk) and all((sdk / p).is_dir() and any((sdk / p).iterdir()) for p in self.submodules(sdk))

    @property
    def game_ready(self):
        return (self.game / "default.xex").is_file() and (self.game / "data").is_dir()

    @property
    def prepared(self):
        return self.game_ready and all((self.game / f).is_file() for f in
                                       ("SW2XL_US.dll", UPDATE + "/default.xex", UPDATE + "/default.xexp"))

    @property
    def can_rebuild(self):                      # the first build got past code generation
        return self.prepared and self.sdk_ready and self.has(
            BUILD + "/CMakeCache.txt", "generated/default/sources.cmake",
            "generated/default/dll_targets.cmake", "generated/sw2xl_us/sources.cmake")

    @property
    def built(self):
        return self.prepared and self.has(BUILD + "/samurai_warriors_2", BUILD + "/libsamurai_warriors_2_SW2XL_US.so")

    @property
    def can_install_dlc(self):
        return self.has(BUILD + "/sw2_install_dlc")

    @property
    def can_translate(self):
        return self.has("translation/build_translation.py") and any(
            (self.root / "userdata").glob("*/4B4F07D5/00000002/*/SW2XL_US.dll"))

    @property
    def translated(self):
        return self.has("userdata-es/translation.stamp")

    @property
    def can_change_voices(self):
        return self.has("voices/build_voices.py") and self.can_translate

    @property
    def has_voices(self):
        return self.can_change_voices and self.has("voices-ja/ready.json")

    def saves(self, spanish, japanese):
        return self.root / ("userdata-es" if spanish else "userdata-ja" if japanese else "userdata")


# Program or library that the build needs, and its package in each family of systems.
PACKAGES = {
    "clang":          ("clang", "clang", "clang"),
    "ld.lld":         ("lld", "lld", "lld"),
    "cmake":          ("cmake", "cmake", "cmake"),
    "ninja":          ("ninja", "ninja-build", "ninja-build"),
    "git":            ("git", "git", "git"),
    "pkg-config":     ("pkgconf", "pkg-config", "pkgconf-pkg-config"),
    "perl":           ("perl", "perl", "perl"),
    "x11-xcb":        ("libx11", "libx11-xcb-dev", "libX11-devel"),
    "wayland-client": ("wayland", "libwayland-dev", "wayland-devel"),
    "xkbcommon":      ("libxkbcommon", "libxkbcommon-dev", "libxkbcommon-devel"),
    "alsa":           ("alsa-lib", "libasound2-dev", "alsa-lib-devel"),
    "libpulse":       ("libpulse", "libpulse-dev", "pulseaudio-libs-devel"),
}
PROGRAMS = ("clang", "ld.lld", "cmake", "ninja", "git", "pkg-config", "perl")
MANAGERS = (("pacman", "sudo pacman -S --needed"), ("apt", "sudo apt install"), ("dnf", "sudo dnf install"))


def missing_tools():
    """What the build still needs, and the command that installs it (or "")."""
    missing = [p for p in PROGRAMS if not shutil.which(p)]
    if "pkg-config" not in missing:
        missing += [p for p in PACKAGES if p not in PROGRAMS and
                    subprocess.run(["pkg-config", "--exists", p], stderr=subprocess.DEVNULL).returncode]
    for column, (manager, command) in enumerate(MANAGERS):
        if missing and shutil.which(manager):
            return missing, command + " " + " ".join(PACKAGES[p][column] for p in missing)
    return missing, ""


def plan(project, rebuild, dlc_only):
    if dlc_only:
        return ["Dlc"]
    return ([] if project.sdk_ready else ["Sdk"]) + ([] if project.game_ready else ["Game"]) \
        + ([] if rebuild else ["Prepare"]) + ["Compile"]


class Installer:
    """Runs in its own thread. on_step(name), on_progress(fraction or None, detail) and
    on_line(text) tell the window (or the terminal) what is happening."""

    def __init__(self, project, sources, on_step, on_progress, on_line):
        self.project, self.sources = project, sources
        self.on_step, self.on_progress, self.on_line = on_step, on_progress, on_line
        self.stop, self.process, self.failure = threading.Event(), None, ""
        project.logs.mkdir(parents=True, exist_ok=True)
        self.log_path = project.logs / time.strftime("install-%Y%m%d-%H%M%S.log")

    def cancel(self):
        self.stop.set()
        process = self.process
        if process and process.poll() is None:
            # The command and the compilers it started, and nothing else.
            os.killpg(process.pid, signal.SIGTERM)

    def check_canceled(self):
        if self.stop.is_set():
            raise Canceled()

    def run(self, steps):
        with self.log_path.open("w", encoding="utf-8", buffering=1) as self.log:
            try:
                for step in steps:
                    if step == "Compile" and "Prepare" in steps:
                        continue                # build.sh does both and says when it goes on
                    self.begin(step)
                    {"Sdk": self.download_sdk, "Game": self.extract_game, "Prepare": self.prepare,
                     "Compile": lambda: self.script("rebuild.sh"),
                     "Dlc": lambda: self.script("install-dlc.sh", "--dlc-root", self.sources["dlc"])}[step]()
            except BaseException as error:
                self.log.write("Canceled.\n" if isinstance(error, Canceled) else f"{error!r}\n")
                raise

    def begin(self, step):
        self.check_canceled()
        self.log.write(f"== {step}\n")
        self.on_step(step)
        self.on_progress(None, "")

    def prepare(self):
        self.script("build.sh", f"-DSW2_TU_PACKAGE={self.sources['tu']}", f"-DSW2_DLC_ROOT={self.sources['dlc']}")

    def download_sdk(self):
        sdk = self.project.sdk
        if (sdk / "include").is_dir():
            if not (sdk / ".git").exists():
                raise UserError("err.sdkincomplete", sdk)
            self.update_submodules(sdk)
        else:
            # It gets its final name when complete, so an interrupted download is never used.
            partial = self.project.local_sdk.with_name("rexglue-sdk.partial")
            tag = self.project.sdk_tag
            if partial.is_dir() and self.command("git", "-C", partial, "reset", "--hard", "-q", tag):
                shutil.rmtree(partial)
            if not partial.is_dir():
                self.check("git clone", "git", "clone", "--progress", "--depth", "1", "--branch", tag, SDK_URL, partial)
            for path in self.project.submodules(partial):
                # Git cannot continue a submodule that was interrupted, so it is downloaded again.
                data = partial / ".git/modules" / path
                if data.is_dir() and (any(data.rglob("*.lock")) or
                                      self.command("git", "-C", data, "rev-parse", "--verify", "-q", "HEAD^{commit}")):
                    shutil.rmtree(data)
                    shutil.rmtree(partial / path, ignore_errors=True)
            self.update_submodules(partial, "--force")
            if sdk.is_dir():
                sdk.rmdir()                     # only succeeds when empty
            partial.rename(sdk)
        if not self.project.sdk_ready:
            raise UserError("err.sdkincomplete", sdk)

    def update_submodules(self, sdk, *options):
        self.check("git submodule update", "git", "-C", sdk, "submodule", "update", "--init", "--recursive",
                   "--depth", "1", "--progress", *options)

    def extract_game(self):
        folder = self.project.game
        with DiscImage(self.sources["iso"]) as disc:
            # The SDK, the build and the installed DLC take about 7 GB more.
            needed = disc.missing(folder) + (8 << 30)
            if shutil.disk_usage(folder.parent).free < needed:
                raise UserError("err.space", folder.parent, (needed >> 30) + 1)
            shown = [-1]

            def progress(done, total):
                now = 500 * done // total
                if now != shown[0]:
                    shown[0] = now
                    self.on_progress(done / total, f"{done / 2**30:.1f} / {total / 2**30:.1f} GB")

            disc.extract(folder, self.check_canceled, progress)
            self.log.write(f"Extracted {len(disc.files)} files to {folder}\n")

    def script(self, name, *args):
        self.check(name, "bash", self.project.root / name, *args)

    def check(self, what, *args):
        code = self.command(*args)
        if code:
            raise UserError("err.command", what, code, self.failure)

    def command(self, *args):
        self.check_canceled()
        args, self.failure = [str(a) for a in args], ""
        self.log.write("> " + " ".join(args) + "\n")
        # Without a terminal nobody could answer a question.
        self.process = subprocess.Popen(args, cwd=self.project.root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True,
                                        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C.UTF-8"})
        if self.stop.is_set():                  # canceled while it was starting
            self.cancel()
        for line in self.process.stdout:        # git ends its percentages with \r, also a new line here
            self.handle(line.rstrip())
        code = self.process.wait()
        self.check_canceled()
        return code

    def handle(self, line):
        if not line:
            return
        git = re.match(r"(?:Receiving objects|Resolving deltas|Updating files):\s+(\d+)%(?:.*?, ([\d.]+ \w+(?: \| [\d.]+ \w+/s)?))?", line)
        if git:
            self.on_progress(int(git[1]) / 100, git[2] or "")
        # Git repeats its percentage hundreds of times.
        if not re.match(r"(remote: )?\w+ \w+:\s+\d+%", line) or line.endswith("done."):
            self.log.write(line + "\n")
            self.on_line(line)
        if not self.failure and not line.startswith("--") and \
                re.search(r"\b(fatal|error|FAILED)\b.*:|CMake Error|not found|cannot ", line, re.I):
            self.failure = line
        if line.startswith("SW2-STEP compile"):
            self.on_step("Compile")
            self.on_progress(None, "")
        ninja = re.match(r"\[(\d+)/(\d+)\]", line)
        if ninja:
            self.on_progress(int(ninja[1]) / int(ninja[2]), f"{ninja[1]} / {ninja[2]}")


def translate(project, again=False):
    """Installs or updates the Spanish patch. Only again=True repeats it when it is up to date."""
    result = subprocess.run([sys.executable, str(project.root / "translation/build_translation.py")] +
                            ([] if again else ["--if-needed"]), capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise UserError("err.translation", (result.stderr.strip() or result.stdout.strip()).split("\n")[-1])


def set_voices(project, spanish, japanese, game=None):
    """Installs the Japanese voices from that game, or prepares the voices chosen before."""
    result = subprocess.run([sys.executable, str(project.root / "voices/build_voices.py"),
                             "--texts", "es" if spanish else "original", "--voices", "ja" if japanese else "en"] +
                            (["--from", str(game)] if game else ["--if-needed"]),
                            capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise UserError("err.voices", (result.stderr.strip() or result.stdout.strip()).split("\n")[-1])


def play(project, options, spanish, japanese):
    """Starts the game and waits for it. Returns the exit code and the last lines."""
    if spanish:
        translate(project)
    if japanese or spanish and project.has("voices/build_voices.py"):
        set_voices(project, spanish, japanese)
    options = [*options, f"--app.user_root={project.saves(spanish, japanese)}"]
    result = subprocess.run(["bash", str(project.root / "run.sh"), *options], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace")
    return result.returncode, result.stderr.strip().split("\n")[-1]
