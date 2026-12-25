import unittest

from database import db
from processing.classify import classify


class ClassifyTests(unittest.TestCase):
    def test_short_keywords_need_a_whole_word(self):
        self.assertEqual(classify("Taxi price"), "Other")
        self.assertEqual(classify("ump grandprice #freefire"), "Gaming")
        self.assertEqual(classify("Fried rice"), "Cooking")

    def test_hashtags_and_sinhala(self):
        self.assertEqual(classify("#easyrecipe"), "Cooking")
        self.assertEqual(classify("අලුත් ගේම් එකක්"), "Gaming")
        self.assertEqual(classify("කිරිබත් හදමු"), "Cooking")
        self.assertEqual(classify("විභාගයට පාඩම් කරමු"), "Education")


class ReferenceOrderTests(unittest.TestCase):
    def test_gta_vi_matches_gta_6(self):
        self.assertEqual(db._title_words("GTA VI"), db._title_words("gta 6"))


if __name__ == "__main__":
    unittest.main()
