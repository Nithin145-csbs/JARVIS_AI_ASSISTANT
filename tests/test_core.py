import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from jarvis.core import Knowledge


class SourceCheckoutTests(unittest.TestCase):
    def test_launcher_dispatches_to_package_ui(self):
        ui = ModuleType("jarvis.ui")
        ui.main = lambda: 0
        launcher = Path(__file__).resolve().parents[1] / "main.py"

        with patch.dict(sys.modules, {"jarvis.ui": ui}):
            with self.assertRaises(SystemExit) as exit_code:
                runpy.run_path(str(launcher), run_name="__main__")

        self.assertEqual(exit_code.exception.code, 0)

    def test_offline_knowledge_index(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = Knowledge(Path(directory) / "knowledge.sqlite3")
            self.assertEqual(knowledge.add("notes.txt", "Mangoes grow well in warm climates."), 1)
            self.assertIn("notes.txt", knowledge.search("mangoes"))
            self.assertEqual(knowledge.search("astronomy"), "")


if __name__ == "__main__":
    unittest.main()
