"""Build Control Centre, install it in a clean environment and open the demo from another folder.

    python tools/check_install.py

This catches files that work in a checkout but were left out of the installed package.
"""

import os
import subprocess
import sys
import tempfile
import tomllib
import venv
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
LOOK = """
import importlib, importlib.metadata, sys
from pathlib import Path
import terminal_ui
folder = Path(terminal_ui.__file__).parent
assert Path(sys.prefix).resolve() in folder.resolve().parents, f"Imported from {folder}, not the installed copy."
assert importlib.metadata.version("actualic-control-centre") == sys.argv[1], "The installed version is different."
found = {path.relative_to(folder).as_posix() for path in folder.rglob("*.py")}
missing = sorted(set(sys.argv[2:]) - found)
assert not missing, f"Left out of the package: {missing}"
for name in sorted(found - {"chat/__main__.py"}):
    importlib.import_module(".".join(("terminal_ui", *name.removesuffix(".py").removesuffix("/__init__").split("/"))).removesuffix(".__init__"))
print(f"{len(found)} files installed and loaded.")
"""


def main():
    expected = [path.relative_to(PROJECT / "terminal_ui").as_posix() for path in (PROJECT / "terminal_ui").rglob("*.py")]
    environment = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"} | {"PYTHONUTF8": "1"}

    with tempfile.TemporaryDirectory() as tmp:
        def run(*command):
            subprocess.run([str(part) for part in command], cwd=tmp, env=environment, check=True, timeout=600)

        run(sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--wheel-dir", tmp, PROJECT)
        wheel, = Path(tmp).glob("actualic_control_centre-*.whl")
        home = Path(tmp) / "clean"
        venv.create(home, with_pip=True)
        scripts = home / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        run(python, "-m", "pip", "install", "--quiet", f"{wheel}[demo]")
        run(python, "-c", LOOK, VERSION, *expected)
        terminal = scripts / ("actualic-control-centre-terminal" + (".exe" if os.name == "nt" else ""))
        run(terminal, "--demo", "--plain")
        run(terminal, "--demo", "-c", "help")
    print(f"Control Centre {VERSION} installs and opens on its own.")


if __name__ == "__main__":
    main()
