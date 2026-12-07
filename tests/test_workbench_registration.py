import os
import sys
import types
import unittest
from unittest.mock import patch


ADDON_ROOT = os.path.dirname(os.path.dirname(__file__))
if ADDON_ROOT not in sys.path:
    sys.path.insert(0, ADDON_ROOT)


class FakeWorkbench:
    pass


class WorkbenchRegistrationTests(unittest.TestCase):
    def test_namespaced_init_gui_registers_with_deferred_commands(self):
        source_path = os.path.join(ADDON_ROOT, "freecad", "assembly_annotations", "init_gui.py")
        with open(source_path, encoding="utf-8") as source_file:
            source = source_file.read()

        registered = []
        icon_paths = []
        gui = types.ModuleType("FreeCADGui")
        gui.Workbench = FakeWorkbench
        gui.addIconPath = icon_paths.append
        gui.addWorkbench = registered.append

        namespace = {"__file__": source_path, "__name__": "freecad.assembly_annotations.init_gui"}
        with patch.dict(sys.modules, {"FreeCADGui": gui}):
            exec(compile(source, source_path, "exec"), namespace)

        self.assertEqual(len(registered), 1)
        workbench = registered[0]
        self.assertEqual(workbench.MenuText, "Assembly Annotations")
        self.assertEqual(workbench.GetClassName(), "Gui::PythonWorkbench")
        self.assertEqual(
            workbench.Icon,
            os.path.join(ADDON_ROOT, "Resources", "Icons", "AssemblyAnnotations.svg"),
        )
        self.assertEqual(
            icon_paths,
            [os.path.join(ADDON_ROOT, "Resources", "Icons")],
        )


if __name__ == "__main__":
    unittest.main()
