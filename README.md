# Actualic Control Centre

A desktop and terminal companion for [Actualic-Bot](https://github.com/yzuCore/Actualic-Bot). View your bot’s connection, uptime, latency, memory, CPU and logs. Start, stop, restart, back up, switch maintenance or run regressions. The eye follows the selected bot and its health.

## Install

Use the same Python environment as your bot. Install the bot using its [self-hosting guide](https://github.com/yzuCore/Actualic-Bot/blob/main/SELF_HOSTING.md), then run these commands with that environment’s Python:

```console
python -m pip install -r /path/to/Actualic-Bot/config/requirements-console.txt
python -m pip install /path/to/Actualic-Control-Centre
```

## Terminal

Run `actualic-control-centre-terminal --bot-folder /path/to/Actualic-Bot`. This opens the animated eye, bot status and live log from Actualic’s terminal Control Centre. Press `?` for keys or `:` for the integrated shell.

Add `--demo` for simulated activity, `--shell` for a line-based console or `--replay FILE` to review a recording. `--plain` gives a static snapshot. The terminal version also works on SSH sessions with no desktop.

## Desktop

![Control Centre desktop in demo mode](desktop-preview.png)

Run `actualic-control-centre --bot-folder /path/to/Actualic-Bot`. On Windows you can also run `scripts\control-centre-app.bat` in Actualic-Bot. The desktop app needs Tk support in your Python installation. Add `--demo` for simulated activity or `--reduced-motion` for a still eye.

## Local and VPS installs

Local mode manages an Actualic process running under your account on the same machine. If you installed Actualic as a systemd service, manage its lifecycle through systemd so it stays responsible for restarts. **Terminal tools** opens the full terminal Control Centre for operations that need interactive prompts.

The official operator can use `--vps` with an existing Actualic VPS console configuration. The app uses that installation’s SSH setup and keeps the current typed deployment, restart and rollback confirmations. The public app ships no official server address, SSH keys, Discord tokens or release configurations. It runs entirely on your desktop and opens no web service.

The existing [Actualic licence](LICENSE.md) applies.
