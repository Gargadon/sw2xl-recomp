"""Usage: launcher.sh [--install] [--spanish] [--japanese=GAME] [--play] [--no-window]
                   [--update-launcher] [--update-rexglue] [ISO, patch or DLC folder ...]

Without arguments it opens the window. --install, --spanish (installs the Spanish
patch), --japanese=GAME (installs the Japanese voices from the folder or ISO of Sengoku
Musou 2 with Moushouden), --update-launcher (brings the launcher and the project to the
published version), --update-rexglue (builds the game with the ReXGlue version of the
project) and --play work in the terminal, also without a graphical toolkit.
"""
import locale
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import texts
from installer import (Installer, Project, missing_tools, newest_sdk, plan, play, project_version, recover, set_voices,
                       translate, update_project)
from settings import Settings
from sources import UserError, explain, inspect
from texts import get


def system_is_spanish():
    try:
        locale.setlocale(locale.LC_MESSAGES, "")
    except locale.Error:
        pass
    names = [os.environ.get(k, "") for k in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")]
    return next((n for n in names if n), "").startswith("es")


def console(project, settings, args):
    recover(project)
    if "--update-launcher" in args:
        print(get("status.updating"))
        rebuild = update_project(project)
        if rebuild:
            settings["rebuild"] = "true"
        print(get("status.current") if rebuild is None else get("status.updated", project_version(project)))
        rest = [a for a in args if a != "--update-launcher"]
        if rebuild is not None and rest:        # the rest needs the new files
            os.execv(sys.executable, [sys.executable, __file__, *rest])
        if project.sdk_outdated:
            print(get("status.sdkold", project.sdk_tag))
        elif rebuild and project.built:
            print(get("status.rebuild"))
    sources = {}
    for path in [settings[k] for k in ("iso", "tu", "dlc")] + [a for a in args if not a.startswith("--")]:
        if path:
            try:
                sources.update(inspect(path)[0])
            except UserError as error:
                if path in args:
                    raise
    update = "--update-rexglue" in args
    if update and not project.sdk_outdated:
        if not project.built:
            raise UserError("err.notinstalled")
        newest, tag = newest_sdk(project), project.sdk_tag
        print(get("status.sdkcurrent", tag) if newest == tag else get("status.sdknewer", tag, newest))
        update = False
    if "--install" in args or update:
        rebuild = project.can_rebuild
        needed = [] if rebuild or update else [k for k in ("iso", "tu", "dlc") if k not in sources and not (k == "iso" and project.game_ready)]
        if needed:
            raise UserError("err.console", ", ".join(get(k + ".title") for k in needed))
        tools, command = missing_tools()
        if tools:
            sys.exit(get("need" if command else "need.manual", ", ".join(tools)) + ("\n  " + command if command else ""))
        for key, path in sources.items():
            settings[key] = path

        def progress(value, detail):
            if value is not None and sys.stdout.isatty():
                print(f"\r{value:4.0%}  {detail}   ", end="", flush=True)

        def step(name):
            print("\n== " + get("step." + name))

        installer = Installer(project, sources, step, progress, lambda line: None)
        try:
            installer.run(plan(project, rebuild, False, update))
        except KeyboardInterrupt:
            installer.cancel()
            sys.exit("\n" + get("status.sdkkept" if update else "status.canceled"))
        except (UserError, OSError) as error:
            sys.exit(f"\n{explain(error)}\n{installer.log_path}")
        settings["rebuild"] = "false"
        print("\n" + get("status.done"))
    if "--spanish" in args:
        if not project.can_translate:
            raise UserError("err.notinstalled")
        print(get("status.translating"))
        translate(project, again=True)
        settings["texts"] = "es"
        print(get("status.patched"))
    spanish = settings["texts"] == "es" and project.can_translate
    game = next((a.partition("=")[2] for a in args if a.startswith("--japanese=")), None)
    if game is not None:
        if not project.can_change_voices:
            raise UserError("err.notinstalled")
        print(get("status.voicing"))
        if spanish:
            translate(project)
        set_voices(project, spanish, True, Path(game).absolute())
        settings["voices"] = "ja"
        print(get("status.voiced"))
    if "--play" in args:
        code, error = play(project, settings.game_options(), spanish, settings["voices"] == "ja" and project.has_voices)
        if code:
            sys.exit(get("err.game", error))


def main():
    root = Path(__file__).resolve().parents[2]
    texts.spanish = system_is_spanish()
    project, args = Project(root), sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__.strip())
        return
    file = root / "launcher.ini"
    language = Settings(file)["language"]
    if language:
        texts.spanish = language == "es"
    try:
        if {"--install", "--spanish", "--japanese", "--play", "--no-window", "--update-launcher", "--update-rexglue"} & {a.partition("=")[0] for a in args}:
            console(project, Settings(file), args)
            return
        try:
            import window
        except (ImportError, ValueError) as error:
            sys.exit(f"{get('err.gtk')}\n{error}\n\n{__doc__.strip()}")
        window.run(project, file, [a for a in args if not a.startswith("--")], "--updated" in args)
    except UserError as error:
        sys.exit(explain(error))


if __name__ == "__main__":
    main()
