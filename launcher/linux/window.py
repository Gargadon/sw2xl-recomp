"""The window: accepts the files, runs the installer and starts the game."""
import os
import threading
from pathlib import Path

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

import texts  # noqa: E402
from installer import (Canceled, Installer, missing_tools, newest_sdk, plan, play, project_version, recover,  # noqa: E402
                       set_voices, translate, update_project)
from settings import COLUMNS, Settings  # noqa: E402
from sources import explain, inspect  # noqa: E402
from texts import get  # noqa: E402

KINDS = ("iso", "tu", "dlc")
ICONS = {"iso": "media-optical-symbolic", "tu": "document-save-symbolic", "dlc": "folder-symbolic"}
MARKS = {"wait": "○", "active": "▶", "ok": "✔", "error": "✖"}

CSS = """
window { background: #1c1412; color: #ffffff; }
.header { background: #ffffff; border-bottom: 6px solid #d5142b; padding: 10px 24px; }
.heading { font-size: 24px; font-weight: 600; }
.soft { color: #cdbfb8; }
button.flat2 { background: #f1e7e2; color: #1c1412; border: none; border-radius: 6px; padding: 7px 14px; box-shadow: none; text-shadow: none; }
button.flat2:hover { background: #ffffff; }
button.main { background: #d5142b; color: #ffffff; border: none; border-radius: 6px; padding: 11px 30px; font-size: 17px; font-weight: 600; box-shadow: none; text-shadow: none; }
button.main:hover { background: #e93a4e; }
button.main:disabled, button.main:disabled label { background: #3a2c28; color: #b5a49c; opacity: 1; }
button.card { background: #2a1f1c; color: #ffffff; border: 2px dashed #5a4a44; border-radius: 10px; padding: 18px; box-shadow: none; text-shadow: none; }
button.card:hover { border-color: #ffb08a; }
button.card.ok { background: #ffffff; color: #1c1412; border: 2px solid #d5142b; }
button.card.ok image { color: #d5142b; }
.cardtitle { font-size: 17px; font-weight: 600; }
.need { background: #ffe1d6; color: #1c1412; border-radius: 6px; padding: 10px 16px; }
.footer { background: #120c0b; padding: 14px 32px; }
textview, textview text { background: #120c0b; color: #cdbfb8; font-family: monospace; font-size: 12px; }
progressbar trough { background: #3a2c28; min-height: 8px; border: none; }
progressbar progress { background: #d5142b; min-height: 8px; border: none; }
dropdown button { background: #2a1f1c; color: #ffffff; box-shadow: none; border: 1px solid #5a4a44; }
checkbutton { color: #ffffff; }
"""


def label(style="", **options):
    widget = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, **options)
    for name in style.split():
        widget.add_css_class(name)
    return widget


def button(style, clicked):
    widget = Gtk.Button()
    widget.add_css_class(style)
    widget.connect("clicked", lambda _: clicked())
    return widget


def box(vertical, spacing, *children, **options):
    widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                     spacing=spacing, **options)
    for child in children:
        widget.append(child)
    return widget


