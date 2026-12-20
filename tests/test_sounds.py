import os
import unittest
import wave

from osk import sounds


class Sounds(unittest.TestCase):
    def test_every_pack_generates_valid_audio(self):
        for pack, _name in sounds.PACKS:
            if pack == "custom":
                continue
            files = sounds.pack_files(pack)
            self.assertEqual(set(files), set(sounds.KINDS), pack)
            for kind, paths in files.items():
                self.assertEqual(len(paths), len(sounds.VARIANTS))
                for path in paths:
                    with wave.open(path) as w:
                        self.assertEqual(w.getframerate(), sounds.RATE)
                        ms = w.getnframes() * 1000 / sounds.RATE
                        self.assertTrue(10 < ms < 1500, f"{pack}/{kind} is {ms:.0f} ms")

    def test_custom_pack_falls_back_to_key_wav(self):
        self.assertEqual(sounds.pack_files("custom")["key"], [])
        os.makedirs(sounds.CUSTOM_DIR, exist_ok=True)
        sounds.write_wav(os.path.join(sounds.CUSTOM_DIR, "key.wav"), [0.0] * 400)
        files = sounds.pack_files("custom")
        self.assertTrue(all(files[k] for k in sounds.KINDS))
        self.assertEqual(files["enter"], files["key"])


if __name__ == "__main__":
    unittest.main()
