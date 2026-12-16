"""Desktop front end for Actualic's existing local and VPS management backends."""

from __future__ import annotations

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from queue import Empty, Queue
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from actualic_control_centre_terminal import bot_folder, local_backend


BG, PANEL, INSET = "#12101a", "#1c1826", "#15111e"
TEXT, MUTED, ACCENT = "#f4efff", "#b9afc9", "#d1b8ff"
TONES = {
    "offline": "#b9afc9", "online": "#8ce5b4", "starting": "#d1b8ff",
    "maintenance": "#ffd482", "testing": "#89def3", "error": "#ff8b9c", "lost": "#edabb9",
}
INSTANCE_NAMES = {"local": "Local bot", "production": "Production", "beta": "Beta"}


def terminal_command(folder, mode):
    interpreter = Path(sys.executable)
    if interpreter.name.lower() == "pythonw.exe":
        interpreter = interpreter.with_name("python.exe")
    launcher = Path(__file__).with_name("actualic_control_centre_terminal.py")
    command = [str(interpreter), "-B", str(launcher), "--bot-folder", str(folder)]
    if mode == "demo":
        command.append("--demo")
    if os.name == "nt":
        return command, {"cwd": folder, "creationflags": subprocess.CREATE_NEW_CONSOLE}
    terminal = shutil.which("x-terminal-emulator")
    if terminal:
        return [terminal, "-e", *command], {"cwd": folder}
    return None


