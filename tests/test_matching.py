import unittest

from src.services.matching import compare_field, compare_net_contents, validate_government_warning
from src.services.normalization import CANONICAL_GOVERNMENT_WARNING


class MatchingTests(unittest.TestCase):
    def test_brand_name_formatting_differences_count_as_possible_match(self):
        result = compare_field("brand_name", "STONE'S THROW", "Stone's Throw")
        self.assertIn(result["status"], {"Match", "Possible Match"})

    def test_net_contents_normalizes_equivalent_units(self):
        result = compare_net_contents("750 mL", "0.75 L")
        self.assertEqual(result["status"], "Match")

    def test_warning_without_all_caps_header_requires_review(self):
        warning_text = CANONICAL_GOVERNMENT_WARNING.replace("GOVERNMENT WARNING:", "Government Warning:")
        result = validate_government_warning(warning_text)
        self.assertEqual(result["status"], "Review Needed")


if __name__ == "__main__":
    unittest.main()
