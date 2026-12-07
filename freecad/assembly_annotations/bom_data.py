# SPDX-License-Identifier: MIT
"""Read item rows from a native Assembly::BomObject."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


@dataclass(frozen=True)
class BOMItem:
    """Display snapshot for one generated row in a native Assembly BOM."""

    item_index: str
    name: str
    quantity: str
    file_name: str
    sheet_row: int
    columns: Tuple[Tuple[str, str], ...] = ()

    @property
    def display_text(self) -> str:
        details = self.name or "(unnamed item)"
        if self.quantity:
            details += f"  (Qty: {self.quantity})"
        return f"{self.item_index}  -  {details}"

    def value_for_column(self, header: str) -> str:
        wanted = header.casefold()
        return next((value for name, value in self.columns if name.casefold() == wanted), "")


def _column_letter(index: int) -> str:
    """Return a spreadsheet column name for a zero-based index."""
    if index < 0:
        raise ValueError("Column index cannot be negative.")

    result = ""
    number = index + 1
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(ord("A") + remainder) + result
    return result


def _cell_text(sheet: Any, address: str) -> str:
    getter = getattr(sheet, "getContents", None)
    if not callable(getter):
        raise ValueError("The selected BOM does not expose Spreadsheet content access.")

    value = getter(address)
    if value is None:
        return ""
    if str(value) == "":
        return ""
    evaluated_getter = getattr(sheet, "get", None)
    if callable(evaluated_getter):
        return str(evaluated_getter(address))
    text = str(value).strip()
    if text.startswith("'"):
        text = text[1:]
    return text


def bom_cell_address(bom: Any, item: BOMItem, column: str) -> str:
    headers = [str(header).strip() for header in bom.columnsNames]
    matches = [index for index, header in enumerate(headers) if header.casefold() == column.casefold()]
    if len(matches) != 1:
        raise ValueError(f"The selected BOM column '{column}' is missing or ambiguous.")
    if item.sheet_row < 2:
        raise ValueError("A balloon must reference a BOM item row below the header.")
    return f"{_column_letter(matches[0])}{item.sheet_row}"


def read_bom_items(bom: Any) -> List[BOMItem]:
    """Read contiguous item rows from a native Assembly::BomObject.

    The native BOM generates item rows contiguously from spreadsheet row 2;
    its Index column is required because the balloon displays that value.
    """
    if getattr(bom, "TypeId", "") != "Assembly::BomObject":
        raise ValueError("Select a native Assembly::BomObject.")

    raw_headers = getattr(bom, "columnsNames", None)
    if raw_headers is None:
        raise ValueError("The selected Assembly BOM has no column definitions.")
    headers = [str(header).strip() for header in raw_headers]
    columns: Dict[str, int] = {header.casefold(): index for index, header in enumerate(headers)}

    index_column = columns.get("index")
    if index_column is None:
        raise ValueError("The selected BOM has no Index column; add it in the Assembly BOM editor.")

    items: List[BOMItem] = []
    row = 2
    while True:
        item_index = _cell_text(bom, f"{_column_letter(index_column)}{row}")
        if not item_index:
            break

        values = tuple(
            (header, _cell_text(bom, f"{_column_letter(column)}{row}"))
            for column, header in enumerate(headers)
        )
        values_by_header: Dict[str, str] = {header.casefold(): value for header, value in values}
        items.append(
            BOMItem(
                item_index=item_index,
                name=values_by_header.get("name", ""),
                quantity=values_by_header.get("quantity", ""),
                file_name=values_by_header.get("file name", ""),
                sheet_row=row,
                columns=values,
            )
        )
        row += 1

    if not items:
        raise ValueError("The selected Assembly BOM contains no item rows.")
    return items
