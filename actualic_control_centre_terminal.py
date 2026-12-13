"""Standalone entry point for Actualic's animated terminal Control Centre."""

import argparse
from pathlib import Path
import sys


def bot_folder(folder):
    folder = Path(folder).expanduser().resolve()
    if not all(
        (folder / file).is_file()
        for file in ("bot.py", "management/control_centre/live.py", "management/control_centre/__main__.py")
    ):
        raise ValueError("Choose the Actualic-Bot folder that contains bot.py and the management folder.")
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--bot-folder", type=Path, default=Path.cwd())
    options, forwarded = parser.parse_known_args(argv)
    try:
        folder = bot_folder(options.bot_folder)
    except ValueError as error:
        parser.error(str(error))
    sys.path.insert(0, str(folder))
    try:
        from management.control_centre.__main__ import main as terminal

        return terminal(forwarded)
    finally:
        sys.path.remove(str(folder))


if __name__ == "__main__":
    raise SystemExit(main())
