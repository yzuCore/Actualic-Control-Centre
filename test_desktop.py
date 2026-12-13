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