class Launcher:
    def __init__(self, app, project, file, paths, updated):
        self.project = project
        monitors = Gdk.Display.get_default().get_monitors().get_n_items()
        self.settings = Settings(file, monitors)
        self.sources, self.packages = {}, 0
        self.version = ""
        self.tools = None                       # until they are checked
        self.installer, self.steps, self.current, self.log_path = None, [], -1, None
        self.message, self.show_settings, self.busy, self.closing = "", False, "", False

        self.window = Gtk.ApplicationWindow(application=app, title="Samurai Warriors 2: Xtreme Legends",
                                            default_width=980, default_height=720)
        self.build()
        self.window.connect("close-request", self.on_close)
        self.refresh()
        self.window.present()
        self.start(paths, updated)

    # -- Widgets ------------------------------------------------------------------------

    def build(self):
        # Twice the size it is shown at, for screens with a high density.
        image = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(self.project.root / "sw2xl-recomp-logo.png"), -1, 380, True)
        logo = Gtk.Picture.new_for_paintable(Gdk.Texture.new_for_pixbuf(image))
        logo.set_size_request(image.get_width() // 2, 190)
        header_logo = Gtk.ScrolledWindow(child=logo, hscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                         vscrollbar_policy=Gtk.PolicyType.EXTERNAL)
        header_logo.set_size_request(image.get_width() // 2, 190)
        self.settings_button = button("flat2", self.toggle_settings)
        self.language_button = button("flat2", self.toggle_language)
        buttons = box(False, 8, self.settings_button, self.language_button,
                      halign=Gtk.Align.END, valign=Gtk.Align.START, hexpand=True)
        header = box(False, 0, header_logo, buttons)
        header.add_css_class("header")

        # Install page
        self.heading, self.intro = label("heading"), label("soft")
        cards = box(False, 16, homogeneous=True, margin_top=14)
        self.cards = {}
        for kind in KINDS:
            card = button("card", lambda kind=kind: self.pick(kind))
            title, text = label("cardtitle"), label()
            title.set_xalign(.5)
            text.set_xalign(.5)
            text.set_justify(Gtk.Justification.CENTER)
            icon = Gtk.Image(icon_name=ICONS[kind], pixel_size=52)
            card.set_child(box(True, 10, icon, title, text, valign=Gtk.Align.CENTER))
            card.set_size_request(-1, 190)
            cards.append(card)
            self.cards[kind] = card, title, text
        self.need_text, self.need_command = label(), label("cardtitle", selectable=True)
        self.need_text.set_hexpand(True)
        self.copy_button = button("flat2", lambda: self.window.get_clipboard().set(self.need_command.get_text()))
        self.check_button = button("flat2", lambda: self.background("checking", self.find_tools))
        self.need = box(False, 10, box(True, 4, self.need_text, self.need_command), self.copy_button, self.check_button,
                        margin_top=14)
        self.need.add_css_class("need")
        for item in (self.copy_button, self.check_button):
            item.set_valign(Gtk.Align.CENTER)
        install = box(True, 4, self.heading, self.intro, cards, self.need)

        # Work page
        self.work_heading, self.step_box = label("heading"), box(True, 6)
        self.log = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, left_margin=10, top_margin=8)
        self.scroll = Gtk.ScrolledWindow(child=self.log, vexpand=True, margin_top=10)
        work = box(True, 8, self.work_heading, self.step_box, self.scroll)

        # Settings page
        self.settings_heading, self.settings_note = label("heading"), label("soft")
        self.columns = box(False, 36, homogeneous=True, margin_top=10, margin_bottom=10)
        self.updates_heading = label("cardtitle", margin_top=14)
        self.launcher_text, self.sdk_text = label("soft"), label("soft", margin_top=6)
        self.launcher_button = button("flat2", self.update_launcher)
        self.sdk_button = button("flat2", self.update_sdk)
        settings = box(True, 6, self.settings_heading, self.columns, self.settings_note)
        # It goes under the last column, which has room left.
        self.updates = box(True, 6, self.updates_heading, self.launcher_text, self.launcher_button,
                           self.sdk_text, self.sdk_button)

        self.pages = Gtk.Stack(vexpand=True, margin_top=16, margin_bottom=12, margin_start=32, margin_end=32)
        for name, page in (("install", install), ("work", work), ("settings", settings)):
            self.pages.add_named(Gtk.ScrolledWindow(child=page, hscrollbar_policy=Gtk.PolicyType.NEVER)
                                 if name != "work" else page, name)

        self.bar = Gtk.ProgressBar()
        self.status = label("soft", hexpand=True)
        self.log_button = button("flat2", self.open_log)
        self.other_button = button("flat2", self.other_action)
        self.patch_button = button("flat2", self.install_patch)
        self.voices_button = button("flat2", self.ask_voices)
        self.main_button = button("main", self.main_action)
        for item in (self.log_button, self.other_button, self.patch_button, self.voices_button):
            item.set_valign(Gtk.Align.CENTER)
        footer = box(True, 10, self.bar, box(False, 10, self.status, self.log_button, self.other_button,
                                           self.patch_button, self.voices_button, self.main_button))
        footer.add_css_class("footer")
        self.window.set_child(box(True, 0, header, self.pages, footer))

        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self.on_drop)
        self.window.add_controller(drop)
        self.build_settings()

    def build_settings(self):
        if self.updates.get_parent():
            self.updates.get_parent().remove(self.updates)
        while self.columns.get_first_child():
            self.columns.remove(self.columns.get_first_child())
        for keys in COLUMNS:
            column = box(True, 6)
            self.columns.append(column)
            for key in keys:
                _, values, name = self.settings.choices[key]
                if name is None:
                    check = Gtk.CheckButton(label=get(key), active=self.settings[key] == "true", margin_top=6)
                    check.connect("toggled", lambda w, key=key: self.change(key, "true" if w.get_active() else "false"))
                    column.append(check)
                    continue
                if key == "texts" and not self.project.has("translation/build_translation.py"):
                    continue
                if key == "voices" and not self.project.has_voices:
                    continue
                choice = Gtk.DropDown.new_from_strings([name(v) for v in values])
                choice.set_selected(values.index(self.settings[key]))
                choice.connect("notify::selected", lambda w, _, key=key, values=values: self.change(key, values[w.get_selected()]))
                column.append(label("soft", label=get(key), margin_top=4))
                column.append(choice)
        column.append(self.updates)

    def change(self, key, value):
        self.settings[key] = value

    # -- Background work ----------------------------------------------------------------

    def background(self, busy, work, done=None):
        """Runs work() in another thread and done(result) in this one."""
        self.busy, self.message = busy, ""
        self.refresh()

        def finish(result, error):
            self.busy = ""
            if error:
                self.message = explain(error)
            elif done:
                done(result)
            self.refresh()

        def body():
            try:
                result, error = work(), None
            except Exception as problem:        # shown to the player
                result, error = None, problem
            GLib.idle_add(finish, result, error)

        threading.Thread(target=body, daemon=True).start()

    def find_tools(self):
        self.tools = missing_tools()
        self.version = project_version(self.project)

    def start(self, paths, updated):
        saved = [] if self.project.built else [p for p in (self.settings[k] for k in KINDS) if p and Path(p).exists()]

        def work():
            recover(self.project)
            self.find_tools()
            return self.recognize(saved)[0]

        def done(found):
            self.sources.update(found)
            if updated and not self.project.sdk_outdated and self.settings["rebuild"] != "true":
                self.message = get("status.updated", self.version)
            if paths:
                self.add(paths)

        self.background("checking", work, done)

    def recognize(self, paths):
        found, errors = {}, []
        for path in paths:
            try:
                sources, packages = inspect(path)
                found.update(sources)
                if "dlc" in sources:
                    self.packages = packages
            except Exception as error:          # the other files can still be good
                errors.append(explain(error))
        return found, errors

    def add(self, paths):
        if self.busy or self.installer:
            return
        self.show_settings = False

        def done(result):
            found, errors = result
            self.sources.update(found)
            for kind, path in found.items():
                self.settings[kind] = path
            self.message = "\n".join(dict.fromkeys(errors))

        self.background("checking", lambda: self.recognize(paths), done)

    def on_drop(self, _target, files, _x, _y):
        paths = [f.get_path() for f in files.get_files() if f.get_path()]
        self.add(paths)
        return bool(paths)

    def pick(self, kind):
        if self.busy:
            return
        dialog = Gtk.FileDialog(title=get("pick.dlc") if kind == "dlc" else get(kind + ".title"))

        def chosen(source, result):
            try:
                file = source.select_folder_finish(result) if kind == "dlc" else source.open_finish(result)
            except GLib.Error:                  # closed without choosing
                return
            if file.get_path():
                self.add([file.get_path()])

        (dialog.select_folder if kind == "dlc" else dialog.open)(self.window, None, chosen)

    # -- Actions ------------------------------------------------------------------------

    def toggle_settings(self):
        self.show_settings = not self.show_settings
        self.refresh()

    def toggle_language(self):
        texts.spanish = not texts.spanish
        self.settings["language"] = "es" if texts.spanish else "en"
        self.message = ""
        self.build_settings()
        self.refresh()

    def main_action(self):
        if self.installer:
            self.installer.cancel()
            self.status.set_text(get("canceling"))
            self.main_button.set_sensitive(False)
        elif self.show_settings:
            self.toggle_settings()
        elif self.project.built and "dlc" not in self.sources:
            self.play()
        else:
            self.install(False)

    def other_action(self):
        if self.show_settings:
            self.settings.reset()
            self.build_settings()
        else:
            self.install(True)

    def missing(self):
        if self.project.built or self.project.can_rebuild:
            return []
        return [k for k in KINDS if k not in self.sources and not (k == "iso" and self.project.game_ready)]

    def install(self, rebuild, update=False):
        if self.busy or self.installer or self.missing():
            return
        project = self.project
        dlc_only = not rebuild and project.built and "dlc" in self.sources and project.can_install_dlc
        self.steps, self.current = plan(project, project.can_rebuild, dlc_only, update), -1
        self.message, self.show_settings = "", False
        self.log.get_buffer().set_text("")
        ui = lambda function: lambda *args: GLib.idle_add(lambda: function(*args) and False)
        self.installer = Installer(project, dict(self.sources), ui(self.on_step), ui(self.on_progress), ui(self.on_line))
        self.log_path = self.installer.log_path

        def work():
            try:
                self.installer.run(self.steps)
                return "done"
            except Canceled:
                return "canceled"
            except Exception as error:          # shown to the player
                return error

        def done(result):
            self.installer = None
            if isinstance(result, str):
                self.message = get("status." + result)
                if result == "done":
                    if not dlc_only:
                        self.settings["rebuild"] = "false"
                    if update:
                        self.message = get("status.sdkupdated", project.sdk_tag)
                    else:
                        self.sources.clear()
                elif update:
                    self.message = get("status.sdkkept")
            else:
                self.message = explain(result) + (" " + get("status.sdkkept") if update else "")
            if self.closing:
                self.window.destroy()

        self.background("work", work, done)

    def on_step(self, name):
        self.current = self.steps.index(name)
        self.draw_steps()

    def on_progress(self, value, detail):
        if not self.installer or self.installer.stop.is_set():
            return
        if value is None:
            self.bar.pulse()
        else:
            self.bar.set_fraction(value)
        title = get("step." + self.steps[self.current]) if self.current >= 0 else ""
        self.status.set_text(title + (f"  ·  {detail}" if detail else ""))

    def on_line(self, line):
        buffer = self.log.get_buffer()
        buffer.insert(buffer.get_end_iter(), line + "\n")
        if buffer.get_line_count() > 200:
            buffer.delete(buffer.get_start_iter(), buffer.get_iter_at_line(buffer.get_line_count() - 200)[1])
        place = self.scroll.get_vadjustment()
        place.set_value(place.get_upper())

    def draw_steps(self):
        while self.step_box.get_first_child():
            self.step_box.remove(self.step_box.get_first_child())
        for i, step in enumerate(self.steps):
            mark = "ok" if i < self.current else "active" if i == self.current else "wait"
            self.step_box.append(label("cardtitle" if mark == "active" else "soft",
                                       label=f"{MARKS[mark]}  {get('step.' + step)}"))

    def play(self):
        spanish, japanese = self.chosen()
        self.window.minimize()

        def done(result):
            code, error = result
            if code:
                self.message = get("err.game", error)
            self.window.present()

        self.background("voicing" if japanese else "translating" if spanish else "playing",
                        lambda: play(self.project, self.settings.game_options(), spanish, japanese), done)

    def chosen(self):
        """If the texts are in Spanish and the voices in Japanese."""
        return (self.settings["texts"] == "es" and self.project.can_translate,
                self.settings["voices"] == "ja" and self.project.has_voices)

    def install_patch(self):
        def done(_):
            self.settings["texts"] = "es"
            self.build_settings()
            self.message = get("status.patched")

        self.background("translating", lambda: translate(self.project, again=True), done)

    def update_launcher(self):
        def done(rebuild):
            if rebuild is None:
                self.message = get("status.current")
                return
            if rebuild:
                self.settings["rebuild"] = "true"
            # The new files only take effect in a new process.
            os.execv("/usr/bin/env", ["env", "bash", str(self.project.root / "launcher.sh"), "--updated"])

        self.background("updating", lambda: update_project(self.project), done)

    def update_sdk(self):
        if self.project.sdk_outdated:
            self.install(True, update=True)
            return

        def done(newest):
            tag = self.project.sdk_tag
            self.message = get("status.sdkcurrent", tag) if newest == tag else get("status.sdknewer", tag, newest)

        self.background("updating", lambda: newest_sdk(self.project), done)

    def ask_voices(self):
        dialog = Gtk.AlertDialog(message=get("voices.install"), detail=get("voices.need"),
                                 buttons=[get("back"), get("voices.iso"), get("voices.folder")], cancel_button=0,
                                 default_button=2)

        def answered(source, result):
            try:
                answer = source.choose_finish(result)
            except GLib.Error:
                return
            if answer in (1, 2):
                self.pick_voices(folder=answer == 2)

        dialog.choose(self.window, None, answered)

    def pick_voices(self, folder):
        dialog = Gtk.FileDialog(title=get("voices.pick"))

        def picked(source, result):
            try:
                file = source.select_folder_finish(result) if folder else source.open_finish(result)
            except GLib.Error:                  # closed without choosing
                return
            if file.get_path() and not self.busy:
                self.install_voices(file.get_path())

        (dialog.select_folder if folder else dialog.open)(self.window, None, picked)

    def install_voices(self, game):
        spanish = self.chosen()[0]

        def work():
            if spanish:
                translate(self.project)
            set_voices(self.project, spanish, True, game)

        def done(_):
            self.settings["voices"] = "ja"
            self.build_settings()
            self.message = get("status.voiced")

        self.background("voicing", work, done)

    def open_log(self):
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(self.log_path))).launch(self.window, None, None)

    def on_close(self, _window):
        if not self.installer:
            return False
        dialog = Gtk.AlertDialog(message=get("close.title"), detail=get("close.text"),
                                 buttons=[get("back"), get("cancel")], cancel_button=0, default_button=0)

        def chosen(source, result):
            try:
                accepted = source.choose_finish(result) == 1
            except GLib.Error:
                accepted = False
            if accepted:
                self.closing = True
                if self.installer:              # closes by itself once the commands have stopped
                    self.installer.cancel()
                else:
                    self.window.destroy()

        dialog.choose(self.window, None, chosen)
        return True

    # -- State --------------------------------------------------------------------------

    def refresh(self):
        project, working = self.project, self.installer is not None
        built = project.built
        resume = not built and project.can_rebuild
        for kind, (card, title, text) in self.cards.items():
            source = self.sources.get(kind)
            done = built or resume or (kind == "iso" and project.game_ready)
            title.set_text(get(kind + ".title"))
            text.set_text(get("dlc.count", source.name, self.packages) if source and kind == "dlc" else
                          source.name if source else get("card.ready" if done else kind + ".empty"))
            (card.add_css_class if done or source else card.remove_css_class)("ok")
        self.pages.set_visible_child_name("settings" if self.show_settings else "work" if working else "install")
        self.bar.set_visible(working)
        self.heading.set_text(get("heading.ready" if built else "heading.drop"))
        self.intro.set_text(get("intro.ready" if built else "intro.drop"))
        self.work_heading.set_text(get("work"))
        self.settings_heading.set_text(get("settings"))
        self.settings_note.set_text(get("settings.note") + (get("texts.note") if self.project.can_translate else "") +
                                    (get("voices.note") if self.project.has_voices else ""))
        self.updates_heading.set_text(get("updates"))
        self.launcher_text.set_text(get("updates.launcher", self.version or get("updates.unknown")))
        self.launcher_button.set_label(get("update.launcher"))
        self.launcher_button.set_sensitive(not self.busy)
        outdated = project.sdk_outdated
        self.sdk_text.set_text(get("updates.sdkold" if outdated else "updates.sdk", project.sdk_in_use or "-", project.sdk_tag))
        self.sdk_button.set_label(get("update.sdk"))
        # Installing the game already downloads the right version.
        self.sdk_button.set_sensitive(built and not self.busy and self.tools is not None and not (outdated and self.tools[0]))
        self.language_button.set_label(get("language"))
        self.settings_button.set_label(get("settings"))
        self.settings_button.set_visible(not self.show_settings)
        self.draw_steps()

        needed, command = self.tools or ([], "")
        self.need.set_visible(bool(needed) and not built)
        self.need_text.set_text(get("need" if command else "need.manual", ", ".join(needed)))
        self.need_command.set_text(command)
        self.need_command.set_visible(bool(command))
        self.copy_button.set_visible(bool(command))
        self.copy_button.set_label(get("copy"))
        self.check_button.set_label(get("check"))
        self.check_button.set_sensitive(not self.busy)

        missing, new_dlc = self.missing(), "dlc" in self.sources
        self.main_button.set_label(get("cancel" if working else "back" if self.show_settings else
                                       ("install.dlc" if new_dlc else "play") if built else
                                       "resume" if resume else "install"))
        self.main_button.set_sensitive(working or self.show_settings or (
            not self.busy and not missing and (built or (self.tools is not None and not needed))))
        self.other_button.set_label(get("reset" if self.show_settings else "rebuild"))
        self.other_button.set_visible(self.show_settings or (
            built and not self.busy and self.tools is not None and not needed and project.can_rebuild))
        self.patch_button.set_label(get("patch.again" if project.translated else "patch.install"))
        self.patch_button.set_visible(built and project.can_translate and not self.busy and not self.show_settings)
        self.voices_button.set_label(get("voices.again" if project.has_voices else "voices.install"))
        self.voices_button.set_visible(built and project.can_change_voices and not self.busy and not self.show_settings)
        self.log_button.set_label(get("openlog"))
        self.log_button.set_visible(self.log_path is not None and not working and not self.show_settings)
        if working:
            return                              # the installer writes its own status
        titles = ", ".join(get(k + ".title") for k in missing)
        self.status.set_text(
            get("checking") if self.busy == "checking" else
            get("status." + self.busy) if self.busy else
            self.message if self.show_settings else self.message or (
                get("status.dlc") if built and new_dlc else
                get("status.sdkold", project.sdk_tag) if outdated else
                get("status.rebuild") if built and self.settings["rebuild"] == "true" else
                get("status.ready", self.saves()) if built else
                get("status.resume") if resume else
                get("status.missing", titles, 3 - len(missing)) if missing else
                get("status.needtools") if needed else get("status.install", project.game)))

    def saves(self):
        return self.project.saves(*self.chosen())


def run(project, file, paths, updated=False):
    # Its own instance each time: the files of a second call must not be lost.
    app = Gtk.Application(application_id="io.github.gargadon.sw2xl", flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activate(app):
        style = Gtk.CssProvider()
        style.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        app.launcher = Launcher(app, project, file, [str(Path(p).absolute()) for p in paths], updated)

    app.connect("activate", activate)
    app.run([])
