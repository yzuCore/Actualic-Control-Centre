"""A chat room: people connect, say who they are with the room key, then talk.

It keeps the last messages in memory only, so they're gone when the room closes. Every line is capped and
checked, a wrong key waits a second before the answer, and someone who talks too fast is asked to slow down.
"""

import asyncio
from collections import deque
import hmac
import itertools
import logging
import secrets
import time

from .protocol import HISTORY, MAX_LINE, MAX_TEXT, ProtocolError, clean_text, decode, encode, person

log = logging.getLogger("actualic.chat")
HELLO_SECONDS = 10
WRONG_KEY_DELAY = 1.0
MAX_PEOPLE = 50
BURST, WINDOW = 5, 5.0  # at most five messages in any five seconds
SEND_SECONDS = 5


def new_key():
    return secrets.token_urlsafe(18)


class Member:
    def __init__(self, writer, face):
        self.writer, self.face, self.sent = writer, face, deque(maxlen=BURST)


class Room:
    def __init__(self, key, name="Actualic", clock=time.time, wrong_key_delay=WRONG_KEY_DELAY):
        if not key or len(key) < 8:
            raise ValueError("A room key needs at least eight characters.")
        self.key, self.name, self.clock, self.wrong_key_delay = key, name, clock, wrong_key_delay
        self.members, self.history, self.ids = [], deque(maxlen=HISTORY), itertools.count(1)

    def people(self):
        return [member.face for member in self.members]

    def unique(self, name):
        taken = {member.face["name"].casefold() for member in self.members}
        if name.casefold() not in taken:
            return name
        return next(f"{name[:21]} {n}" for n in itertools.count(2) if f"{name[:21]} {n}".casefold() not in taken)

    async def send(self, member, message):
        try:
            member.writer.write(encode(message))
            await asyncio.wait_for(member.writer.drain(), SEND_SECONDS)
            return True
        except (OSError, asyncio.TimeoutError, ProtocolError):
            return False

    async def broadcast(self, message, skip=None):
        gone = [m for m in list(self.members) if m is not skip and not await self.send(m, message)]
        for member in gone:  # too slow or vanished: let them go rather than hold everyone up
            await self.leave(member)

    async def leave(self, member):
        if member in self.members:
            self.members.remove(member)
            member.writer.close()
            await self.broadcast({"type": "left", **member.face, "people": self.people()})

    def too_fast(self, member):
        now = self.clock()
        if len(member.sent) == BURST and now - member.sent[0] < WINDOW:
            return True
        member.sent.append(now)
        return False

    async def handle(self, reader, writer):
        member = None
        try:
            line = await asyncio.wait_for(reader.readline(), HELLO_SECONDS)
            hello = decode(line)
            key = hello.get("key") if isinstance(hello.get("key"), str) else ""
            if hello["type"] != "hello" or not hmac.compare_digest(key.encode(), self.key.encode()):
                await asyncio.sleep(self.wrong_key_delay)
                writer.write(encode({"type": "refused", "words": "That room key isn't right."}))
                await writer.drain()
                return
            if len(self.members) >= MAX_PEOPLE:
                writer.write(encode({"type": "refused", "words": "This room is full."}))
                await writer.drain()
                return
            face = person(hello)
            face["name"] = self.unique(face["name"])
            member = Member(writer, face)
            self.members.append(member)
            await self.send(member, {"type": "welcome", "room": self.name, "you": face, "people": self.people(),
                                     "history": list(self.history)})
            await self.broadcast({"type": "joined", **face, "people": self.people()}, skip=member)
            while member in self.members:
                line = await reader.readline()
                if not line:
                    break
                try:
                    message = decode(line)
                except ProtocolError:
                    continue
                if message["type"] == "ping":
                    await self.send(member, {"type": "pong"})
                elif message["type"] == "say":
                    text = clean_text(message.get("text"), MAX_TEXT)
                    if not text:
                        continue
                    if self.too_fast(member):
                        await self.send(member, {"type": "notice", "words": "Slow down a little."})
                        continue
                    said = {"type": "message", "id": next(self.ids), "at": self.clock(), **member.face, "text": text}
                    self.history.append(said)
                    await self.broadcast(said)
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ValueError,
                ProtocolError, OSError):
            pass
        finally:
            if member is not None:
                await self.leave(member)
            writer.close()


async def serve(room, host="127.0.0.1", port=8770, ssl=None, ready=None):
    """Run a room until cancelled. `ready(server)` is called once it's listening."""
    server = await asyncio.start_server(room.handle, host, port, limit=MAX_LINE, ssl=ssl)
    if ready:
        ready(server)
    async with server:
        await server.serve_forever()
