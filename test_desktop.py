from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

from actualic_control_centre import ControlCentre, bot_folder


class DesktopTests(TestCase):
    def test_bot_folder_requires_management_backend(self):
        with self.assertRaises(ValueError):
            bot_folder(Path(__file__).parent)

    def test_risky_action_requires_exact_confirmation_on_captured_instance(self):
        app = ControlCentre.__new__(ControlCentre)
        app.window = object()
        app.pending_dialog = True
        app.sync_buttons = mock.Mock()
        app.run_action = mock.Mock()
        action = SimpleNamespace(label="Restart", confirm="RESTART", warning="Restart the selected bot.")
        with mock.patch("actualic_control_centre.simpledialog.askstring", return_value="restart"):
            app.confirm(action, "beta", ["Preview"])
        app.run_action.assert_not_called()
        self.assertFalse(app.pending_dialog)
        with mock.patch("actualic_control_centre.simpledialog.askstring", return_value="RESTART"):
            app.confirm(action, "beta", [])
        app.run_action.assert_called_once_with(action, "beta")

    def test_offline_vps_does_not_run_action(self):
        app = ControlCentre.__new__(ControlCentre)
        app.window = object()
        app.busy = app.pending_dialog = False
        app.instance = SimpleNamespace(get=lambda: "production")
        app.snapshot = {"production": SimpleNamespace(reachable=False)}
        app.run_action = mock.Mock()
        action = SimpleNamespace(terminal=False, instances=("production",))
        with mock.patch("actualic_control_centre.messagebox.showwarning") as notice:
            app.prepare(action)
        notice.assert_called_once()
        app.run_action.assert_not_called()

class LocalScopeTests(TestCase):
    def test_rejects_official_token(self):
        from base64 import urlsafe_b64encode
        from tempfile import TemporaryDirectory

        from actualic_control_centre_terminal import OFFICIAL_APPS, check_self_hosted

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for application in OFFICIAL_APPS:
                fake = urlsafe_b64encode(application).decode().rstrip("=") + ".fixture.fixture"
                with mock.patch.dict("os.environ", {"DISCORD_TOKEN": fake}):
                    with self.assertRaises(ValueError):
                        check_self_hosted(folder)
            with mock.patch.dict("os.environ", {"DISCORD_TOKEN": "MTIzNDU.fixture.fixture"}):
                check_self_hosted(folder)

    def test_rejects_operator_folder(self):
        from tempfile import TemporaryDirectory

        from actualic_control_centre_terminal import check_self_hosted

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "config").mkdir()
            (folder / "config/vps-console.local.json").touch()
            with self.assertRaises(ValueError):
                check_self_hosted(folder)

class EyeTests(TestCase):
    def test_every_form_and_background_draws_without_a_bot_folder(self):
        from terminal_ui.eye import Look, render
        from terminal_ui.eye_preferences import BACKGROUNDS, FORMS

        self.assertIn("classic", FORMS)
        pictures = {render(47, 15, Look(form=form)).rgb.tobytes() for form in FORMS}
        self.assertEqual(len(pictures), len(FORMS))
        for background in BACKGROUNDS[2:]:
            for form in ("human", "classic"):
                frame = render(47, 15, Look(form=form, background=background), 1.5)
                self.assertEqual(frame.chars.shape, (15, 47))

    def test_the_shell_changes_and_saves_the_eye(self):
        import os
        import subprocess
        import sys
        from tempfile import TemporaryDirectory

        runner = Path(__file__).with_name("actualic_control_centre_terminal.py")
        with TemporaryDirectory() as folder:
            env = dict(os.environ, ACTUALIC_EYE_PREFERENCES=str(Path(folder) / "eye"))
            env.pop("PYTHONPATH", None)
            subprocess.run([sys.executable, "-B", str(runner), "--demo", "--shell", "-c", "eye look classic"],
                           cwd=folder, env=env, capture_output=True, check=True, timeout=15)
            self.assertEqual((Path(folder) / "eye-scene").read_text(encoding="utf-8").split(), ["classic", "none"])


class StandaloneDemoTests(TestCase):
    def test_demo_shell_needs_no_bot_folder(self):
        import os
        import subprocess
        import sys
        from tempfile import TemporaryDirectory

        runner = Path(__file__).with_name("actualic_control_centre_terminal.py")
        with TemporaryDirectory() as folder:
            env = dict(os.environ)
            env.pop("PYTHONPATH", None)
            env.pop("DISCORD_TOKEN", None)
            result = subprocess.run(
                [sys.executable, "-B", str(runner), "--demo", "--shell", "-c", "status; help"],
                cwd=folder, env=env, capture_output=True, encoding="utf-8", check=True, timeout=15,
            )
        self.assertIn("production", result.stdout)
        self.assertIn("beta", result.stdout)
        self.assertNotIn("Check this machine", result.stdout)
        self.assertNotIn("Uncommitted changes", result.stdout)


class StationSevenTests(TestCase):
    def test_the_game_is_looked_for_beside_this_checkout(self):
        import sys
        import tempfile

        from terminal_ui.signal_lost import story

        self.assertEqual(story.CHECKOUT, Path(__file__).resolve().parent)
        with tempfile.TemporaryDirectory() as folder:
            checkout = Path(folder) / "Actualic-Control-Centre"
            build = Path(folder) / "Station7-VR" / "build"
            build.mkdir(parents=True)
            self.assertIsNone(story.real_game(checkout))
            game = build / ("station7.exe" if sys.platform == "win32" else "station7.x86_64")
            game.write_bytes(b"")
            self.assertEqual(story.real_game(checkout), game)
