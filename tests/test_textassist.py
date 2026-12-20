import os
import unittest

from osk import textassist as ta


class Distance(unittest.TestCase):
    def test_edit_distance(self):
        self.assertEqual(ta.edit_distance("teh", "the"), 1)       # swap counts once
        self.assertEqual(ta.edit_distance("kitten", "sitting"), 3)
        self.assertEqual(ta.edit_distance("", "abc"), 3)

    def test_match_case(self):
        self.assertEqual(ta.match_case("Teh", "the"), "The")
        self.assertEqual(ta.match_case("TEH", "the"), "THE")
        self.assertEqual(ta.match_case("teh", "the"), "the")

    def test_typo_like(self):
        self.assertTrue(ta.typo_like("occured", "occurred"))
        self.assertFalse(ta.typo_like("firefox", "firebox"))


@unittest.skipUnless(os.path.exists("/usr/share/hunspell/en_US.dic"), "no en_US Hunspell dictionary")
class Assistant(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = ta.Assistant()

    def test_fixes_common_typos(self):
        for typo, fix in {"teh": "the", "recieve": "receive", "definately": "definitely",
                          "seperate": "separate", "occured": "occurred", "wierd": "weird"}.items():
            self.assertEqual(self.a.autocorrection(typo), fix, typo)

    def test_leaves_names_and_slang_alone(self):
        for word in ("kde", "firefox", "Linux", "lol", "btw", "wayland", "okay"):
            self.assertIsNone(self.a.autocorrection(word), word)

    def test_contractions(self):
        self.assertEqual(self.a.autocorrection("dont"), "don't")
        self.assertEqual(self.a.autocorrection("im"), "I'm")
        self.assertEqual(self.a.autocorrection("i"), "I")
        self.assertEqual(self.a.autocorrection("Dont"), "Don't")

    def test_suggestions_start_with_typed_word(self):
        bar = self.a.suggestions("tomor")
        self.assertEqual(bar[0], "tomor")
        self.assertIn("tomorrow", bar)
        self.assertLessEqual(len(bar), 3)
        self.assertEqual(self.a.suggestions(""), [])

    def test_capitalised_word_keeps_case(self):
        self.assertEqual(self.a.completions("Tomor")[0], "Tomorrow")

    def test_kept_words_stop_being_corrected(self):
        self.a.remember("zorblax")
        self.assertTrue(self.a.is_known("zorblax"))
        self.assertIsNone(self.a.autocorrection("zorblax"))

    def test_learning_ranks_words_first(self):
        for _ in range(5):
            self.a.learn("tomorrowland")
        self.assertEqual(self.a.completions("tomorrowl", limit=1), ["tomorrowland"])

    def test_forget(self):
        self.a.remember("quuxify")
        self.a.forget_all()
        self.assertFalse(self.a.is_known("quuxify"))


if __name__ == "__main__":
    unittest.main()
