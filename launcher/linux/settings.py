"""Choices of the settings page, saved in launcher.ini. Each one becomes options of run.sh."""
from texts import get

CHOICES = {                                     # key: (default, values, name of each value)
    "texts": ("original", ("original", "es"), lambda v: get("texts." + v)),
    "voices": ("en", ("en", "ja"), lambda v: get("voices." + v)),
    "mode": ("window", ("window", "borderless", "exclusive"), lambda v: get("mode." + v)),
    "size": ("1280x720", ("1280x720", "1600x900", "1920x1080", "2560x1440", "3840x2160"), lambda v: v.replace("x", " × ")),
    "monitor": ("0", ("0",), lambda v: get("monitor.item", int(v) + 1)),
    "scale": ("1", ("1", "2", "3", "4"), lambda v: f"{v}× ({1280 * int(v)} × {720 * int(v)})"),
    "aa": ("none", ("none", "fxaa", "fxaa_extreme"), lambda v: {"none": get("aa.none"), "fxaa": "FXAA"}.get(v) or get("aa.extreme")),
    "aniso": ("3", ("-1", "1", "2", "3", "4", "5"), lambda v: get("aniso.auto") if v == "-1" else f"{1 << int(v) - 1}×"),
    "vsync": ("true", ("true", "false"), None),
    "keyboard": ("true", ("true", "false"), None),
    "mute": ("false", ("true", "false"), None),
}
COLUMNS = (("texts", "voices", "mode", "size"), ("monitor", "scale", "aa", "aniso"), ("vsync", "keyboard", "mute"))


class Settings:
    """The file is shared with the Windows launcher: what it does not know is kept."""

    def __init__(self, file, monitors=1):
        self.file, self.values = file, {}
        self.choices = dict(CHOICES)
        default, _, label = CHOICES["monitor"]
        self.choices["monitor"] = default, tuple(str(i) for i in range(min(max(monitors, 1), 16))), label
        _, values, label = CHOICES["texts"]
        # The stamp says that the Spanish patch is installed.
        patched = (file.parent / "userdata-es/translation.stamp").is_file()
        self.choices["texts"] = "es" if patched else "original", values, label
        _, values, label = CHOICES["voices"]
        self.choices["voices"] = "ja" if (file.parent / "voices-ja/ready.json").is_file() else "en", values, label
        if file.is_file():
            for line in file.read_text("utf-8-sig").splitlines():
                key, equal, value = line.partition("=")
                if equal:
                    self.values[key.strip()] = value.strip()

    def __getitem__(self, key):
        value = self.values.get(key, "")
        if key not in self.choices:
            return value
        default, values, _ = self.choices[key]
        return value if value in values else default

    def __setitem__(self, key, value):
        self.values[key] = str(value)
        self.save()

    def reset(self):
        for key in self.choices:
            self.values.pop(key, None)
        self.save()

    def save(self):
        self.file.write_text("".join(f"{k}={v}\n" for k, v in sorted(self.values.items())), "utf-8")

    def game_options(self):
        width, height = self["size"].split("x")
        return ["--ui.fullscreen=" + ("false" if self["mode"] == "window" else "true"),
                "--ui.fullscreen_exclusive=" + ("true" if self["mode"] == "exclusive" else "false"),
                f"--ui.window_width={width}", f"--ui.window_height={height}", f"--ui.monitor={self['monitor']}",
                f"--gpu.resolution_scale_x={self['scale']}", f"--gpu.resolution_scale_y={self['scale']}",
                f"--gpu.xenos.swap_post_effect={self['aa']}", f"--gpu.anisotropic_override={self['aniso']}",
                f"--gpu.vsync={self['vsync']}", f"--hid.mnk_mode={self['keyboard']}",
                f"--apu.mute_unfocused={self['mute']}"]
