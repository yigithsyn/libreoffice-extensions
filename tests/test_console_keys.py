import importlib.util
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch


try:
    import uno
except ImportError:
    uno = None


@unittest.skipIf(uno is None, "LibreOffice Python is required.")
class ConsoleKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        extension = Path(__file__).resolve().parents[1] / "ipython-extension"
        sys.path.insert(0, str(extension))
        spec = importlib.util.spec_from_file_location(
            "ipython_console", extension / "ipython_console.py"
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("Unable to load ipython_console.py for tests.")
        cls.console = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.console)

    def test_history_and_completion_keys_are_scoped_to_focus(self):
        calls = []

        class Toolkit:
            def addKeyHandler(self, handler):
                calls.append("attach")

            def removeKeyHandler(self, handler):
                calls.append("detach")

        handler = self.console.ConsoleInputHandler(
            Toolkit(), lambda: calls.append("up"),
            lambda: calls.append("down"), lambda: calls.append("tab"),
            lambda event: calls.append("run")
        )
        handler.focusGained(None)
        handler.focusGained(None)
        self.assertFalse(handler.keyPressed(SimpleNamespace(KeyCode=self.console.UP_KEY, Modifiers=0)))
        self.assertFalse(handler.keyPressed(SimpleNamespace(KeyCode=self.console.DOWN_KEY, Modifiers=0)))
        self.assertTrue(handler.keyPressed(SimpleNamespace(
            KeyCode=self.console.UP_KEY, Modifiers=self.console.MOD1_KEY
        )))
        self.assertTrue(handler.keyPressed(SimpleNamespace(
            KeyCode=self.console.DOWN_KEY, Modifiers=self.console.MOD1_KEY
        )))
        self.assertTrue(handler.keyPressed(SimpleNamespace(KeyCode=self.console.TAB_KEY, Modifiers=0)))
        self.assertFalse(handler.keyPressed(SimpleNamespace(KeyCode=self.console.TAB_KEY, Modifiers=1)))
        self.assertFalse(handler.keyPressed(SimpleNamespace(
            KeyCode=self.console.RETURN_KEY, Modifiers=0
        )))
        self.assertTrue(handler.keyPressed(SimpleNamespace(
            KeyCode=self.console.RETURN_KEY, Modifiers=self.console.MOD1_KEY
        )))
        handler.focusLost(None)
        handler.disposing(None)
        self.assertEqual(calls, ["attach", "up", "down", "tab", "run", "detach"])

    def test_missing_matplotlib_is_reported(self):
        panel = self.console.SidebarPanel.__new__(self.console.SidebarPanel)
        with patch.dict(sys.modules, {"matplotlib.figure": None}):
            with self.assertRaisesRegex(RuntimeError, "Matplotlib yüklenemedi"):
                panel._show_plot(None)


if __name__ == "__main__":
    unittest.main()
