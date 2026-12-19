"""The app's side of the chat: one connection that keeps going while the chat screen is closed.

It holds the recent messages and who's here, counts what arrived unseen, and tells whoever is listening (the
chat screen, the notice line) when anything changes.
"""

import asyncio
from collections import deque

from . import profile
from .client import ChatClient

KEPT = 200


class ChatHub:
    def __init__(self, display_name=None, home=None, client=ChatClient):
        self.home, self.client_class, self.display_name = home, client, display_name
        self.messages, self.people, self.listeners = deque(maxlen=KEPT), [], []
        self.room, self.you, self.client, self.task = None, None, None, None
        self.status = {"state": "off", "words": "Not connected. Open settings (,) to add a room."}
        self.unread, self.watching = 0, False

    def face(self):
        mine = profile.load(self.home)
        return {"name": mine["name"] or self.display_name or "someone", "avatar": mine["avatar"],
                "colour": mine["colour"]}

    def ready(self):
        """(address, key) if both are set, else None."""
        address, key = profile.load(self.home)["address"], profile.load_key(self.home)
        return (address, key) if address and key else None

    def start(self):
        """Connect (again) with the saved settings. Returns words for the notice line."""
        self.stop()
        found = self.ready()
        if not found:
            self._status("off", "Add the room's address and key in settings (,) first.")
            return self.status["words"]
        try:
            self.client = self.client_class(found[0], found[1], self.face(), self._event)
        except ValueError as error:
            self._status("off", str(error))
            return self.status["words"]
        self.task = asyncio.get_running_loop().create_task(self.client.run())
        return "Joining the chat…"

    def stop(self):
        if self.client:
            self.client.stop()
        if self.task:
            self.task.cancel()
        self.client = self.task = None
        self.people = []
        self._status("off", "Not connected.")

    async def say(self, text):
        if not self.client or not self.client.connected:
            raise ConnectionError("Not connected to the room yet.")
        return await self.client.say(text)

    def listen(self, callback):
        self.listeners.append(callback)
        return lambda: self.listeners.remove(callback) if callback in self.listeners else None

    def seen(self):
        self.unread = 0

    def _status(self, state, words):
        self.status = {"state": state, "words": words}
        self._tell("status", self.status)

    def _event(self, kind, data):
        if kind == "status":
            self.status = data
        elif kind == "welcome":
            self.room, self.you, self.people = data["room"], data["you"], data["people"]
            self.messages.clear()
            self.messages.extend(data["history"])
        elif kind == "message":
            self.messages.append(data)
            if not self.watching and (not self.you or data["name"] != self.you["name"]):
                self.unread += 1
        elif kind in ("joined", "left"):
            self.people = data["people"]
        self._tell(kind, data)

    def _tell(self, kind, data):
        for callback in list(self.listeners):
            try:
                callback(kind, data)
            except Exception:  # one broken listener mustn't stop the chat
                pass
