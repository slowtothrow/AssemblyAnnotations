# SPDX-License-Identifier: MIT
"""Document-persistent settings for Assembly Annotations."""

from __future__ import annotations

from typing import Any, Optional


SETTINGS_OBJECT_NAME = "AssemblyAnnotationsSettings"
PROPERTY_GROUP = "Assembly Annotations"

BUBBLE_SHAPES = (
    "Circular",
    "None",
    "Triangle",
    "Inspection",
    "Hexagon",
    "Square",
    "Rectangle",
    "Line",
)
END_TYPES = (
    "Filled arrow",
    "Open arrow",
    "Tick",
    "Dot",
    "Open circle",
    "Fork",
    "Filled triangle",
    "None",
)

DEFAULTS = {
    "SelectedColumn": "Index",
    "FallbackItemIndex": "",
    "FallbackItemName": "",
    "FallbackFileName": "",
    "BubbleShape": "Circular",
    "EndType": "Filled arrow",
    "ShapeScale": 1.0,
    "EndTypeScale": 1.0,
    "KinkLength": 5.0,
    "TextWrapLen": -1.0,
}


def find_settings(document: Any) -> Optional[Any]:
    getter = getattr(document, "getObject", None)
    settings = getter(SETTINGS_OBJECT_NAME) if callable(getter) else None
    if settings is None or getattr(settings, "TypeId", "") != "App::FeaturePython":
        return None
    return settings


def ensure_settings(document: Any) -> Any:
    settings = find_settings(document)
    if settings is None:
        settings = document.addObject("App::FeaturePython", SETTINGS_OBJECT_NAME)
        settings.Label = "Assembly Annotations Settings"
        view_object = getattr(settings, "ViewObject", None)
        if view_object is not None:
            view_object.hide()

    _ensure_property(
        settings,
        "App::PropertyLink",
        "SelectedBOM",
        None,
        "Native Assembly BOM selected in the Assembly Annotations panel.",
    )
    _ensure_property(
        settings,
        "App::PropertyString",
        "SelectedColumn",
        DEFAULTS["SelectedColumn"],
        "BOM column used as linked balloon text.",
    )
    _ensure_property(
        settings,
        "App::PropertyString",
        "FallbackItemIndex",
        DEFAULTS["FallbackItemIndex"],
        "Fallback BOM item index for view geometry without a source mapping.",
    )
    _ensure_property(
        settings,
        "App::PropertyString",
        "FallbackItemName",
        DEFAULTS["FallbackItemName"],
        "Fallback BOM item name snapshot.",
    )
    _ensure_property(
        settings,
        "App::PropertyString",
        "FallbackFileName",
        DEFAULTS["FallbackFileName"],
        "Fallback BOM item file name snapshot.",
    )
    _ensure_enum(
        settings,
        "BubbleShape",
        BUBBLE_SHAPES,
        DEFAULTS["BubbleShape"],
        "Default TechDraw balloon bubble shape.",
    )
    _ensure_enum(
        settings,
        "EndType",
        END_TYPES,
        DEFAULTS["EndType"],
        "Default TechDraw balloon leader end type.",
    )
    _ensure_property(
        settings,
        "App::PropertyFloat",
        "ShapeScale",
        DEFAULTS["ShapeScale"],
        "Default balloon bubble scale.",
    )
    _ensure_property(
        settings,
        "App::PropertyFloat",
        "EndTypeScale",
        DEFAULTS["EndTypeScale"],
        "Default balloon leader end scale.",
    )
    _ensure_property(
        settings,
        "App::PropertyLength",
        "KinkLength",
        DEFAULTS["KinkLength"],
        "Default balloon leader kink length in millimetres.",
    )
    _ensure_property(
        settings,
        "App::PropertyFloat",
        "TextWrapLen",
        DEFAULTS["TextWrapLen"],
        "Default balloon text wrap length; -1 disables wrapping.",
    )
    return settings


def _ensure_property(
    settings: Any,
    property_type: str,
    name: str,
    default: Any,
    description: str,
) -> None:
    if name not in getattr(settings, "PropertiesList", []):
        settings.addProperty(property_type, name, PROPERTY_GROUP, description)
        if default is not None:
            setattr(settings, name, default)


def _ensure_enum(
    settings: Any,
    name: str,
    values: tuple[str, ...],
    default: str,
    description: str,
) -> None:
    if name not in getattr(settings, "PropertiesList", []):
        settings.addProperty("App::PropertyEnumeration", name, PROPERTY_GROUP, description)
        setattr(settings, name, list(values))
        setattr(settings, name, default)
