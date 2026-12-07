# SPDX-License-Identifier: MIT
"""FreeCAD GUI commands for Assembly Annotations."""

import FreeCAD as App
import FreeCADGui as Gui


COMMAND_NAME = "AssemblyAnnotations_ShowPanel"


class ShowPanelCommand:
    def GetResources(self):
        return {
            "Pixmap": "AssemblyAnnotations",
            "MenuText": "Assembly Annotations Panel",
            "ToolTip": "Show the dockable Assembly Annotations panel",
        }

    def IsActive(self):
        return True

    def Activated(self):
        from .ui import show_panel

        show_panel()

    def __call__(self):
        self.Activated()


def register_commands():
    Gui.addCommand(COMMAND_NAME, ShowPanelCommand())
