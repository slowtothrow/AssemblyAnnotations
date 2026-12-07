import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from freecad.assembly_annotations.bom_data import BOMItem
from freecad.assembly_annotations.source_mapping import resolve_source_item


class SourceMappingTests(unittest.TestCase):
    def test_unique_label_matches_when_source_path_is_unavailable(self):
        source = SimpleNamespace(TypeId="PartDesign::Feature", Label="Bracket")
        item = BOMItem("1", "Bracket", "1", "", 2)

        self.assertIs(resolve_source_item(source, [item]), item)

    def test_duplicate_labels_require_unique_matching_file_path(self):
        source_document = SimpleNamespace(FileName=r"C:\parts\bracket.FCStd")
        source = SimpleNamespace(
            TypeId="PartDesign::Feature",
            Label="Bracket",
            Document=source_document,
        )
        first = BOMItem("1", "Bracket", "1", "other.FCStd", 2)
        second = BOMItem("2", "Bracket", "1", "bracket.FCStd", 3)

        self.assertIs(resolve_source_item(source, [first, second]), second)

    def test_unique_label_is_rejected_if_available_path_conflicts(self):
        source_document = SimpleNamespace(FileName=r"C:\parts\other.FCStd")
        source = SimpleNamespace(
            TypeId="PartDesign::Feature",
            Label="Bracket",
            Document=source_document,
        )
        item = BOMItem("1", "Bracket", "1", r"C:\parts\bracket.FCStd", 2)

        self.assertIsNone(resolve_source_item(source, [item]))

    def test_ambiguous_label_without_paths_does_not_guess(self):
        source = SimpleNamespace(TypeId="PartDesign::Feature", Label="Bracket")
        items = [
            BOMItem("1", "Bracket", "1", "", 2),
            BOMItem("2", "Bracket", "1", "", 3),
        ]

        self.assertIsNone(resolve_source_item(source, items))

    def test_assembly_container_is_not_mapped(self):
        source = SimpleNamespace(TypeId="Assembly::AssemblyObject", Label="Assembly")
        item = BOMItem("1", "Assembly", "1", "", 2)

        self.assertIsNone(resolve_source_item(source, [item]))

    def test_ambiguous_body_does_not_fall_back_to_enclosing_part(self):
        parent = SimpleNamespace(TypeId="App::Part", Label="Enclosure")
        body = SimpleNamespace(
            TypeId="PartDesign::Body", Label="Bracket",
            getParentGeoFeatureGroup=lambda: parent,
        )
        items = [
            BOMItem("1", "Enclosure", "1", "", 2),
            BOMItem("1.1", "Bracket", "1", "", 3),
            BOMItem("2.1", "Bracket", "1", "", 4),
        ]
        self.assertIsNone(resolve_source_item(body, items))


if __name__ == "__main__":
    unittest.main()
