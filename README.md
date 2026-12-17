# Actualic Control Centre

The original animated terminal Control Centre for your own [Actualic](https://github.com/yzuCore/Actualic) bot. The eye, live logs, built-in shell, demos and replay controls are included here. The desktop window is an optional extra.

![The eye, drawn live in text](media/eye.gif)

The eye shows how the bot is doing: it changes when the bot starts, goes into maintenance, runs tests or fails.

![Control Centre in demo mode, with the eye, both bots and the live log](media/control-centre.png)

## Open the terminal

1. Set up your own bot using the [Actualic self-hosting guide](https://github.com/yzuCore/Actualic/blob/main/SELF_HOSTING.md). In that bot’s Python environment, install its optional console requirements with `python -m pip install -r config/requirements-console.txt`.
2. On Windows, double-click **Open Control Centre.bat** in this repository. On Linux or macOS, run `sh open-control-centre.sh`.
3. If asked, paste the path to your Actualic folder. The launcher remembers it locally. Use `--bot-folder` to select a different copy.

Press **?** for the controls and **:** for the integrated shell. You can add `--demo`, `--replay FILE`, `--shell`, `--plain` or `--reduced-motion` to either launcher. The terminal also runs over SSH when the checkout is on your own server.

## Try the demo without a bot

Claude's original simulated tour is included. Install the demo dependencies with
`python -m pip install ".[demo]"`, then double-click **Open Control Centre Demo.bat** on Windows or run
`sh open-control-centre.sh --demo` on Linux or macOS. Follow the eye as simulated services start,
go into maintenance, run tests and recover. You can try the controls in the demo without a bot
checkout or Discord token.

## Choose your eye

Press **i** to change the eye’s form, **w** for its colours and **u** for what’s behind it. There are nine forms: human, feline, dragon, orb, lens, insect, planet, hologram and classic, which is the original eye. In the shell, `eye looks` lists ready-made combinations and `eye look classic` picks one. Your choice is saved, and the desktop window uses it the next time it opens.

![Ready-made looks for the eye](media/eye-looks.png)

## Extras

For the optional desktop interface, run `python actualic_control_centre.py --bot-folder /path/to/Actualic` with your bot’s Python environment. It needs Tk support locally. Use **Terminal tools** to switch to the original interface.

You can also install the project in your bot’s Python environment with `python -m pip install .`. This provides `actualic-control-centre-terminal` and `actualic-control-centre`.

## Self-hosted scope

The controls manage a local Actualic process under your account. Use your own service manager for installs managed by systemd. This project contains no official VPS credentials or deployment controls and refuses official Actualic application tokens. Demo and replay data are simulated or read from a recording.

The existing [Actualic licence](LICENSE.md) applies.