class ControlCentre:
    def __init__(self, window, backend, folder, mode, reduced_motion=False):
        from terminal_ui.animator import AMBER, Animator
        from terminal_ui import eye, status
        from terminal_ui.eye_preferences import load_scene, load_theme
        from PIL import Image, ImageDraw, ImageFont, ImageTk

        self.window, self.backend, self.folder, self.mode = window, backend, folder, mode
        self.eye, self.status, self.amber = eye, status, AMBER
        self.Image, self.ImageDraw, self.ImageTk = Image, ImageDraw, ImageTk
        self.font = ImageFont.load_default(size=11)
        self.inset = window.winfo_rgb(INSET)
        self.inset = tuple(part // 257 for part in self.inset)
        self.animator = Animator()
        self.animator.reduced_motion = reduced_motion
        # The terminal and the desktop window share one saved eye.
        form, background = load_scene()
        self.animator.set_theme(load_theme(), immediately=True)
        self.animator.set_form(form, immediately=True)
        self.animator.set_background(background, immediately=True)
        self.motion = tk.BooleanVar(value=not reduced_motion)
        self.frame_token = None
        self.last_frame = time.monotonic()
        self.snapshot = {}
        self.tests = {}
        self.events = deque(maxlen=400)
        self.messages = Queue()
        self.poll_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="actualic-status")
        self.action_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="actualic-action")
        self.poll = None
        self.busy = False
        self.pending_dialog = False
        self.ops = backend.actions()
        self.names = dict.fromkeys(backend.instances)
        self.instance = tk.StringVar(value=backend.instances[0])
        self.action_buttons = []
        self.paint()
        self.select()
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.after(0, self.read_status)
        window.after(60, self.drain)
        window.after(0, self.draw_eye)

    def paint(self):
        window = self.window
        window.title("Actualic Control Centre")
        window.geometry("960x720")
        window.minsize(720, 610)
        window.configure(background=BG)
        icon = self.folder / "web" / "brand" / "assets" / "icon-192.png"
        if icon.is_file():
            self.app_icon = tk.PhotoImage(file=str(icon)).subsample(4)
            window.iconphoto(True, self.app_icon)
        style = ttk.Style(window)
        style.theme_use("clam")
        style.configure(".", font=("TkDefaultFont", 11))
        style.configure("TButton", background=PANEL, foreground=TEXT, padding=(12, 7), borderwidth=1,
                        bordercolor="#403651", lightcolor="#403651", darkcolor="#403651")
        style.map("TButton", background=[("active", "#37304a")], foreground=[("disabled", "#81788e")])
        style.configure("Primary.TButton", background=ACCENT, foreground=BG)
        style.map("Primary.TButton", background=[("active", "#e2d0ff")])
        style.configure("Focus.TRadiobutton", background=BG, foreground=TEXT, padding=(8, 5))
        style.map("Focus.TRadiobutton", background=[("active", PANEL)])
        style.configure("Motion.TCheckbutton", background=BG, foreground=MUTED)

        def label(parent, text="", *, colour=TEXT, size=11, bold=False, bg=PANEL):
            return tk.Label(parent, text=text, fg=colour, bg=bg, anchor="w", justify="left",
                            font=("TkDefaultFont", size, "bold" if bold else "normal"))

        outer = tk.Frame(window, bg=BG, padx=23, pady=18)
        outer.pack(fill="both", expand=True)
        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x", pady=(0, 16))
        heading = tk.Frame(header, bg=BG)
        heading.pack(side="left")
        label(heading, "Actualic Control Centre", size=24, bold=True, bg=BG).pack(anchor="w")
        mode = {"local": "Self-hosted bot", "demo": "Demo · Simulated activity"}[self.mode]
        label(heading, mode, colour=ACCENT, bg=BG).pack(anchor="w", pady=(3, 0))
        ttk.Button(header, text="Terminal tools", command=self.open_terminal).pack(side="right")
        ttk.Checkbutton(header, text="Animate eye", variable=self.motion, style="Motion.TCheckbutton"
                        ).pack(side="right", padx=16)

        targets = tk.Frame(outer, bg=BG)
        targets.pack(fill="x", pady=(0, 10))
        for name in self.names:
            tab = ttk.Radiobutton(targets, text=INSTANCE_NAMES.get(name, name.title()), value=name,
                                  variable=self.instance, style="Focus.TRadiobutton", command=self.select)
            self.names[name] = tab
            tab.pack(side="left", padx=(0, 12))

        overview = tk.Frame(outer, bg=PANEL)
        overview.pack(fill="x")
        eye_panel = tk.Frame(overview, bg=INSET, width=338, height=195)
        eye_panel.pack(side="left", padx=14, pady=14)
        eye_panel.pack_propagate(False)
        self.picture = tk.Label(eye_panel, bg=INSET, borderwidth=0)
        self.picture.pack(fill="both", expand=True)
        details = tk.Frame(overview, bg=PANEL)
        details.pack(fill="both", expand=True, padx=(6, 14), pady=22)
        self.instance_label = label(details, colour=MUTED)
        self.instance_label.pack(anchor="w")
        self.health = label(details, size=20, bold=True)
        self.health.pack(anchor="w", pady=(4, 7))
        self.metrics = label(details, colour=TEXT)
        self.metrics.pack(anchor="w")
        self.note = label(details, colour=MUTED)
        self.note.configure(wraplength=290)
        self.note.pack(anchor="w", pady=(8, 0))

        self.actions_bar = tk.Frame(outer, bg=BG)
        self.actions_bar.pack(fill="x", pady=12)
        for col in range(4):
            self.actions_bar.columnconfigure(col, weight=1, uniform="actions")
        log_header = tk.Frame(outer, bg=BG)
        log_header.pack(fill="x", pady=(0, 7))
        label(log_header, "Activity", size=13, bold=True, bg=BG).pack(side="left")
        self.log = scrolledtext.ScrolledText(outer, wrap="word", background=INSET, foreground=TEXT,
                                            selectbackground="#55416e", insertbackground=TEXT,
                                            highlightthickness=0, borderwidth=0, padx=12, pady=10,
                                            height=8, state="disabled", font="TkFixedFont")
        self.log.pack(fill="both", expand=True)
        for level, colour in (("WARNING", TONES["maintenance"]), ("ERROR", TONES["error"]),
                              ("CRITICAL", TONES["error"]), ("INFO", MUTED)):
            self.log.tag_configure(level, foreground=colour)

    def select(self):
        for button in self.action_buttons:
            button.destroy()
        self.action_buttons.clear()
        name = self.instance.get()
        visible = [action for action in self.ops if name in action.instances and not action.terminal]
        for index, action in enumerate(visible):
            button = ttk.Button(self.actions_bar, text=action.label, command=lambda a=action: self.prepare(a),
                                style="Primary.TButton" if index == 0 else "TButton")
            button.grid(row=index // 4, column=index % 4, sticky="ew", padx=(0, 7), pady=(0, 5))
            self.action_buttons.append(button)
        if not any(action.label == "Run tests" for action in visible):
            tests = ttk.Button(self.actions_bar, text="Run tests", command=self.run_tests)
            index = len(visible)
            tests.grid(row=index // 4, column=index % 4, sticky="ew", padx=(0, 7), pady=(0, 5))
            self.action_buttons.append(tests)
        self.sync_buttons()
        self.present()
        self.show_history()

    def sync_buttons(self):
        state = "disabled" if self.busy or self.pending_dialog or not self.snapshot else "normal"
        for button in self.action_buttons:
            button.configure(state=state)

    def read_status(self):
        if not self.poll or self.poll.done():
            self.poll = self.poll_worker.submit(self.collect)
        self.window.after(int(1000 * getattr(self.backend, "poll_interval", 2)), self.read_status)

    def collect(self):
        try:
            snapshots = self.backend.snapshots()
        except Exception as error:
            self.messages.put(("status_error", type(error).__name__))
        else:
            self.messages.put(("snapshots", snapshots))
        try:
            logs = self.backend.logs()
        except Exception as error:
            self.messages.put(("log_error", type(error).__name__))
        else:
            self.messages.put(("logs", logs))

    def present(self):
        name = self.instance.get()
        for target, tab in self.names.items():
            item = self.snapshot.get(target)
            label = INSTANCE_NAMES.get(target, target.title())
            if item is not None:
                state = self.status.classify(item)
                tab.configure(text=f"{label} · {self.status.LABELS[state][0].title()}")
        snap = self.snapshot.get(name)
        self.instance_label.configure(text=INSTANCE_NAMES.get(name, name.title()))
        if snap is None:
            self.health.configure(text="Checking status", fg=MUTED)
            self.metrics.configure(text="")
            self.note.configure(text="")
            return
        status = self.status
        if name in self.tests and snap.tests != "running":
            outcome, title = self.tests[name]
            snap = replace(snap, tests=outcome, tests_label=title)
        mood = status.classify(snap)
        if snap.github_checks == "failed" and mood == status.Mood.ONLINE:
            mood = status.Mood.ERROR
        self.animator.set_mood(mood, accent=self.amber if name == "beta" and mood == status.Mood.ONLINE else None)
        self.health.configure(text=status.LABELS[mood][0], fg=TONES[mood.value])
        ping = f"{snap.latency_ms:.0f} ms" if snap.latency_ms is not None else "—"
        cpu = f"{snap.cpu_percent:.1f}%" if snap.cpu_percent is not None else "—"
        self.metrics.configure(text=f"Release  {snap.version or '—'}     ·     Up  {status.duration(snap.uptime)}\n"
                               f"Ping  {ping}     ·     RAM  {status.size(snap.memory_bytes)}     ·     CPU  {cpu}")
        detail = snap.deploy_step or status.health_note(snap) or status.meaning(snap, mood)
        self.note.configure(text=detail)

    def draw_eye(self):
        now = time.monotonic()
        animate = self.motion.get()
        self.animator.reduced_motion = not animate
        if animate:
            self.animator.update(now - self.last_frame)
            look = self.animator.look()
            phase = self.animator.t
        else:
            from terminal_ui.animator import STYLES
            style = STYLES[self.animator.mood]
            look = self.eye.Look(iris=style.iris, openness=style.openness, pupil=style.pupil,
                                 squint=style.squint, accent=self.animator.accent, still=True,
                                 theme=self.animator.theme, theme_from=self.animator.theme,
                                 form=self.animator.form, background=self.animator.wanted_scene())
            phase = 0
        token = (self.animator.mood, self.animator.accent, animate)
        if self.window.state() != "iconic" and (animate or token != self.frame_token):
            frame = self.eye.render(47, 15, look, phase, aspect=1.9)
            image = self.Image.new("RGB", (338, 195), INSET)
            draw = self.ImageDraw.Draw(image)
            for row, (chars, colours) in enumerate(zip(frame.chars, frame.rgb)):
                for col, (char, rgb) in enumerate(zip(chars, colours)):
                    if frame.bg is not None and frame.bg[row, col].max() > 7:
                        tone = tuple(min(255, int(base) + int(glow)) for base, glow in zip(self.inset, frame.bg[row, col]))
                        draw.rectangle((5 + col * 7, row * 13, 11 + col * 7, row * 13 + 12), fill=tone)
                    if char != " ":
                        draw.text((5 + col * 7, row * 13), str(char), font=self.font, fill=tuple(map(int, rgb)))
            self.eye_image = self.ImageTk.PhotoImage(image)
            self.picture.configure(image=self.eye_image)
            self.frame_token = token
        self.last_frame = now
        self.window.after(130 if animate else 300, self.draw_eye)

    def emit(self, name, text, level="INFO"):
        self.messages.put(("event", (name, time.strftime("%H:%M:%S"), level, str(text))))

    def drain(self):
        redraw = False
        for _ in range(160):
            try:
                kind, value = self.messages.get_nowait()
            except Empty:
                break
            if kind == "snapshots":
                self.snapshot = value
                self.present()
                self.sync_buttons()
            elif kind == "status_error":
                self.snapshot = {name: self.status.Snapshot(name, reachable=False) for name in self.names}
                self.present()
                self.sync_buttons()
            elif kind == "log_error":
                self.emit(None, f"Logs could not be refreshed ({value}).", "WARNING")
            elif kind == "logs":
                self.events.extend((row.instance, row.stamp, row.level, row.text) for row in value)
                redraw |= bool(value)
            elif kind == "event":
                self.events.append(value)
                redraw = True
            elif kind == "done":
                self.busy = False
                self.sync_buttons()
                self.present()
            elif kind == "confirm":
                self.confirm(*value)
            elif kind == "tests":
                name, result, label = value
                self.tests[name] = result, label
                self.present()
        if redraw:
            self.show_history()
        self.window.after(60, self.drain)

    def show_history(self):
        where = self.log.yview()
        follow = not where or where[1] >= 0.99
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        for target, stamp, level, text in self.events:
            if target in (None, self.instance.get()):
                self.log.insert("end", f"{stamp}  {level:<8} {text}\n", level)
        self.log.configure(state="disabled")
        if follow:
            self.log.see("end")
        else:
            self.log.yview_moveto(where[0])

    def prepare(self, action):
        name = self.instance.get()
        snap = self.snapshot.get(name)
        if self.busy or self.pending_dialog or action.terminal or name not in action.instances:
            return
        if snap is None or not snap.reachable:
            messagebox.showwarning("Connection unavailable", "Wait for a fresh status check.", parent=self.window)
            return
        if action.needs_confirm(name):
            self.pending_dialog = True
            self.sync_buttons()
            self.action_worker.submit(self.prepare_confirmation, action, name)
        else:
            self.run_action(action, name)

    def prepare_confirmation(self, action, name):
        try:
            details = action.details(name) if action.details else []
        except (Exception, SystemExit) as error:
            self.emit(name, f"{action.label} preview failed ({type(error).__name__}).", "ERROR")
            self.messages.put(("confirm", (None, name, [])))
        else:
            self.messages.put(("confirm", (action, name, list(details or [])[:8])))

    def confirm(self, action, name, details):
        try:
            if action is None:
                return
            text = "\n\n".join(filter(None, (action.warning, "\n".join(details),
                                                f"Type {action.confirm} to continue.")))
            answer = simpledialog.askstring(f"{action.label} · {INSTANCE_NAMES.get(name, name)}",
                                            text, parent=self.window)
            if answer and answer.strip() == action.confirm:
                self.run_action(action, name)
        finally:
            self.pending_dialog = False
            self.sync_buttons()

    def run_action(self, action, name):
        self.busy = True
        self.sync_buttons()
        self.action_worker.submit(self.perform, action, name)

    def perform(self, action, name):
        from terminal_ui.backend import Back, failure_message

        self.emit(name, f"{action.label} · {INSTANCE_NAMES.get(name, name)}")
        try:
            result = action.run(name, lambda line: self.emit(name, line))
        except Back:
            self.emit(name, "Action cancelled.")
        except (Exception, SystemExit) as error:
            self.emit(name, failure_message(action.label, error), "ERROR")
        else:
            self.emit(name, result or f"{action.label} finished.")
        finally:
            self.messages.put(("done", None))

    def run_tests(self):
        if self.busy or self.pending_dialog:
            return
        name = self.instance.get()
        self.busy = True
        self.sync_buttons()
        self.action_worker.submit(self.perform_tests, name)

    def perform_tests(self, name):
        from terminal_ui.shell import Shell

        label = "regression tests"
        def update(instance, result, description):
            self.messages.put(("tests", (instance, result or "failed", description)))

        try:
            if self.backend.demo:
                self.backend.run_tests(name, lambda row: self.emit(name, row))
            else:
                source = self.backend.source_folder(name) if hasattr(self.backend, "source_folder") else self.folder
                source = Path(source)
                if not (source / "tests").is_dir():
                    raise ValueError("Choose a source checkout with tests.")
                host = type("TestOutput", (), {
                    "selected": lambda _: name, "actions": lambda _: [],
                    "write": lambda _, row: self.emit(name, row.plain),
                    "test_status": staticmethod(update),
                })()
                Shell(self.backend, host, root=source).tests([])
        except (Exception, SystemExit) as error:
            self.emit(name, f"Tests could not run ({type(error).__name__}).", "ERROR")
            update(name, "failed", label)
        finally:
            self.messages.put(("done", None))

    def open_terminal(self):
        launch = terminal_command(self.folder, self.mode)
        try:
            if launch is None:
                flag = f" --{self.mode}" if self.mode != "local" else ""
                messagebox.showinfo("Terminal tools", f"From your bot folder, run:\nactualic-control-centre-terminal{flag}",
                                    parent=self.window)
            else:
                subprocess.Popen(launch[0], **launch[1])
        except OSError:
            messagebox.showerror("Terminal tools", "The terminal could not open.", parent=self.window)

    def close(self):
        if self.busy or self.pending_dialog:
            messagebox.showinfo("Action in progress", "Wait for the current action to finish.", parent=self.window)
            return
        self.poll_worker.shutdown(wait=False, cancel_futures=True)
        self.action_worker.shutdown(wait=False, cancel_futures=True)
        self.window.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="actualic-control-centre")
    parser.add_argument("--bot-folder", type=Path, default=Path.cwd(), help="Actualic-Bot source folder")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Simulated activity")
    parser.add_argument("--reduced-motion", action="store_true")
    args = parser.parse_args(argv)
    window = tk.Tk()
    window.withdraw()
    try:
        if args.demo:
            from terminal_ui.demo import DemoBackend

            folder = Path(__file__).resolve().parent
            backend, mode = DemoBackend(), "demo"
        else:
            try:
                folder = bot_folder(args.bot_folder)
            except ValueError:
                selected = filedialog.askdirectory(parent=window, title="Choose your Actualic-Bot folder", mustexist=True)
                if not selected:
                    window.destroy()
                    return 0
                folder = bot_folder(selected)
            sys.path.insert(0, str(folder))
            backend, mode = local_backend(folder), "local"
        ControlCentre(window, backend, folder, mode, args.reduced_motion)
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        messagebox.showerror("Actualic Control Centre", str(error), parent=window)
        window.destroy()
        return 1
    window.deiconify()
    window.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
