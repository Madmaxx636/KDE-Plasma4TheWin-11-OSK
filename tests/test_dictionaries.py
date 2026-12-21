import hashlib
import json
import os
import tempfile
import unittest

from osk import dictionaries as d
from osk import textassist

AFF = b"SET UTF-8\n"
DIC = "3\nhallo\nwelt\nschön\n".encode()


def entry(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


class Downloads(unittest.TestCase):
    def setUp(self):
        self.remote = tempfile.mkdtemp(prefix="osk-dict-remote-")
        os.makedirs(os.path.join(self.remote, "qq"))
        for kind, data in (("aff", AFF), ("dic", DIC)):
            with open(os.path.join(self.remote, "qq", f"index.{kind}"), "wb") as f:
                f.write(data)
        self.manifest = {"base": f"file://{self.remote}/", "languages": {"qq": {"aff": entry(AFF), "dic": entry(DIC)}}}
        d.remove("qq")
        self.addCleanup(d.remove, "qq")

    def corrupt(self, kind, data):
        with open(os.path.join(self.remote, "qq", f"index.{kind}"), "wb") as f:
            f.write(data)

    def test_download_installs_both_files(self):
        self.assertFalse(d.is_downloaded("qq"))
        d.download("qq", self.manifest)
        self.assertTrue(d.is_downloaded("qq"))
        aff, dic = d.downloaded_paths("qq")
        self.assertEqual(open(dic, "rb").read(), DIC)
        self.assertEqual(os.listdir(d.store_dir()), ["qq"])          # no staging leftovers

    def test_a_changed_file_is_rejected_and_nothing_is_installed(self):
        self.corrupt("dic", b"3\nhallo\nwelt\nevil\n")                # same size class, different bytes
        with self.assertRaises(d.DictionaryError):
            d.download("qq", self.manifest)
        self.assertFalse(d.is_downloaded("qq"))
        self.assertEqual(os.listdir(d.store_dir()) if os.path.exists(d.store_dir()) else [], [])

    def test_an_oversize_file_is_rejected(self):
        self.corrupt("dic", DIC + b"x" * 5000)
        with self.assertRaises(d.DictionaryError):
            d.download("qq", self.manifest)
        self.assertFalse(d.is_downloaded("qq"))

    def test_a_failed_update_keeps_the_working_dictionary(self):
        d.download("qq", self.manifest)
        self.corrupt("aff", b"tampered")
        with self.assertRaises(d.DictionaryError):
            d.download("qq", self.manifest)
        self.assertEqual(open(d.downloaded_paths("qq")[1], "rb").read(), DIC)

    def test_unknown_language_and_plain_http_are_refused(self):
        with self.assertRaises(d.DictionaryError):
            d.download("zz", self.manifest)
        with self.assertRaises(d.DictionaryError):
            d.default_fetch("http://example.com/x", 10)

    def test_speller_uses_a_downloaded_dictionary(self):
        if not os.path.exists("/usr/lib/x86_64-linux-gnu/libhunspell-1.7.so.0") and not textassist.Speller("en_US").h:
            self.skipTest("no Hunspell")
        d.download("qq", self.manifest)
        orig = d.load_manifest
        d.load_manifest = lambda path=None: self.manifest
        try:
            s = textassist.Speller("qq")
            self.assertEqual((s.lang, s.source), ("qq", "downloaded"))
            self.assertTrue(s.spell("hallo"))
            self.assertTrue(s.spell("schön"))                         # non-ASCII goes through the dictionary's encoding
            self.assertFalse(s.spell("zzzz"))
        finally:
            d.load_manifest = orig


class Matching(unittest.TestCase):
    manifest = {"languages": {"en": {}, "en-GB": {}, "de": {}, "de-AT": {}, "pt": {}, "pt-PT": {}}}

    def test_candidates(self):
        self.assertEqual(d.candidates("pt_BR.UTF-8"), ["pt-BR", "pt"])
        self.assertEqual(d.candidates("de"), ["de"])
        self.assertEqual(d.candidates(""), [])

    def test_pick_prefers_the_regional_variant(self):
        self.assertEqual(d.pick("en_GB", self.manifest), "en-GB")
        self.assertEqual(d.pick("de_AT.UTF-8", self.manifest), "de-AT")
        self.assertEqual(d.pick("pt_BR", self.manifest), "pt")
        self.assertEqual(d.pick("en_US", self.manifest), "en")
        self.assertIsNone(d.pick("xx_XX", self.manifest))

    def test_the_shipped_manifest_is_sane(self):
        m = d.load_manifest()
        self.assertTrue(m["base"].startswith("https://"))
        self.assertGreater(len(m["languages"]), 50)
        for lang, e in m["languages"].items():
            for kind in ("aff", "dic"):
                self.assertEqual(len(e[kind]["sha256"]), 64, lang)
                self.assertGreater(e[kind]["size"], 0, lang)
                self.assertLess(e[kind]["size"], 40_000_000, lang)


if __name__ == "__main__":
    unittest.main()
