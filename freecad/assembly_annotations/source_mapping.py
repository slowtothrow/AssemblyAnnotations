# SPDX-License-Identifier: MIT
"""Unique model ownership and projected-geometry to native BOM row matching."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from .bom_data import BOMItem


_CONTAINER_TYPES = {
    "App::Part",
    "Assembly::AssemblyObject",
    "Assembly::AssemblyLink",
    "App::DocumentObjectGroup",
    "App::LinkGroup",
}


def _normalized_path(path: str) -> str:
    if not path:
        return ""
    return os.path.normcase(os.path.normpath(path))


def _source_document_path(source: Any) -> str:
    document = getattr(source, "Document", None)
    return str(getattr(document, "FileName", "") or "")


def _paths_match(source_path: str, item_path: str) -> bool:
    normalized_source = _normalized_path(source_path)
    normalized_item = _normalized_path(item_path)
    if normalized_item == normalized_source:
        return True
    if os.path.dirname(normalized_item):
        return False
    return os.path.basename(normalized_source) == normalized_item


def resolve_source_item(source: Any, items: List[BOMItem]) -> Optional[BOMItem]:
    """Resolve a single-component TechDraw source to one unambiguous BOM row.

    Search the selected feature followed by its geometric containers. Ambiguous
    labels never select an arbitrary row.
    """
    return _resolve_owner((source,), items)[1]


def _resolve_owner(
    chain: Tuple[Any, ...], items: List[BOMItem]
) -> Tuple[Optional[Any], Optional[BOMItem]]:
    visited = []
    for source in reversed(chain):
        while source is not None and not any(source is obj for obj in visited):
            visited.append(source)
            candidates = _matching_rows(source, items)
            if candidates:
                return source, candidates[0] if len(candidates) == 1 else None
            parent_getter = getattr(source, "getParentGeoFeatureGroup", None)
            source = parent_getter() if callable(parent_getter) else None
    return None, None


def _matching_rows(source: Any, items: List[BOMItem]) -> List[BOMItem]:
    source_type = str(getattr(source, "TypeId", ""))
    if source_type == "App::Link" or source_type == "App::LinkElement":
        linked_getter = getattr(source, "getLinkedObject", None)
        if not callable(linked_getter):
            return []
        source = linked_getter()
        if source is None:
            return []
        source_type = str(getattr(source, "TypeId", ""))

    if source_type in _CONTAINER_TYPES - {"App::Part"}:
        return []

    label = str(getattr(source, "Label", "") or "")
    if not label:
        return []
    candidates = [item for item in items if item.name == label]
    if not candidates:
        return []

    source_path = _normalized_path(_source_document_path(source))
    item_paths = [_normalized_path(item.file_name) for item in candidates if item.file_name]
    if source_path and item_paths:
        return [
            item
            for item in candidates
            if _paths_match(source_path, item.file_name)
        ]
    return candidates




_SUPPORTED_VIEW_TYPES = {"TechDraw::DrawViewPart", "TechDraw::DrawProjGroupItem"}
# Paper distance within which a balloon arrow placed just outside a part outline
# still identifies the nearest visible outline.
PICK_RADIUS_MM = 2.0
_VISIBLE_GROUPS = 5


@dataclass(frozen=True)
class Resolution:
    """Outcome of identifying the BOM row for a selection or balloon arrow point."""

    owner: Any = None
    item: Optional[BOMItem] = None
    candidates: Tuple[BOMItem, ...] = ()
    message: str = ""


@dataclass
class _Component:
    owner: Any
    item: Optional[BOMItem]
    shape: Any
    edges: Any
    visible_edges: Any


def _subobject_chain(root: Any, sub_name: str) -> Tuple[Any, ...]:
    chain = [root]
    path = ""
    for name in sub_name.split(".")[:-1]:
        if not name:
            continue
        path += name + "."
        obj = root.getSubObject(path, 1)
        if obj is None:
            break
        chain.append(obj)
    return tuple(chain)


def resolve_model_selection(obj: Any, sub_name: str, items: List[BOMItem]) -> Resolution:
    """Identify the BOM row owning a model (3D view or tree) selection.

    Any feature, face, edge, or vertex inside a Body, Part, or link resolves to
    the nearest container listed in the BOM.
    """
    owner, item = _resolve_owner(_subobject_chain(obj, sub_name or ""), items)
    if item is not None:
        return Resolution(owner, item)
    if owner is not None:
        return Resolution(
            owner,
            None,
            tuple(_matching_rows(owner, items)),
            f"'{owner.Label}' matches several BOM rows.",
        )
    return Resolution(message="The selected object is not part of a component listed in this BOM.")


class ViewProjection:
    """Per-component projections of a TechDraw part view in its unscaled, unrotated frame."""

    def __init__(self, view: Any, items: List[BOMItem]) -> None:
        import FreeCAD as App
        import Part
        import TechDraw

        self._app = App
        self._part = Part
        self.view = view
        if bool(getattr(view, "Perspective", False)) or str(getattr(view, "TypeId", "")) not in _SUPPORTED_VIEW_TYPES:
            raise ValueError("Automatic part identification supports orthographic part/projection views only.")
        self.scale = float(getattr(view, "Scale", 1.0)) or 1.0

        center = view.getGeometricCenter()
        origin = view.projectPoint(App.Vector())
        axes = [
            view.projectPoint(axis) - origin
            for axis in (App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1))
        ]
        matrix = App.Matrix()
        # Rows are the view X/Y axes and the direction toward the viewer, so larger Z is nearer.
        matrix.A11, matrix.A12, matrix.A13 = [axis.x for axis in axes]
        matrix.A21, matrix.A22, matrix.A23 = [axis.y for axis in axes]
        direction = App.Vector(*getattr(view, "Direction", (0, 0, 1)))
        direction.normalize()
        matrix.A31, matrix.A32, matrix.A33 = direction.x, direction.y, direction.z
        projected_center = view.projectPoint(center)
        matrix.A14, matrix.A24, matrix.A34 = -projected_center.x, -projected_center.y, -direction.dot(center)

        self.components: List[_Component] = []
        for source in self._sources():
            for owner, item, shape in self._enumerate(source, items):
                transformed = shape.transformGeometry(matrix)
                groups = TechDraw.projectEx(transformed, App.Vector(0, 0, 1))
                edges = [edge for group in groups for edge in group.Edges]
                if not edges:
                    continue
                visible = [edge for group in groups[:_VISIBLE_GROUPS] for edge in group.Edges]
                self.components.append(
                    _Component(
                        owner, item, transformed,
                        Part.makeCompound(edges), Part.makeCompound(visible or edges),
                    )
                )
        diagonal = max((c.shape.BoundBox.DiagonalLength for c in self.components), default=1.0)
        self.tolerance = max(1e-4, diagonal * 1e-5)

    def _sources(self) -> List[Any]:
        sources: List[Any] = []
        for name in ("Source", "XSource"):
            value = getattr(self.view, name, None) or []
            sources.extend(value if isinstance(value, (list, tuple)) else [value])
        return sources

    def _enumerate(self, root: Any, items: List[BOMItem], path: str = "", ancestors: Tuple[Any, ...] = ()):
        obj = root.getSubObject(path, 1) if path else root
        if obj is None:
            return
        chain = ancestors + (obj,)
        linked = obj.getLinkedObject() if hasattr(obj, "getLinkedObject") else obj
        children = obj.getSubObjects() if hasattr(obj, "getSubObjects") else []
        if children and str(getattr(linked, "TypeId", "")) != "PartDesign::Body":
            for child in children:
                yield from self._enumerate(root, items, path + child, chain)
            return
        shape = self._part.getShape(root, path)
        if not shape.isNull():
            owner, item = _resolve_owner(chain, items)
            yield owner, item, shape

    def owns(self, owner: Any) -> bool:
        return any(component.owner == owner for component in self.components)

    def depth_at(self, component: _Component, x: float, y: float) -> Optional[float]:
        """Nearest-to-viewer depth of a component surface or edge on the sight line through (x, y)."""
        App = self._app
        box = component.shape.BoundBox
        tol = self.tolerance
        if not (box.XMin - tol <= x <= box.XMax + tol and box.YMin - tol <= y <= box.YMax + tol):
            return None
        line = self._part.makeLine(App.Vector(x, y, box.ZMax + 1.0), App.Vector(x, y, box.ZMin - 1.0))
        depths: List[float] = []
        if component.shape.Faces:
            try:
                depths = [vertex.Point.z for vertex in line.section(component.shape).Vertexes]
            except Exception:
                depths = []
        if not depths:
            distance, pairs, _info = component.shape.distToShape(line)
            if distance <= tol:
                depths = [pair[0].z for pair in pairs]
        return max(depths) if depths else None

    def _frontmost(self, hits: List[Tuple[Optional[float], _Component]], context: str) -> Resolution:
        if not hits:
            return Resolution(message=f"No BOM component found at the {context}.")
        depths = [depth if depth is not None else float("-inf") for depth, _component in hits]
        nearest = max(depths)
        front = [
            component
            for depth, (_unused, component) in zip(depths, hits)
            if depth >= nearest - self.tolerance
        ]
        rows = {}
        unlisted = []
        for component in front:
            if component.item is None:
                unlisted.append(component)
            else:
                rows.setdefault(component.item.sheet_row, component)
        if len(rows) == 1 and not unlisted:
            component = next(iter(rows.values()))
            return Resolution(component.owner, component.item)
        if not rows:
            label = getattr(unlisted[0].owner, "Label", "") if unlisted[0].owner is not None else ""
            detail = f" ('{label}')" if label else ""
            return Resolution(message=f"The component at the {context}{detail} is not uniquely listed in this BOM.")
        candidates = tuple(component.item for component in rows.values())
        names = ", ".join(f"{item.item_index} {item.name}" for item in candidates)
        return Resolution(
            candidates=candidates,
            message=f"Coincident geometry at the {context} belongs to several BOM items: {names}.",
        )

    def identify_point(self, x: float, y: float) -> Resolution:
        """Identify the front-most component at a point in the view's unscaled, unrotated frame."""
        hits = []
        for component in self.components:
            depth = self.depth_at(component, x, y)
            if depth is not None:
                hits.append((depth, component))
        if hits:
            return self._frontmost(hits, "balloon arrow point")

        point = self._part.Vertex(self._app.Vector(x, y, 0))
        radius = PICK_RADIUS_MM / self.scale
        near = []
        for component in self.components:
            distance, pairs, _info = component.visible_edges.distToShape(point)
            if distance <= radius:
                near.append((distance, component, pairs[0][0]))
        if not near:
            return Resolution(message="The balloon arrow does not point at a component in this view.")
        closest = min(distance for distance, _component, _point in near)
        hits = [
            (self.depth_at(component, nearest_point.x, nearest_point.y), component)
            for distance, component, nearest_point in near
            if distance <= closest + self.tolerance
        ]
        return self._frontmost(hits, "balloon arrow point")

    def identify_selection(self, sub_name: str) -> Resolution:
        """Identify the component owning a selected projected edge or vertex."""
        view = self.view
        if not sub_name:
            rows = {component.item.sheet_row: component for component in self.components if component.item}
            if len(rows) == 1 and all(component.item for component in self.components):
                component = next(iter(rows.values()))
                return Resolution(component.owner, component.item)
            return Resolution(message="View selected; the part is identified where the balloon arrow is placed.")
        if sub_name.startswith("Edge"):
            selected = view.getEdgeBySelection(sub_name)
        elif sub_name.startswith("Vertex"):
            selected = view.getVertexBySelection(sub_name)
        else:
            return Resolution(message="Face selected; the part is identified where the balloon arrow is placed.")
        # Selection geometry is drawn rotated; the projection frame is unrotated.
        selected.rotate(self._app.Vector(), self._app.Vector(0, 0, 1), -float(getattr(view, "Rotation", 0.0)))

        if sub_name.startswith("Edge"):
            match_tol = max(1e-7, selected.BoundBox.DiagonalLength * 1e-7)
            if selected.Length <= match_tol:
                return Resolution(message="The selected edge is degenerate.")
            candidates = [
                component
                for component in self.components
                if any(
                    abs(selected.common(edge).Length - selected.Length) <= match_tol
                    for edge in component.edges.Edges
                )
            ]
            sample = selected.valueAt((selected.FirstParameter + selected.LastParameter) / 2.0)
        else:
            candidates = [
                component
                for component in self.components
                if component.edges.distToShape(selected)[0] <= self.tolerance
            ]
            sample = selected.Point
        hits = [(self.depth_at(component, sample.x, sample.y), component) for component in candidates]
        return self._frontmost(hits, "selected geometry")


def identify_view_selection(view: Any, sub_name: str, items: List[BOMItem]) -> Resolution:
    return ViewProjection(view, items).identify_selection(sub_name)


def identify_view_point(view: Any, x: float, y: float, items: List[BOMItem]) -> Resolution:
    return ViewProjection(view, items).identify_point(x, y)


def resolve_view_selection(
    view: Any, sub_name: str, items: List[BOMItem]
) -> Tuple[Optional[Any], Optional[BOMItem]]:
    """Return ``(owner, item)`` for a projected edge/vertex, or ``(None, None)`` if not unique."""
    resolution = identify_view_selection(view, sub_name, items)
    if resolution.item is None:
        return None, None
    return resolution.owner, resolution.item