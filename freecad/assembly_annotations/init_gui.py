# SPDX-License-Identifier: MIT
"""FreeCAD GUI workbench registration for Assembly Annotations."""

import os

import FreeCADGui as Gui


_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ICONS_DIR = os.path.join(_ROOT, "Resources", "Icons")
_ICON = os.path.join(_ICONS_DIR, "AssemblyAnnotations.svg")

Gui.addIconPath(_ICONS_DIR)


class AssemblyAnnotationsWorkbench(Gui.Workbench):
    MenuText = "Assembly Annotations"
    ToolTip = "Link TechDraw balloons to columns in a native Assembly BOM"
    Icon = ""

    def GetClassName(self):
        return "Gui::PythonWorkbench"

    def Initialize(self):
        from .commands import register_commands

        register_commands()
        self.appendToolbar(
            "Assembly Annotations",
            ["AssemblyAnnotations_ShowPanel"],
        )
        self.appendMenu(
            "Assembly Annotations",
            ["AssemblyAnnotations_ShowPanel"],
        )

    def Activated(self):
        from .ui import show_panel

        show_panel()

    def Deactivated(self):
        return


AssemblyAnnotationsWorkbench.Icon = _ICON
Gui.addWorkbench(AssemblyAnnotationsWorkbench())
