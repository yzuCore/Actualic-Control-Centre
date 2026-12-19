"""Host a chat room.

    py -m terminal_ui.chat serve                    this PC only (127.0.0.1)
    py -m terminal_ui.chat serve --lan              everyone on your network
    py -m terminal_ui.chat serve --host 0.0.0.0 --port 8770 --cert c.pem --keyfile k.pem

The room key is made on first use and kept (locked to this account) for next time; --new-key makes another.
Give people the address and the key. Messages live in memory only.
"""

import argparse
import asyncio
import socket
import ssl
import sys

from . import profile
from .protocol import PORT
from .server import Room, new_key, serve


def lan_address():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))  # no packet is sent; this only picks the outgoing interface
            return probe.getsockname()[0]
    except OSError:
        return "this PC's address"


def host_key(fresh=False):
    """The key this PC's room uses, made once and then kept."""
    home = profile.folder() / "host"
    key = "" if fresh else profile.load_key(home)
    if not key:
        key = new_key()
        profile.save_key(key, home)
    return key


def main(argv=None):
    parser = argparse.ArgumentParser(prog="chat", description="Host a Control Centre chat room.")
    actions = parser.add_subparsers(dest="action", required=True)
    run = actions.add_parser("serve", help="Host a room until Ctrl+C.")
    run.add_argument("--host", default="127.0.0.1")
    run.add_argument("--lan", action="store_true", help="Listen on every network (same as --host 0.0.0.0).")
    run.add_argument("--port", type=int, default=PORT)
    run.add_argument("--name", default="Actualic")
    run.add_argument("--new-key", action="store_true")
    run.add_argument("--cert", help="TLS certificate, so people join with tls://")
    run.add_argument("--keyfile", help="TLS private key for --cert")
    options = parser.parse_args(argv)
    host = "0.0.0.0" if options.lan else options.host
    context = None
    if options.cert:
        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        context.load_cert_chain(options.cert, options.keyfile)
    key = host_key(options.new_key)
    shown = lan_address() if host == "0.0.0.0" else host
    scheme = "tls://" if context else ""

    def ready(_):
        print(f"Room \"{options.name}\" is open.")
        print(f"  Address  {scheme}{shown}:{options.port}")
        print(f"  Key      {key}")
        print("Give both to the people you want in. Ctrl+C closes the room.")
        if host == "0.0.0.0":
            print("Anyone on this network who has the key can join.")

    try:
        asyncio.run(serve(Room(key, options.name[:40]), host, options.port, ssl=context, ready=ready))
    except KeyboardInterrupt:
        print("Room closed.")
    except OSError as error:
        print(f"Couldn't open the room: {error.strerror or error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
