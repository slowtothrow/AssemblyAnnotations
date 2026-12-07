import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
# FreeCAD's bundled python.exe does not locate Qt plugins on its own.
_QT_PLUGINS = os.path.join(os.path.dirname(sys.executable), "..", "lib", "qt6", "plugins")
if os.path.isdir(_QT_PLUGINS):
    os.environ.setdefault("QT_PLUGIN_PATH", os.path.normpath(_QT_PLUGINS))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    import FreeCAD as App
    import Part
    import TechDraw
except ImportError:
    App = None

from freecad.assembly_annotations.balloons import apply_bom_item_to_balloon
from freecad.assembly_annotations.bom_data import read_bom_items
from freecad.assembly_annotations.source_mapping import (
    ViewProjection,
    resolve_model_selection,
    resolve_source_item,
    resolve_view_selection,
)


@unittest.skipIf(App is None, "Run with FreeCAD's Python for native integration tests.")
class NativeLinkingTests(unittest.TestCase):
    _application = None

    def setUp(self):
        self.document = App.newDocument("AssemblyAnnotationsTest")
        self.assembly = self.document.addObject("Assembly::AssemblyObject", "Assembly")
        self.first = self._body("Bracket", Part.makeBox(10, 20, 5))
        self.second = self._body("Spacer", Part.makeCylinder(3, 5, App.Vector(30, 0, 0)))
        self.bom = self.document.addObject("Assembly::BomObject", "BOM")
        self.bom.columnsNames = ["Name", "Index", "Description"]
        self.assembly.addObject(self.bom)
        self.page = self.document.addObject("TechDraw::DrawPage", "Page")
        template = self.document.addObject("TechDraw::DrawSVGTemplate", "Template")
        template.Template = os.path.join(
            App.getResourceDir(), "Mod", "TechDraw", "Templates",
            "Default_Template_A4_Landscape.svg",
        )
        self.page.Template = template
        self.view = self.document.addObject("TechDraw::DrawViewPart", "View")
        self.page.addView(self.view)
        self.view.Source = [self.assembly]
        self.view.Direction = (0, 0, 1)
        self._recompute()

    def _recompute(self):
        self.document.recompute()
        if self._application is not None:
            from PySide import QtCore

            for _ in range(2):
                self.assertTrue(QtCore.QThreadPool.globalInstance().waitForDone(10000))
                self._application.processEvents()

    def tearDown(self):
        App.closeDocument(self.document.Name)

    def _body(self, name, shape):
        body = self.document.addObject("PartDesign::Body", name)
        feature = self.document.addObject("PartDesign::Feature", name + "Feature")
        body.addObject(feature)
        feature.Shape = shape
        self.assembly.addObject(body)
        return body

    def _assert_all_edges_map(self):
        items = read_bom_items(self.bom)
        count = len(self.view.getVisibleEdges())
        self.assertGreater(count, 0)
        names = set()
        for index in range(count):
            owner, item = resolve_view_selection(self.view, f"Edge{index}", items)
            self.assertIsNotNone(item, f"Unmapped Edge{index}")
            self.assertIsNotNone(owner)
            names.add(item.name)
        self.assertEqual(names, {"Bracket", "Spacer"})

    def test_projected_assembly_edges_map_to_body_rows(self):
        self._assert_all_edges_map()

    def test_rotated_scaled_view_and_placed_part(self):
        container = self.document.addObject("App::Part", "Container")
        self.assembly.addObject(container)
        container.addObject(self.first)
        container.Placement.Base = App.Vector(4, 8, 2)
        self.view.Rotation = 35
        self.view.ScaleType = "Custom"
        self.view.Scale = 2
        self._recompute()
        self._assert_all_edges_map()

    def test_feature_resolves_to_owning_body(self):
        item = resolve_source_item(self.first.Tip, read_bom_items(self.bom))
        self.assertIsNotNone(item)
        self.assertEqual(item.name, "Bracket")

    def test_part_row_owns_nested_body_when_bom_only_includes_parts(self):
        container = self.document.addObject("App::Part", "Container")
        self.assembly.addObject(container)
        container.addObject(self.first)
        container.addObject(self.second)
        self.bom.onlyParts = True
        self.bom.detailParts = False
        self._recompute()
        items = read_bom_items(self.bom)
        self.assertEqual([item.name for item in items], ["Container"])
        self.assertEqual(resolve_source_item(self.first.Tip, items), items[0])
        for index in range(len(self.view.getVisibleEdges())):
            owner, item = resolve_view_selection(self.view, f"Edge{index}", items)
            self.assertEqual(item, items[0])

    def test_repeated_placed_links_resolve_to_one_quantity_row(self):
        link = self.document.addObject("App::Link", "BracketOccurrence")
        link.setLink(self.first)
        link.Placement.Base = App.Vector(50, 0, 0)
        self.assembly.addObject(link)
        self.bom.columnsNames = ["Name", "Index", "Quantity"]
        self._recompute()
        items = read_bom_items(self.bom)
        self.assertEqual(next(item.quantity for item in items if item.name == "Bracket"), "2")
        self._assert_all_edges_map()

    def test_oblique_view_with_custom_x_direction(self):
        self.view.Direction = (1, -2, 3)
        self.view.XDirection = (2, 1, 0)
        self._recompute()
        self._assert_all_edges_map()

    def test_projected_vertex_identifies_body(self):
        owner, item = resolve_view_selection(
            self.view, "Vertex0", read_bom_items(self.bom),
        )
        self.assertIsNotNone(owner)
        self.assertIsNotNone(item)
        self.assertEqual(item.name, "Bracket")

    def test_coincident_different_items_do_not_guess(self):
        self.second.Tip.Shape = self.first.Tip.Shape.copy()
        self._recompute()
        owner, item = resolve_view_selection(self.view, "Edge1", read_bom_items(self.bom))
        self.assertIsNone(owner)
        self.assertIsNone(item)

    def _frame(self, x, y, z=0.0):
        """Balloon-origin coordinates (unscaled, unrotated, view-centered) of a model point."""
        center = self.view.getGeometricCenter()
        return self.view.projectPoint(App.Vector(x, y, z)) - self.view.projectPoint(center)

    def _identify(self, x, y, z=0.0):
        point = self._frame(x, y, z)
        return ViewProjection(self.view, read_bom_items(self.bom)).identify_point(point.x, point.y)

    def test_arrow_point_on_face_interior_or_near_edge_identifies_part(self):
        self.assertEqual(self._identify(5, 10).item.name, "Bracket")
        self.assertEqual(self._identify(30, 0).item.name, "Spacer")
        self.assertEqual(self._identify(10.2, 10).item.name, "Bracket")
        miss = self._identify(20, 30)
        self.assertIsNone(miss.item)
        self.assertTrue(miss.message)

    def test_arrow_point_ignores_view_rotation_and_scale(self):
        self.view.Rotation = 35
        self.view.ScaleType = "Custom"
        self.view.Scale = 2
        self._recompute()
        self.assertEqual(self._identify(30, 0).item.name, "Spacer")
        self.assertEqual(self._identify(2, 18).item.name, "Bracket")

    def test_overlapping_parts_resolve_to_frontmost(self):
        self._body("Cover", Part.makeBox(6, 6, 1, App.Vector(2, 2, 8)))
        self.bom.touch()
        self._recompute()
        items = read_bom_items(self.bom)
        self.assertIn("Cover", [item.name for item in items])
        self.assertEqual(self._identify(5, 5).item.name, "Cover")
        self.assertEqual(self._identify(5, 15).item.name, "Bracket")
        cover_area = self._frame(2, 2), self._frame(8, 8)
        covered = 0
        for index in range(len(self.view.getVisibleEdges())):
            edge = self.view.getEdgeBySelection(f"Edge{index}")
            owner, item = resolve_view_selection(self.view, f"Edge{index}", items)
            self.assertIsNotNone(item, f"Unmapped Edge{index}")
            box = edge.BoundBox
            if (
                cover_area[0].x - 1e-6 <= box.XMin and box.XMax <= cover_area[1].x + 1e-6
                and cover_area[0].y - 1e-6 <= box.YMin and box.YMax <= cover_area[1].y + 1e-6
            ):
                covered += 1
                self.assertEqual(item.name, "Cover", f"Edge{index}")
        self.assertEqual(covered, 4)

    def test_model_selection_of_any_subelement_identifies_owner_row(self):
        container = self.document.addObject("App::Part", "Container")
        self.assembly.addObject(container)
        container.addObject(self.second)
        self._recompute()
        items = read_bom_items(self.bom)
        for root, sub_name, expected in (
            (self.assembly, "Bracket.BracketFeature.Face1", "Bracket"),
            (self.assembly, "Bracket.BracketFeature.Edge3", "Bracket"),
            (self.assembly, "Container.Spacer.SpacerFeature.Vertex1", "Spacer"),
            (self.first, "BracketFeature.Face2", "Bracket"),
            (self.second.Tip, "Face1", "Spacer"),
        ):
            resolution = resolve_model_selection(root, sub_name, items)
            self.assertIsNotNone(resolution.item, sub_name)
            self.assertEqual(resolution.item.name, expected, sub_name)

    def test_coincident_arrow_point_reports_candidates_without_guessing(self):
        self.second.Tip.Shape = self.first.Tip.Shape.copy()
        self._recompute()
        resolution = self._identify(5, 10)
        self.assertIsNone(resolution.item)
        self.assertEqual({item.name for item in resolution.candidates}, {"Bracket", "Spacer"})

    def test_text_expression_evaluates_updates_and_survives_restore(self):
        items = read_bom_items(self.bom)
        item = next(row for row in items if row.name == "Spacer")
        balloon = self.document.addObject("TechDraw::DrawViewBalloon", "Balloon")
        balloon.SourceView = self.view
        self.page.addView(balloon)
        style = SimpleNamespace(
            BubbleShape="Circular", EndType="Filled arrow", ShapeScale=1,
            EndTypeScale=1, KinkLength=5, TextWrapLen=-1,
        )
        apply_bom_item_to_balloon(
            self.document, balloon, self.bom, self.view, self.second, item, "Index", style,
        )
        self._recompute()
        self.assertEqual(balloon.Text, item.item_index)
        self.assertEqual(balloon.ExpressionEngine, [("Text", f"BOM.B{item.sheet_row}")])

        apply_bom_item_to_balloon(
            self.document, balloon, self.bom, self.view, self.second,
            item, "Name", style,
        )
        self.second.Label = "Updated spacer"
        self.bom.touch()
        self._recompute()
        self.assertEqual(balloon.Text, "Updated spacer")
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "Link.FCStd")
            self.document.saveAs(path)
            App.closeDocument(self.document.Name)
            self.document = App.openDocument(path)
            self._recompute()
            restored = self.document.getObject("Balloon")
            self.assertEqual(restored.Text, "Updated spacer")
            self.assertEqual(restored.ExpressionEngine, [("Text", f"BOM.A{item.sheet_row}")])

    def test_panel_links_balloon_from_arrow_point_without_selection(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide import QtWidgets
        from freecad.assembly_annotations import ui

        type(self)._application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        application = self._application
        selection = SimpleNamespace(
            getSelectionEx=lambda: [],
            addObserver=lambda observer: None,
            removeObserver=lambda observer: None,
        )
        spacer = next(item for item in read_bom_items(self.bom) if item.name == "Spacer")
        with patch.object(ui, "Gui", SimpleNamespace(Selection=selection)):
            panel = ui.AssemblyAnnotationsPanel()
            try:
                panel.column_combo.setCurrentIndex(panel.column_combo.findText("Name"))
                panel.link_toggle.setChecked(True)
                self.assertIsNone(panel._pending_selection)
                tip = self._frame(31, 1)
                balloon = self.document.addObject("TechDraw::DrawViewBalloon", "Balloon")
                balloon.SourceView = self.view
                balloon.OriginX = tip.x
                balloon.OriginY = tip.y
                self.page.addView(balloon)
                application.processEvents()
                self._recompute()
                self.assertEqual(balloon.Text, "Spacer")
                self.assertEqual(
                    balloon.ExpressionEngine, [("Text", f"BOM.A{spacer.sheet_row}")]
                )
                self.assertIn("arrow point", panel.status_label.text())
            finally:
                panel.link_toggle.setChecked(False)
                panel.close()
                panel.deleteLater()
                application.processEvents()

    def test_document_activation_disables_linking_and_clears_selection(self):
        from PySide import QtWidgets
        from freecad.assembly_annotations import ui

        type(self)._application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        selection = SimpleNamespace(
            getSelectionEx=lambda: [],
            addObserver=lambda observer: None,
            removeObserver=lambda observer: None,
        )
        other = App.newDocument("OtherAssembly")
        App.setActiveDocument(self.document.Name)
        with patch.object(ui, "Gui", SimpleNamespace(Selection=selection)):
            panel = ui.AssemblyAnnotationsPanel()
            try:
                panel.show()
                panel.link_toggle.setChecked(True)
                panel._pending_selection = {"view": self.view.Name, "sub_name": "Edge0"}
                App.setActiveDocument(other.Name)
                self._application.processEvents()
                self.assertFalse(panel.link_toggle.isChecked())
                self.assertIsNone(panel._pending_selection)
                self.assertEqual(panel.bom_combo.count(), 0)
                App.setActiveDocument(self.document.Name)
                self._application.processEvents()
                self.assertEqual(panel.bom_combo.count(), 1)
                self.assertFalse(panel.link_toggle.isChecked())
            finally:
                panel.close()
                panel.deleteLater()
                self._application.processEvents()
                App.closeDocument(other.Name)

    def test_panel_observes_native_balloon_creation_from_preselected_edge(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide import QtWidgets
        from freecad.assembly_annotations import ui

        type(self)._application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        application = self._application
        selection = SimpleNamespace(
            getSelectionEx=lambda: [
                SimpleNamespace(
                    DocumentName=self.document.Name,
                    ObjectName=self.view.Name,
                    SubElementNames=["Edge0"],
                )
            ],
            addObserver=lambda observer: None,
            removeObserver=lambda observer: None,
        )
        with patch.object(ui, "Gui", SimpleNamespace(Selection=selection)):
            panel = ui.AssemblyAnnotationsPanel()
            try:
                panel.column_combo.setCurrentIndex(panel.column_combo.findText("Index"))
                panel.link_toggle.setChecked(True)
                self.assertIn("ON", panel.link_toggle.text())
                self.assertIsNotNone(panel._pending_selection)
                balloon = self.document.addObject("TechDraw::DrawViewBalloon", "Balloon")
                balloon.SourceView = self.view
                self.page.addView(balloon)
                application.processEvents()
                self._recompute()
                self.assertEqual(balloon.Text, "1")
                self.assertEqual(balloon.ExpressionEngine, [("Text", "BOM.B2")])
                self.assertIn("BOM.B2", panel.status_label.text())
                panel.link_toggle.setChecked(False)
                self.assertIn("OFF", panel.link_toggle.text())
                unlinked = self.document.addObject("TechDraw::DrawViewBalloon", "Unlinked")
                unlinked.SourceView = self.view
                application.processEvents()
                self.assertEqual(unlinked.ExpressionEngine, [])
            finally:
                panel.close()
                panel.deleteLater()
                application.processEvents()


if __name__ == "__main__":
    unittest.main()
