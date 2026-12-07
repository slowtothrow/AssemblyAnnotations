# SPDX-License-Identifier: MIT
"""Persistent Assembly Annotations dock panel."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from .balloons import CELL_PROPERTY, apply_bom_item_to_balloon
from .bom_data import BOMItem, bom_cell_address, read_bom_items
from .settings import BUBBLE_SHAPES, END_TYPES, ensure_settings, find_settings
from .source_mapping import (
    Resolution,
    ViewProjection,
    identify_view_selection,
    resolve_model_selection,
)


_TOGGLE_OFF_TEXT = "\u25cf  BOM LINKING: OFF  \u2014  click to turn ON"
_TOGGLE_ON_TEXT = "\u25cf  BOM LINKING: ON  \u2014  click to turn OFF"
_TOGGLE_STYLE = (
    "QPushButton { font-weight: bold; font-size: 16px; padding: 12px; color: white; "
    "background-color: #7f1d1d; border: 3px solid #ef4444; border-radius: 8px; } "
    "QPushButton:hover { background-color: #991b1b; } "
    "QPushButton:checked { background-color: #15803d; border-color: #4ade80; } "
    "QPushButton:checked:hover { background-color: #166534; } "
    "QPushButton:disabled { background-color: #4b5563; border-color: #6b7280; color: #d1d5db; }"
)


def _rematch(snapshot: Optional[BOMItem], items: List[BOMItem]) -> Optional[BOMItem]:
    if snapshot is None:
        return None
    matches = [
        item
        for item in items
        if item.item_index == snapshot.item_index
        and item.name == snapshot.name
        and item.file_name == snapshot.file_name
    ]
    return matches[0] if len(matches) == 1 else None


DOCK_OBJECT_NAME = "AssemblyAnnotationsDock"
_PANEL: Optional["AssemblyAnnotationsPanel"] = None


def _print_error(message: str) -> None:
    App.Console.PrintError(f"Assembly Annotations: {message}\n")


class _SelectionObserver:
    def __init__(self, panel: "AssemblyAnnotationsPanel") -> None:
        self.panel = panel

    def addSelection(self, document_name: str, object_name: str, sub_name: str, _point: Any) -> None:
        self.panel.selection_changed(document_name, object_name, sub_name)


class _DocumentObserver:
    def __init__(self, panel: "AssemblyAnnotationsPanel") -> None:
        self.panel = panel

    def slotCreatedObject(self, document: Any, obj: Any = None) -> None:
        if obj is None:
            obj = document
            document = getattr(obj, "Document", None)
        document_name = (
            document
            if isinstance(document, str)
            else str(getattr(document, "Name", ""))
        )
        object_name = str(getattr(obj, "Name", ""))
        if document_name and object_name:
            self.panel.object_created(document_name, object_name)

    def slotActivateDocument(self, _document: Any) -> None:
        QtCore.QTimer.singleShot(0, self.panel.document_changed)

    def slotDeletedDocument(self, _document: Any) -> None:
        QtCore.QTimer.singleShot(0, self.panel.document_changed)


class AssemblyAnnotationsPanel(QtWidgets.QDockWidget):
    def __init__(self, parent: Any = None) -> None:
        super().__init__("Assembly Annotations", parent)
        self.setObjectName(DOCK_OBJECT_NAME)
        self.setAllowedAreas(
            QtCore.Qt.LeftDockWidgetArea
            | QtCore.Qt.RightDockWidgetArea
            | QtCore.Qt.TopDockWidgetArea
            | QtCore.Qt.BottomDockWidgetArea
        )
        self._loading = False
        self._selection_observer: Optional[_SelectionObserver] = None
        self._document_observer: Optional[_DocumentObserver] = None
        self._pending_selection: Optional[Dict[str, Any]] = None
        self._model_selection: Optional[Dict[str, Any]] = None
        self._fallback_items: List[BOMItem] = []
        self._build_ui()
        self._refresh_for_document()

    def _build_ui(self) -> None:
        content = QtWidgets.QWidget(self)
        layout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(8, 8, 8, 8)

        self.link_toggle = QtWidgets.QPushButton(_TOGGLE_OFF_TEXT)
        self.link_toggle.setCheckable(True)
        self.link_toggle.setMinimumHeight(60)
        self.link_toggle.setCursor(QtCore.Qt.PointingHandCursor)
        self.link_toggle.setStyleSheet(_TOGGLE_STYLE)
        self.link_toggle.setToolTip(
            "When ON, each new TechDraw balloon's text becomes an expression referencing the "
            "BOM cell (selected column, row of the part the balloon arrow points at)."
        )
        layout.addWidget(self.link_toggle)

        bom_form = QtWidgets.QFormLayout()
        self.bom_combo = QtWidgets.QComboBox()
        self.column_combo = QtWidgets.QComboBox()
        self.fallback_combo = QtWidgets.QComboBox()
        bom_form.addRow("Assembly BOM:", self.bom_combo)
        bom_form.addRow("Balloon text column:", self.column_combo)
        bom_form.addRow("Fallback BOM item:", self.fallback_combo)
        layout.addLayout(bom_form)

        options = QtWidgets.QGroupBox("Balloon options")
        option_form = QtWidgets.QFormLayout(options)
        self.bubble_combo = QtWidgets.QComboBox()
        self.bubble_combo.addItems(list(BUBBLE_SHAPES))
        self.end_type_combo = QtWidgets.QComboBox()
        self.end_type_combo.addItems(list(END_TYPES))
        self.shape_scale = self._float_box(0.01, 100.0, 1.0, 2)
        self.end_type_scale = self._float_box(0.01, 100.0, 1.0, 2)
        self.kink_length = self._float_box(0.0, 1000.0, 5.0, 2)
        self.kink_length.setSuffix(" mm")
        self.text_wrap = self._float_box(-1.0, 10000.0, -1.0, 1)
        self.text_wrap.setSpecialValueText("Off")
        option_form.addRow("Bubble shape:", self.bubble_combo)
        option_form.addRow("Leader end:", self.end_type_combo)
        option_form.addRow("Bubble scale:", self.shape_scale)
        option_form.addRow("Leader end scale:", self.end_type_scale)
        option_form.addRow("Leader kink length (mm):", self.kink_length)
        option_form.addRow("Text wrap length:", self.text_wrap)
        layout.addWidget(options)

        self.status_label = QtWidgets.QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        self.setWidget(content)

        self.bom_combo.currentIndexChanged.connect(self._bom_changed)
        self.column_combo.currentIndexChanged.connect(self._settings_changed)
        self.fallback_combo.currentIndexChanged.connect(self._settings_changed)
        self.bubble_combo.currentIndexChanged.connect(self._settings_changed)
        self.end_type_combo.currentIndexChanged.connect(self._settings_changed)
        self.shape_scale.valueChanged.connect(self._settings_changed)
        self.end_type_scale.valueChanged.connect(self._settings_changed)
        self.kink_length.valueChanged.connect(self._settings_changed)
        self.text_wrap.valueChanged.connect(self._settings_changed)
        self.link_toggle.toggled.connect(self._toggle_linking)
        self.visibilityChanged.connect(self._visibility_changed)

    @staticmethod
    def _float_box(minimum: float, maximum: float, value: float, decimals: int) -> Any:
        box = QtWidgets.QDoubleSpinBox()
        box.setRange(minimum, maximum)
        box.setDecimals(decimals)
        box.setValue(value)
        return box

    def _active_document(self) -> Any:
        return App.ActiveDocument

    def _find_boms(self, document: Any) -> List[Any]:
        return [
            obj
            for obj in getattr(document, "Objects", [])
            if getattr(obj, "TypeId", "") == "Assembly::BomObject"
        ]

    def _selected_bom(self) -> Any:
        document = self._active_document()
        name = self.bom_combo.currentData()
        return document.getObject(name) if document is not None and name else None

    def _saved_settings(self, document: Any) -> Any:
        return find_settings(document) if document is not None else None

    @staticmethod
    def _set_combo_text(combo: Any, value: str) -> None:
        index = combo.findText(str(value))
        if index >= 0:
            combo.setCurrentIndex(index)

    def _refresh_for_document(self) -> None:
        self._loading = True
        document = self._active_document()
        settings = self._saved_settings(document)
        boms = self._find_boms(document) if document is not None else []
        saved_bom_name = getattr(getattr(settings, "SelectedBOM", None), "Name", "")

        self.bom_combo.clear()
        for bom in boms:
            self.bom_combo.addItem(f"{bom.Label} ({bom.Name})", bom.Name)
        if saved_bom_name:
            index = self.bom_combo.findData(saved_bom_name)
            if index >= 0:
                self.bom_combo.setCurrentIndex(index)
        elif boms:
            self.bom_combo.setCurrentIndex(0)

        self._populate_bom_details(settings)
        self._load_style(settings)
        self._loading = False

        enabled = document is not None and bool(boms) and self.column_combo.count() > 0
        self.link_toggle.setEnabled(enabled)
        if document is None:
            self.status_label.setText("Open a document containing a native Assembly BOM.")
        elif not boms:
            self.status_label.setText("No native Assembly BOM found in this document.")
        elif not self.column_combo.count():
            self.status_label.setText(
                "The selected BOM must contain an Index column and at least one item row."
            )
        else:
            self.status_label.setText(
                "Select a projected view or its geometry, then create a balloon with TechDraw. "
                "If the source cannot be mapped uniquely, choose a fallback BOM item."
            )

    def _populate_bom_details(self, settings: Any) -> None:
        self.column_combo.clear()
        self.fallback_combo.clear()
        self._fallback_items = []
        bom = self._selected_bom()
        if bom is None:
            return
        try:
            items = read_bom_items(bom)
        except (AttributeError, TypeError, ValueError) as error:
            self.status_label.setText(str(error))
            return

        raw_headers = getattr(bom, "columnsNames", [])
        for header in raw_headers:
            self.column_combo.addItem(str(header))
        saved_column = str(getattr(settings, "SelectedColumn", "Index"))
        index = self.column_combo.findText(saved_column, QtCore.Qt.MatchFixedString)
        if index >= 0:
            self.column_combo.setCurrentIndex(index)
        elif self.column_combo.count():
            self.column_combo.setCurrentIndex(0)

        for item in items:
            self.fallback_combo.addItem(item.display_text, item.item_index)
        self._fallback_items = items
        self.fallback_combo.setCurrentIndex(-1)
        saved_index = str(getattr(settings, "FallbackItemIndex", ""))
        saved_name = str(getattr(settings, "FallbackItemName", ""))
        saved_file = str(getattr(settings, "FallbackFileName", ""))
        matches = [
            row
            for row, item in enumerate(items)
            if item.item_index == saved_index
            and item.name == saved_name
            and item.file_name == saved_file
        ]
        if len(matches) == 1:
            self.fallback_combo.setCurrentIndex(matches[0])

    def _load_style(self, settings: Any) -> None:
        if settings is None:
            return
        self._set_combo_text(self.bubble_combo, getattr(settings, "BubbleShape", "Circular"))
        self._set_combo_text(self.end_type_combo, getattr(settings, "EndType", "Filled arrow"))
        self.shape_scale.setValue(float(getattr(settings, "ShapeScale", 1.0)))
        self.end_type_scale.setValue(float(getattr(settings, "EndTypeScale", 1.0)))
        self.kink_length.setValue(float(getattr(settings, "KinkLength", 5.0)))
        self.text_wrap.setValue(float(getattr(settings, "TextWrapLen", -1.0)))

    def _bom_changed(self, _index: int = -1) -> None:
        if self._loading:
            return
        document = self._active_document()
        settings = find_settings(document) if document is not None else None
        self._loading = True
        self._populate_bom_details(settings)
        self._loading = False
        self._settings_changed()

    def _settings_changed(self, *_args: Any) -> None:
        if self._loading:
            return
        document = self._active_document()
        if document is None:
            return
        settings = ensure_settings(document)
        bom = self._selected_bom()
        settings.SelectedBOM = bom
        if self.column_combo.currentIndex() >= 0:
            settings.SelectedColumn = self.column_combo.currentText()

        fallback_index = self.fallback_combo.currentIndex()
        if fallback_index >= 0:
            settings.FallbackItemIndex = str(self.fallback_combo.itemData(fallback_index))
            item = self._fallback_item()
            if item is not None:
                settings.FallbackItemName = item.name
                settings.FallbackFileName = item.file_name
        else:
            settings.FallbackItemIndex = ""
            settings.FallbackItemName = ""
            settings.FallbackFileName = ""

        settings.BubbleShape = self.bubble_combo.currentText()
        settings.EndType = self.end_type_combo.currentText()
        settings.ShapeScale = self.shape_scale.value()
        settings.EndTypeScale = self.end_type_scale.value()
        settings.KinkLength = self.kink_length.value()
        settings.TextWrapLen = self.text_wrap.value()

    def _fallback_item(self) -> Optional[BOMItem]:
        bom = self._selected_bom()
        if bom is None or self.fallback_combo.currentIndex() < 0:
            return None
        selected_index = self.fallback_combo.currentIndex()
        if selected_index >= len(self._fallback_items):
            return None
        snapshot = self._fallback_items[selected_index]
        try:
            items = read_bom_items(bom)
        except (AttributeError, TypeError, ValueError):
            return None
        matches = [
            item
            for item in items
            if item.item_index == snapshot.item_index
            and item.name == snapshot.name
            and item.file_name == snapshot.file_name
        ]
        return matches[0] if len(matches) == 1 else None

    def _toggle_linking(self, enabled: bool) -> None:
        self.link_toggle.setText(_TOGGLE_ON_TEXT if enabled else _TOGGLE_OFF_TEXT)
        if enabled:
            if self._selected_bom() is None or self.column_combo.currentIndex() < 0:
                self.link_toggle.setChecked(False)
                self.status_label.setText("Choose a valid BOM and balloon text column first.")
                return
            self._settings_changed()
            self._pending_selection = None
            self._model_selection = None
            self._selection_observer = _SelectionObserver(self)
            try:
                Gui.Selection.addObserver(self._selection_observer)
                self._observe_documents()
            except Exception as error:
                _print_error(f"could not enable balloon linking: {error}")
                self.link_toggle.setChecked(False)
                self.status_label.setText(f"Could not enable linking: {error}")
                return
            self.status_label.setText(
                "Linking is on. Create a TechDraw balloon with its arrow on a part; "
                "its text will reference that part's BOM cell."
            )
            for selected in Gui.Selection.getSelectionEx():
                sub_names = selected.SubElementNames
                self.selection_changed(
                    selected.DocumentName, selected.ObjectName, sub_names[0] if sub_names else ""
                )
        else:
            self._remove_selection_observer()
            self._pending_selection = None
            self._model_selection = None
            if self._active_document() is not None:
                self.status_label.setText("Linking is off.")

    def _visibility_changed(self, visible: bool) -> None:
        if visible:
            self._observe_documents()
            self._refresh_for_document()
        elif self.link_toggle.isChecked():
            self.link_toggle.setChecked(False)

    def _observe_documents(self) -> None:
        if self._document_observer is None:
            observer = _DocumentObserver(self)
            App.addDocumentObserver(observer)
            self._document_observer = observer

    def _remove_selection_observer(self) -> None:
        if self._selection_observer is not None:
            try:
                Gui.Selection.removeObserver(self._selection_observer)
            except Exception as error:
                _print_error(f"could not remove selection observer: {error}")
            self._selection_observer = None

    def _remove_observers(self) -> None:
        self._remove_selection_observer()
        if self._document_observer is not None:
            try:
                App.removeDocumentObserver(self._document_observer)
            except Exception as error:
                _print_error(f"could not remove document observer: {error}")
            self._document_observer = None

    def _cell_text(self, bom: Any, item: BOMItem) -> str:
        column = self.column_combo.currentText()
        cell = bom_cell_address(bom, item, column)
        return f"{bom.Name}.{cell} = {item.value_for_column(column)}"

    def _describe(self, bom: Any, resolution: Resolution, prefix: str) -> str:
        if resolution.item is None:
            return resolution.message or "No unique BOM row identified."
        owner = getattr(resolution.owner, "Label", "") if resolution.owner is not None else ""
        owner_text = f" '{owner}'" if owner else ""
        return (
            f"{prefix}{owner_text} -> BOM item {resolution.item.item_index} "
            f"({resolution.item.name}): {self._cell_text(bom, resolution.item)}"
        )

    def selection_changed(self, document_name: str, object_name: str, sub_name: str) -> None:
        document = self._active_document()
        if (
            not self.link_toggle.isChecked()
            or document is None
            or str(getattr(document, "Name", "")) != document_name
        ):
            return
        obj = document.getObject(object_name)
        obj_type = str(getattr(obj, "TypeId", ""))
        bom = self._selected_bom()
        if obj is None or bom is None or obj_type == "TechDraw::DrawViewBalloon":
            return
        try:
            items = read_bom_items(bom)
            if obj_type.startswith("TechDraw::DrawView"):
                self._pending_selection = {"view": object_name, "sub_name": sub_name}
                resolution = identify_view_selection(obj, sub_name, items)
                prefix = "Selected"
            elif obj_type.startswith("TechDraw::"):
                return
            else:
                resolution = resolve_model_selection(obj, sub_name, items)
                self._model_selection = (
                    {"owner": resolution.owner, "item": resolution.item}
                    if resolution.item is not None else None
                )
                prefix = "Model selection"
        except (AttributeError, TypeError, ValueError, RuntimeError) as error:
            _print_error(f"could not identify selection: {error}")
            self.status_label.setText(f"Could not identify selection: {error}")
            return
        self.status_label.setText(self._describe(bom, resolution, prefix))

    def object_created(self, document_name: str, object_name: str) -> None:
        if not self.link_toggle.isChecked():
            return
        document = self._active_document()
        if document is None or str(getattr(document, "Name", "")) != document_name:
            return
        obj = document.getObject(object_name)
        if getattr(obj, "TypeId", "") != "TechDraw::DrawViewBalloon":
            return
        # TechDraw sets SourceView/Origin after the object is created; defer until the command finishes.
        QtCore.QTimer.singleShot(
            0,
            lambda doc_name=document_name, balloon_name=object_name:
            self._apply_to_created_balloon(doc_name, balloon_name),
        )

    def _identify_for_balloon(
        self, balloon: Any, view: Any, items: List[BOMItem]
    ) -> Tuple[Resolution, str]:
        projection = ViewProjection(view, items)
        origin_x = getattr(balloon.OriginX, "Value", balloon.OriginX)
        origin_y = getattr(balloon.OriginY, "Value", balloon.OriginY)
        resolution = projection.identify_point(float(origin_x), float(origin_y))
        if resolution.item is not None:
            return resolution, "arrow point"
        first = resolution

        pending = self._pending_selection
        if pending is not None and pending.get("view") == view.Name:
            from_selection = projection.identify_selection(str(pending.get("sub_name", "")))
            if from_selection.item is not None:
                return from_selection, "selected view geometry"

        model = self._model_selection
        if model is not None and projection.owns(model.get("owner")):
            item = _rematch(model.get("item"), items)
            if item is not None:
                return Resolution(model.get("owner"), item), "model selection"

        fallback = self._fallback_item()
        if fallback is not None and (
            not first.candidates
            or any(candidate.sheet_row == fallback.sheet_row for candidate in first.candidates)
        ):
            return Resolution(None, fallback), "fallback item"
        return first, ""

    def _apply_to_created_balloon(self, document_name: str, balloon_name: str) -> None:
        document = self._active_document()
        if (
            not self.link_toggle.isChecked()
            or document is None
            or str(getattr(document, "Name", "")) != document_name
        ):
            return
        balloon = document.getObject(balloon_name)
        bom = self._selected_bom()
        if balloon is None or bom is None:
            self.status_label.setText("The new balloon or the selected BOM is no longer available.")
            return
        source_view = getattr(balloon, "SourceView", None)
        if source_view is None and self._pending_selection is not None:
            source_view = document.getObject(str(self._pending_selection.get("view", "")))
        if source_view is None:
            self.status_label.setText("The new balloon has no source view; it was left unlinked.")
            return
        try:
            items = read_bom_items(bom)
            resolution, method = self._identify_for_balloon(balloon, source_view, items)
            if resolution.item is None:
                hint = " Move the arrow onto a single part, or choose a matching fallback BOM item."
                self.status_label.setText(f"Balloon left unlinked: {resolution.message}{hint}")
                return
            item = resolution.item
            text = apply_bom_item_to_balloon(
                document,
                balloon,
                bom,
                source_view,
                resolution.owner,
                item,
                self.column_combo.currentText(),
                ensure_settings(document),
            )
        except (AttributeError, TypeError, ValueError) as error:
            self.status_label.setText(str(error))
            return
        except Exception as error:
            _print_error(f"could not link balloon {balloon_name}: {error}")
            self.status_label.setText(f"Could not link balloon: {error}")
            return
        self._pending_selection = None
        self.status_label.setText(
            f"Linked {balloon.Label} via {method} -> BOM item {item.item_index} ({item.name}): "
            f"{bom.Name}.{getattr(balloon, CELL_PROPERTY)} = {text}"
        )
    def document_changed(self) -> None:
        self.link_toggle.setChecked(False)
        self._pending_selection = None
        self._model_selection = None
        if self.isVisible():
            self._refresh_for_document()

    def closeEvent(self, event: Any) -> None:
        if self.link_toggle.isChecked():
            self.link_toggle.setChecked(False)
        self._remove_observers()
        super().closeEvent(event)


def show_panel() -> AssemblyAnnotationsPanel:
    global _PANEL
    main_window = Gui.getMainWindow()
    existing = main_window.findChild(QtWidgets.QDockWidget, DOCK_OBJECT_NAME)
    if existing is not None:
        existing.show()
        existing.raise_()
        if isinstance(existing, AssemblyAnnotationsPanel):
            _PANEL = existing
            _add_panels_menu_action(main_window, existing)
            existing._refresh_for_document()
            return existing

    _PANEL = AssemblyAnnotationsPanel(main_window)
    main_window.addDockWidget(QtCore.Qt.RightDockWidgetArea, _PANEL)
    _add_panels_menu_action(main_window, _PANEL)
    _PANEL.show()
    return _PANEL


def _add_panels_menu_action(main_window: Any, panel: AssemblyAnnotationsPanel) -> None:
    action = panel.toggleViewAction()
    action.setText("Assembly Annotations")
    action.setObjectName("AssemblyAnnotationsTogglePanel")
    menu_bar = main_window.menuBar()
    view_action = next(
        (
            candidate
            for candidate in menu_bar.actions()
            if candidate.text().replace("&", "").casefold() == "view"
        ),
        None,
    )
    view_menu = view_action.menu() if view_action is not None else None
    if view_menu is None:
        panels_menu = menu_bar.addMenu("Panels")
    else:
        panels_action = next(
            (
                candidate
                for candidate in view_menu.actions()
                if candidate.text().replace("&", "").casefold() == "panels"
            ),
            None,
        )
        panels_menu = panels_action.menu() if panels_action is not None else None
        if panels_menu is None:
            panels_menu = view_menu.addMenu("Panels")
    if action not in panels_menu.actions():
        panels_menu.addAction(action)
