import unittest

from elrs_crsf_parser.app import LANGUAGE_OPTIONS, TEXT


class TestI18n(unittest.TestCase):
    def test_languages_have_same_keys(self):
        self.assertEqual(set(TEXT["en"]), set(TEXT["zh"]))

    def test_table_headers_have_five_columns(self):
        for language in TEXT.values():
            self.assertEqual(len(language["headers"]), 5)

    def test_language_options_match_translations(self):
        self.assertEqual(set(LANGUAGE_OPTIONS), set(TEXT))


if __name__ == "__main__":
    unittest.main()
