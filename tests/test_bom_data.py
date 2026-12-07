import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from freecad.assembly_annotations.balloons import (
    BOM_PROPERTY,
    COLUMN_PROPERTY,
    ITEM_INDEX_PROPERTY,
    MANAGED_PROPERTY,
    SOURCE_COMPONENT_PROPERTY,
    VIEW_PROPERTY,
    apply_bom_item_to_balloon,
)
from freecad.assembly_annotations.bom_data import BOMItem, _column_letter, read_bom_items


class FakeBOM:
    TypeId = "Assembly::BomObject"

    def __init__(self, columns, cells):
        self.Name = "Bill_of_Materials"
        self.columnsNames = columns
        self._cells = cells

    def getContents(self, address):
        return self._cells.get(address, "")


class FakeBalloon:
    TypeId = "TechDraw::DrawViewBalloon"

    def __init__(self):
        self.PropertiesList = []
        self.recompute_count = 0

    def addProperty(self, _prop_type, name, _group, _description):
        self.PropertiesList.append(name)

    def recompute(self):
        self.recompute_count += 1

    def setExpression(self, prop, expression):
        self.expression = (prop, expression)


class FakeDocument:
    def __init__(self, *objects):
        self.Objects = list(objects)
        self.opened_transactions = []
        self.committed_transactions = 0
        self.aborted_transactions = 0

    def openTransaction(self, name):
        self.opened_transactions.append(name)

    def commitTransaction(self):
        self.committed_transactions += 1

    def abortTransaction(self):
        self.aborted_transactions += 1


