"""The chat screen: messages with each person's picture, who's here, and a line to type on."""

from datetime import datetime
import time

from rich.table import Table
from rich.text import Text
from textual import on
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Input, RichLog, Static

from ..palette import AMBER, BG, CYAN, DIM, FAINT, GREEN, LINE, LINE_HI, PANEL, PURPLE, RAISED, RED, RULE, TEXT
from .avatars import render
from .protocol import MAX_TEXT

COLOURS = {"purple": PURPLE, "amber": AMBER, "green": GREEN, "cyan": CYAN, "red": RED, "text": TEXT}
STATES = {"connected": (GREEN, "●"), "connecting": (AMBER, "◌"), "offline": (RED, "○"), "refused": (RED, "×"),
          "off": (FAINT, "○")}
GROUP_SECONDS = 180  # messages from one person this close together share a picture


def colour(name):
    return COLOURS.get(name, PURPLE)


def message_block(message, follows=False):
    """One message: the picture and name, or just the text when it follows the same person's last one."""
    body = Text(message["text"], style=TEXT)
    grid = Table.grid(padding=(0, 1))
    grid.add_column(width=8, no_wrap=True)
    grid.add_column(ratio=1)
    if follows:
        grid.add_row("", body)
        return grid
    head = Text(message["name"], style=f"bold {colour(message['colour'])}")
    head.append(f"  {datetime.fromtimestamp(message['at']):%H:%M}", style=FAINT)
    head.append("\n")
    head.append_text(body)
    grid.add_row(render(message["avatar"], PANEL.lstrip("#")), head)
    return grid


class ChatScreen(Screen):
    BINDINGS = [Binding("escape", "leave", "Back"), Binding("f2", "settings", "Settings"),
                Binding("ctrl+r", "reconnect", "Reconnect")]
    DEFAULT_CSS = f"""
    ChatScreen {{ background: {BG}; }}
    ChatScreen #chat-top {{ height: 1; padding: 0 2; background: {BG}; }}
    ChatScreen #chat-body {{ height: 1fr; }}
    ChatScreen #messages {{ width: 1fr; border: round {LINE}; background: {PANEL}; padding: 0 1;
                            scrollbar-size-vertical: 1; scrollbar-color: {RULE}; scrollbar-background: {PANEL};
                            border-title-color: {DIM}; }}
    ChatScreen #people {{ width: 30; border: round {LINE}; background: {PANEL}; padding: 0 1;
                          border-title-color: {DIM}; overflow-y: auto; }}
    ChatScreen.narrow #people {{ display: none; }}
    ChatScreen #say {{ height: 3; background: {RAISED}; color: {TEXT}; border: tall {LINE}; }}
    ChatScreen #say:focus {{ border: tall {LINE_HI}; }}
    ChatScreen #chat-keys {{ height: 1; padding: 0 2; background: {BG}; }}
    """

    def __init__(self, hub):
        super().__init__()
        self.hub, self.unlisten, self.last = hub, None, None
        self.log_view = RichLog(id="messages", wrap=True, markup=False, highlight=False, min_width=20, max_lines=400)
        self.log_view.border_title = "CHAT"
        self.people_view = Static(id="people")
        self.people_view.border_title = "HERE"

    def compose(self):
        yield Static(id="chat-top")
        with Horizontal(id="chat-body"):
            yield self.log_view
            yield self.people_view
        yield Input(id="say", placeholder="Say something · Enter sends · Esc goes back", max_length=MAX_TEXT)
        keys = Text()
        for key, words in (("enter", "send"), ("f2", "settings"), ("ctrl+r", "reconnect"), ("esc", "back")):
            keys.append(f"{key} ", style=f"bold {PURPLE}")
            keys.append(f"{words}  ", style=DIM)
        yield Static(keys, id="chat-keys")

    def on_mount(self):
        self.hub.watching = True
        self.hub.seen()
        self.unlisten = self.hub.listen(self.heard)
        self.set_class(self.size.width < 80, "narrow")
        self.redraw()
        self.query_one("#say", Input).focus()

    def on_unmount(self):
        self.hub.watching = False
        if self.unlisten:
            self.unlisten()

    def on_resize(self, event):
        self.set_class(event.size.width < 80, "narrow")

    def redraw(self):
        self.log_view.clear()
        self.last = None
        if not self.hub.messages:
            self.log_view.write(Text("No messages yet. Say hello.", style=FAINT))
        for message in self.hub.messages:
            self.add(message)
        self.show_people()
        self.show_status()

    def add(self, message):
        follows = (self.last is not None and self.last["name"] == message["name"]
                   and message["at"] - self.last["at"] < GROUP_SECONDS)
        if not follows and self.log_view.lines:
            self.log_view.write(Text(""))  # a gap before each new speaker, so pictures don't run together
        self.log_view.write(message_block(message, follows))
        self.last = message

    def show_people(self):
        text = Text()
        for face in self.hub.people:
            text.append_text(render(face["avatar"], PANEL.lstrip("#")))
            text.append("\n")
            text.append(face["name"], style=f"bold {colour(face['colour'])}")
            if self.hub.you and face["name"] == self.hub.you["name"]:
                text.append(" (you)", style=FAINT)
            text.append("\n\n")
        if not self.hub.people:
            text.append("Nobody here yet.", style=FAINT)
        self.people_view.update(text)
        self.people_view.border_title = f"HERE · {len(self.hub.people)}"

    def show_status(self):
        state = self.hub.status.get("state", "off")
        tint, mark = STATES.get(state, STATES["off"])
        line = Text()
        line.append(f"{mark} ", style=f"bold {tint}")
        line.append(self.hub.room or "Chat", style=f"bold {TEXT}")
        line.append(f"  {self.hub.status.get('words', '')}", style=DIM)
        self.query_one("#chat-top", Static).update(line)
        self.log_view.border_title = f"CHAT · {self.hub.room}" if self.hub.room else "CHAT"

    def heard(self, kind, data):
        if kind == "welcome":
            self.redraw()
        elif kind == "message":
            if self.last is None and len(self.hub.messages) == 1:
                self.log_view.clear()
            self.add(data)
        elif kind in ("joined", "left"):
            self.show_people()
            note = Text(f"{data['name']} {'joined' if kind == 'joined' else 'left'}", style=FAINT)
            note.append(f"  {time.strftime('%H:%M')}", style=RULE)
            self.log_view.write(note)
            self.last = None
        elif kind == "notice":
            self.notify(data["words"], timeout=3)
        elif kind == "status":
            self.show_status()
            if data.get("state") in ("off", "refused", "offline"):
                self.show_people()

    @on(Input.Submitted, "#say")
    async def send(self, event):
        text = event.value.strip()
        if not text:
            return
        try:
            await self.hub.say(text)
        except (ConnectionError, OSError, ValueError) as error:
            self.notify(str(error) or "Couldn't send that.", severity="warning", timeout=3)
            return
        event.input.value = ""

    def action_leave(self):
        self.dismiss()

    def action_reconnect(self):
        self.notify(self.hub.start(), timeout=2)

    def action_settings(self):
        open_settings = getattr(self.app, "action_settings", None)
        if open_settings:
            open_settings()
