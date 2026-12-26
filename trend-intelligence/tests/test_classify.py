import unittest

from database import db
from processing.classify import classify, decide_video
from processing.text import words
from retrieval import rank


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


    def test_broad_words_need_a_second_keyword(self):
        self.assertEqual(classify("They thought it was just food"), "Other")
        self.assertEqual(classify("Sri Lankan Spicy Chili Gravy"), "Cooking")
        self.assertEqual(classify("රු 1000කට කිරිටොෆී කෑලි 20ක්"), "Cooking")

    def test_youtube_label_helps_but_does_not_decide_alone(self):
        self.assertEqual(decide_video("The God Legacy ep2", "20", "overall")[0], "Gaming")
        self.assertIsNone(decide_video("Motivation", "27", "overall")[0])
        self.assertEqual(decide_video("Motivation", "27", "search", "Education")[0], "Education")
        self.assertIsNone(decide_video("Taxi price", "20", "26")[0])
        self.assertIsNone(decide_video("The Masks took me in CHINA!", "22", "20")[0])

    def test_sinhala_words_stay_whole(self):
        self.assertEqual(words("ප්\u200dරතිඵල නිකුත්! #FreeFire"), ["ප්රතිඵල", "නිකුත්", "freefire"])
        self.assertEqual(rank.tokens("කොත්තු recipe"), {"කොත්තු", "recipe"})


class ReferenceOrderTests(unittest.TestCase):
    def test_gta_vi_matches_gta_6(self):
        self.assertEqual(db._title_words("GTA VI"), db._title_words("gta 6"))


if __name__ == "__main__":
    unittest.main()
