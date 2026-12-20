import string
import unittest

from osk import uinput


class KeyMap(unittest.TestCase):
    def test_every_printable_ascii_char_is_typeable(self):
        missing = [c for c in string.printable if c not in "\r\x0b\x0c" and c not in uinput.CHARS]
        self.assertEqual(missing, [])

    def test_chars_point_at_real_keys(self):
        for ch, (key, _shift) in uinput.CHARS.items():
            self.assertIn(key, uinput.KEYS, ch)

    def test_shifted_symbols(self):
        self.assertEqual(uinput.CHARS["A"], ("A", True))
        self.assertEqual(uinput.CHARS["a"], ("A", False))
        self.assertEqual(uinput.CHARS["!"], ("1", True))
        self.assertEqual(uinput.CHARS["?"], ("SLASH", True))

    def test_key_codes_are_unique(self):
        codes = list(uinput.KEYS.values())
        self.assertEqual(len(codes), len(set(codes)))


if __name__ == "__main__":
    unittest.main()
