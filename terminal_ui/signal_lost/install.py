"""Fetching the full game for the shell's other phrase, when it isn't already on this PC.

The download is one zip, checked against a fingerprint fixed here before anything is unpacked, and kept to
the files it should hold. Nothing runs unless the fingerprint matches.
"""

import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request
import zipfile

from .story import real_game

GAME_PHRASE = "connect >> %station7.exe"
DOWNLOAD = "https://github.com/yzuCore/Actualic-Control-Centre/releases/download/v0.4.0/signal-7.zip"
SHA256 = "f07b142f044e4818b5d4ca90b6383f69346f9dbe880183d77cef4815d22ba194"
EXPECTED = {"station7.exe", "libgodotopenxrvendors.dll"}
MAX_BYTES = 400 * 1024 * 1024
NAME = "station7.exe"


def is_game_phrase(line):
    return line.strip().casefold() == GAME_PHRASE.casefold()


def install_folder():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "actualic-control-centre" / "station7"


def find_game(folder=None):
    """The game beside this checkout, or one installed before. None if neither."""
    found = real_game()
    if found:
        return found
    installed = Path(folder or install_folder()) / NAME
    return installed if installed.is_file() else None


def available():
    """Whether this platform can fetch it: there's only a Windows build, and only once it's been published."""
    return sys.platform == "win32" and set(SHA256) != {"0"}


def megabytes(count):
    return f"{count / 1024 / 1024:.1f} MB"


def install(progress=lambda done, total: None, folder=None, url=DOWNLOAD, digest=SHA256, opener=urllib.request.urlopen,
            stage=lambda words: None):
    """Download, check and unpack the game. Returns the path to run; raises ValueError with plain words.

    `progress(done, total)` follows the download; `stage(words)` hears each step, for the log.
    """
    folder = Path(folder or install_folder())
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        temp = Path(temp)
        archive = temp / "signal.zip"
        try:
            with opener(url, timeout=30) as response, archive.open("wb") as out:
                total = int(response.headers.get("Content-Length") or 0)
                stage(f"downloading {url.rsplit('/', 1)[-1]}" + (f" ({megabytes(total)})" if total else "")
                      + f" from {url.split('/')[2]}")
                if total > MAX_BYTES:
                    raise ValueError("The download is far bigger than it should be, so it was refused.")
                done, hasher = 0, hashlib.sha256()
                while chunk := response.read(1024 * 256):
                    done += len(chunk)
                    if done > MAX_BYTES:
                        raise ValueError("The download is far bigger than it should be, so it was refused.")
                    hasher.update(chunk)
                    out.write(chunk)
                    progress(done, total)
        except OSError as error:
            raise ValueError(f"Couldn't download it ({getattr(error, 'reason', None) or type(error).__name__}).") from None
        stage(f"downloaded {megabytes(done)}; checking its fingerprint")
        if hasher.hexdigest() != digest.lower():
            raise ValueError("The download didn't match its fingerprint, so nothing was installed.")
        stage(f"fingerprint matches (sha256 {digest[:12]}…)")
        try:
            with zipfile.ZipFile(archive) as pack:
                names = {info.filename for info in pack.infolist() if not info.is_dir()}
                if names != EXPECTED or any("/" in n or "\\" in n or ".." in n for n in names):
                    raise ValueError("The download held unexpected files, so nothing was installed.")
                unpacked = temp / "game"
                unpacked.mkdir()
                for name in sorted(names, reverse=True):
                    stage(f"unpacking {name} ({megabytes(pack.getinfo(name).file_size)})")
                    with pack.open(name) as source, (unpacked / name).open("wb") as target:
                        shutil.copyfileobj(source, target)
        except zipfile.BadZipFile:
            raise ValueError("The download wasn't a working zip, so nothing was installed.") from None
        old = folder.with_name(folder.name + ".old")
        shutil.rmtree(old, ignore_errors=True)
        if folder.exists():
            folder.rename(old)
        unpacked.rename(folder)
        shutil.rmtree(old, ignore_errors=True)
    stage(f"installed to {folder}")
    return folder / NAME
