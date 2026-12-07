# SPDX-License-Identifier: MIT
"""Apply BOM data and panel styling to a newly created TechDraw balloon."""

from __future__ import annotations

from typing import Any, Optional

from .bom_data import BOMItem, bom_cell_address


MANAGED_PROPERTY = "AssemblyAnnotationsManaged"
BOM_PROPERTY = "AssemblyAnnotationsBOM"
COLUMN_PROPERTY = "AssemblyAnnotationsBOMColumn"
ITEM_INDEX_PROPERTY = "AssemblyAnnotationsItemIndex"
ITEM_NAME_PROPERTY = "AssemblyAnnotationsItemName"
ITEM_FILE_PROPERTY = "AssemblyAnnotationsFileName"
VIEW_PROPERTY = "AssemblyAnnotationsSourceView"
SOURCE_COMPONENT_PROPERTY = "AssemblyAnnotationsSourceComponent"
CELL_PROPERTY = "AssemblyAnnotationsBOMCell"
PROPERTY_GROUP = "Assembly Annotations"


def _add_metadata_property(obj: Any, prop_type: str, name: str, description: str) -> None:
    if name not in getattr(obj, "PropertiesList", []):
        obj.addProperty(prop_type, name, PROPERTY_GROUP, description)


def apply_bom_item_to_balloon(
    document: Any,
    balloon: Any,
    bom: Any,
    source_view: Any,
    source_component: Optional[Any],
    item: BOMItem,
    column: str,
    settings: Any,
) -> str:
    """Link a native balloon's text to a BOM cell and record its row identity."""
    if getattr(balloon, "TypeId", "") != "TechDraw::DrawViewBalloon":
        raise ValueError("The newly created TechDraw object is not a balloon.")
    if getattr(bom, "TypeId", "") != "Assembly::BomObject":
        raise ValueError("Select a native Assembly::BomObject.")
    if balloon not in getattr(document, "Objects", []) or bom not in getattr(document, "Objects", []):
        raise ValueError("The balloon and BOM must belong to the same active document.")

    text = item.value_for_column(column)
    cell = bom_cell_address(bom, item, column)
    if not text:
        raise ValueError(
            f"BOM item {item.item_index} has no value in the selected column '{column}'."
        )

    document.openTransaction("Link Assembly BOM Item to Balloon")
    try:
        _add_metadata_property(
            balloon,
            "App::PropertyString",
            CELL_PROPERTY,
            "Spreadsheet cell referenced by the balloon Text expression.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyBool",
            MANAGED_PROPERTY,
            "Marks this balloon as managed by Assembly Annotations.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyLink",
            BOM_PROPERTY,
            "Native Assembly BOM used by this balloon.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyString",
            COLUMN_PROPERTY,
            "BOM column used for the balloon text.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyString",
            ITEM_INDEX_PROPERTY,
            "BOM item index snapshot recorded when the balloon was linked.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyString",
            ITEM_NAME_PROPERTY,
            "BOM item name snapshot recorded when the balloon was linked.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyString",
            ITEM_FILE_PROPERTY,
            "BOM file name snapshot recorded when the balloon was linked.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyLink",
            VIEW_PROPERTY,
            "TechDraw source view selected when the balloon was linked.",
        )
        _add_metadata_property(
            balloon,
            "App::PropertyXLink",
            SOURCE_COMPONENT_PROPERTY,
            "Resolved source component when TechDraw selection mapping is available.",
        )

        balloon.setExpression("Text", f"{bom.Name}.{cell}")
        balloon.BubbleShape = str(settings.BubbleShape)
        balloon.EndType = str(settings.EndType)
        balloon.ShapeScale = float(settings.ShapeScale)
        balloon.EndTypeScale = float(settings.EndTypeScale)
        balloon.KinkLength = float(settings.KinkLength)
        balloon.TextWrapLen = float(settings.TextWrapLen)
        setattr(balloon, MANAGED_PROPERTY, True)
        setattr(balloon, BOM_PROPERTY, bom)
        setattr(balloon, COLUMN_PROPERTY, column)
        setattr(balloon, ITEM_INDEX_PROPERTY, item.item_index)
        setattr(balloon, ITEM_NAME_PROPERTY, item.name)
        setattr(balloon, ITEM_FILE_PROPERTY, item.file_name)
        setattr(balloon, VIEW_PROPERTY, source_view)
        setattr(balloon, SOURCE_COMPONENT_PROPERTY, source_component)
        setattr(balloon, CELL_PROPERTY, cell)
        balloon.recompute()
        document.commitTransaction()
    except Exception:
        document.abortTransaction()
        raise

    return text