class BOMDataTests(unittest.TestCase):
    def test_column_letter_supports_multi_letter_columns(self):
        self.assertEqual(_column_letter(0), "A")
        self.assertEqual(_column_letter(25), "Z")
        self.assertEqual(_column_letter(26), "AA")

    def test_reads_rows_using_column_headers_not_fixed_positions(self):
        bom = FakeBOM(
            ["Name", "Quantity", "Index", "File Name", "Description"],
            {
                "A2": "Bracket",
                "B2": "2",
                "C2": "'1.2",
                "D2": "parts.FCStd",
                "E2": "Mounting bracket",
                "A3": "Screw",
                "B3": "4",
                "C3": "1.3",
                "D3": "hardware.FCStd",
                "E3": "Fastener",
            },
        )

        items = read_bom_items(bom)

        self.assertEqual(
            items,
            [
                BOMItem(
                    "1.2",
                    "Bracket",
                    "2",
                    "parts.FCStd",
                    2,
                    (
                        ("Name", "Bracket"),
                        ("Quantity", "2"),
                        ("Index", "1.2"),
                        ("File Name", "parts.FCStd"),
                        ("Description", "Mounting bracket"),
                    ),
                ),
                BOMItem(
                    "1.3",
                    "Screw",
                    "4",
                    "hardware.FCStd",
                    3,
                    (
                        ("Name", "Screw"),
                        ("Quantity", "4"),
                        ("Index", "1.3"),
                        ("File Name", "hardware.FCStd"),
                        ("Description", "Fastener"),
                    ),
                ),
            ],
        )
        self.assertEqual(items[0].value_for_column("description"), "Mounting bracket")

    def test_optional_columns_are_empty(self):
        bom = FakeBOM(["Index"], {"A2": "1"})

        item = read_bom_items(bom)[0]

        self.assertEqual(item.name, "")
        self.assertEqual(item.quantity, "")
        self.assertEqual(item.file_name, "")
        self.assertEqual(item.value_for_column("Index"), "1")

    def test_formula_column_uses_evaluated_text(self):
        bom = FakeBOM(["Index", "Name", "Description"], {
            "A2": "'1", "B2": "Bracket", "C2": '= "Mounting " + B2',
        })
        bom.get = lambda address: {
            "A2": "1", "B2": "Bracket", "C2": "Mounting Bracket",
        }[address]
        self.assertEqual(read_bom_items(bom)[0].value_for_column("Description"), "Mounting Bracket")

    def test_missing_index_column_is_reported(self):
        bom = FakeBOM(["Name", "Quantity"], {"A2": "Bracket", "B2": "1"})

        with self.assertRaisesRegex(ValueError, "no Index column"):
            read_bom_items(bom)

    def test_wrong_bom_type_is_rejected(self):
        bom = SimpleNamespace(TypeId="Spreadsheet::Sheet", columnsNames=["Index"])

        with self.assertRaisesRegex(ValueError, "native Assembly::BomObject"):
            read_bom_items(bom)

    def test_empty_bom_is_reported(self):
        bom = FakeBOM(["Index", "Name"], {})

        with self.assertRaisesRegex(ValueError, "contains no item rows"):
            read_bom_items(bom)

    def test_apply_bom_item_updates_native_balloon_and_persists_snapshot(self):
        bom = FakeBOM(
            ["Index", "Name", "Description"],
            {"A2": "1", "B2": "Bracket", "C2": "Mounting bracket"},
        )
        view = SimpleNamespace(TypeId="TechDraw::DrawViewPart", Name="View")
        component = SimpleNamespace(TypeId="PartDesign::Feature", Name="Bracket")
        balloon = FakeBalloon()
        document = FakeDocument(bom, view, component, balloon)
        settings = SimpleNamespace(
            BubbleShape="Circular",
            EndType="Filled arrow",
            ShapeScale=1.0,
            EndTypeScale=1.0,
            KinkLength=5.0,
            TextWrapLen=-1,
        )

        text = apply_bom_item_to_balloon(
            document,
            balloon,
            bom,
            view,
            component,
            read_bom_items(bom)[0],
            "Description",
            settings,
        )

        self.assertEqual(text, "Mounting bracket")
        self.assertEqual(balloon.expression, ("Text", "Bill_of_Materials.C2"))
        self.assertEqual(balloon.AssemblyAnnotationsBOMCell, "C2")
        self.assertIs(getattr(balloon, BOM_PROPERTY), bom)
        self.assertIs(getattr(balloon, VIEW_PROPERTY), view)
        self.assertIs(getattr(balloon, SOURCE_COMPONENT_PROPERTY), component)
        self.assertEqual(getattr(balloon, COLUMN_PROPERTY), "Description")
        self.assertEqual(getattr(balloon, ITEM_INDEX_PROPERTY), "1")
        self.assertTrue(getattr(balloon, MANAGED_PROPERTY))
        self.assertEqual(balloon.BubbleShape, "Circular")
        self.assertEqual(balloon.EndType, "Filled arrow")
        self.assertEqual(document.committed_transactions, 1)
        self.assertEqual(document.aborted_transactions, 0)
        self.assertEqual(balloon.recompute_count, 1)

    def test_apply_bom_item_rejects_empty_column_value_before_transaction(self):
        bom = FakeBOM(["Index", "Description"], {"A2": "1", "B2": ""})
        view = SimpleNamespace(TypeId="TechDraw::DrawViewPart", Name="View")
        balloon = FakeBalloon()
        document = FakeDocument(bom, view, balloon)
        settings = SimpleNamespace(
            BubbleShape="Circular",
            EndType="Filled arrow",
            ShapeScale=1.0,
            EndTypeScale=1.0,
            KinkLength=5.0,
            TextWrapLen=-1,
        )

        with self.assertRaisesRegex(ValueError, "no value in the selected column"):
            apply_bom_item_to_balloon(
                document,
                balloon,
                bom,
                view,
                None,
                read_bom_items(bom)[0],
                "Description",
                settings,
            )

        self.assertEqual(document.opened_transactions, [])
        self.assertEqual(document.committed_transactions, 0)
        self.assertEqual(document.aborted_transactions, 0)


if __name__ == "__main__":
    unittest.main()
