"""Open the original terminal interface for a local Actualic checkout."""

import argparse
import base64
from dataclasses import replace
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parent
PREFERENCE = PROJECT / ".actualic-bot-folder"
OFFICIAL_APPS = {b"1547018483940982844", b"1575483811410616351"}


def bot_folder(folder):
    folder = Path(folder).expanduser().resolve()
    if not all((folder / name).is_file() for name in ("bot.py", "management/control_centre/live.py")):
        raise ValueError("Choose your self-hosted Actualic folder containing bot.py.")
    return folder


def check_self_hosted(folder):
    from dotenv import dotenv_values

    if (folder / "config/vps-console.local.json").exists():
        raise ValueError("Choose a self-hosted bot folder without operator VPS configuration.")
    token = os.environ.get("DISCORD_TOKEN")
    if token is None:
        token = dotenv_values(folder / "config/.env").get("DISCORD_TOKEN")
    prefix = (token or "").partition(".")[0]
    try:
        application = base64.urlsafe_b64decode(prefix + "=" * (-len(prefix) % 4))
    except (ValueError, TypeError):
        return
    if application in OFFICIAL_APPS:
        raise ValueError("Use a Discord application created for your own self-hosted bot.")


def local_backend(folder):
    check_self_hosted(folder)
    from management.control_centre.live import LocalBackend

    class SelfHosted(LocalBackend):
        classic = False

        def actions(self):
            def gated(action):
                def run(instance, emit):
                    check_self_hosted(folder)
                    return action.run(instance, emit)
                return replace(action, run=run)

            allowed = {"Start", "Stop", "Restart", "Backup", "Maintenance", "Diagnostics", "Servers", "Export"}
            return [gated(action) for action in super().actions() if action.label in allowed]

    return SelfHosted()


def find_bot_folder(folder):
    if folder is not None:
        return bot_folder(folder)
    candidates = [Path.cwd(), *(place / name for place in (PROJECT.parent, PROJECT) for name in ("Actualic", "Actualic-Bot"))]
    try:
        saved = PREFERENCE.read_text(encoding="utf-8").strip()
        if saved:
            candidates.insert(0, Path(saved))
    except (OSError, UnicodeError):
        pass
    for candidate in candidates:
        try:
            return bot_folder(candidate)
        except ValueError:
            continue
    if not sys.stdin.isatty():
        raise ValueError("Pass --bot-folder with the path to your self-hosted Actualic checkout.")
    answer = input("Path to your self-hosted Actualic folder > ").strip().strip('"')
    if not answer:
        raise ValueError("No bot folder selected.")
    folder = bot_folder(answer)
    if (folder / "config/vps-console.local.json").exists():
        raise ValueError("Choose a self-hosted bot folder without operator VPS configuration.")
    try:
        PREFERENCE.write_text(str(folder), encoding="utf-8")
    except OSError:
        pass
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot-folder", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--replay", type=Path)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--shell", action="store_true")
    parser.add_argument("-c", "--command")
    parser.add_argument("--plain", action="store_true")
    parser.add_argument("--reduced-motion", action="store_true")
    parser.add_argument("--quality", choices=("high", "medium", "low"))
    args = parser.parse_args(argv)
    try:
        folder = PROJECT if args.demo else find_bot_folder(args.bot_folder)
    except (ValueError, EOFError) as error:
        parser.error(str(error))
    interpreter = folder / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    if interpreter.is_file() and Path(sys.executable).absolute() != interpreter.absolute():
        forwarded = sys.argv[1:] if argv is None else argv
        return subprocess.call([str(interpreter), "-B", __file__, *forwarded, "--bot-folder", str(folder)])
    if not args.demo:
        sys.path.insert(0, str(folder))
    try:
        if args.demo:
            from terminal_ui.demo import DemoBackend
            backend = DemoBackend()
        elif args.replay:
            from terminal_ui.replay import ReplayBackend, folder as replay_folder
            recording = args.replay if args.replay.is_file() else replay_folder(folder / "runtime") / args.replay
            backend = ReplayBackend(recording, speed=args.speed)
        else:
            backend = local_backend(folder)
        if args.shell or args.command:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8")
            from terminal_ui.shell import repl, split_commands
            return repl(backend, split_commands(args.command) if args.command else None)
        if args.plain or not (sys.stdin.isatty() and sys.stdout.isatty()):
            from terminal_ui.status import LABELS, classify, duration
            if backend.demo:
                print("Demo · Simulated activity")
            for name, snapshot in backend.snapshots().items():
                print(f"{name} · {LABELS[classify(snapshot)][0]} · {snapshot.version or '—'} · up {duration(snapshot.uptime)}")
            return 0
        if any(importlib.util.find_spec(name) is None for name in ("numpy", "textual")):
            if args.demo:
                parser.error('Install demo dependencies with: python -m pip install ".[demo]"')
            parser.error("Install the bot's config/requirements-console.txt to use the animated terminal.")
        from terminal_ui.app import ControlCentre
        reduced = args.reduced_motion or os.environ.get("ACTUALIC_REDUCED_MOTION") == "1"
        ControlCentre(backend, reduced_motion=reduced, quality=args.quality, record=args.record).run()
        return 0
    except (ImportError, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
