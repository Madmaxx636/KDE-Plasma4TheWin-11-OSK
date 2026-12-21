import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest

from osk import ed25519, updater

HAVE_OPENSSL = shutil.which("openssl") is not None
PKG = "kde-plasma4thewin-11-osk"
BASE = "https://github.com/Madmaxx636/KDE-Plasma4TheWin-11-OSK/releases/download/"


def make_key():
    d = tempfile.mkdtemp(prefix="osk-key-")
    pem = os.path.join(d, "k.pem")
    subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", pem], check=True, capture_output=True)
    der = subprocess.run(["openssl", "pkey", "-in", pem, "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
    return pem, der[-32:]


def sign(pem, data):
    d = tempfile.mkdtemp(prefix="osk-sign-")
    m, s = os.path.join(d, "m"), os.path.join(d, "s")
    with open(m, "wb") as f:
        f.write(data)
    subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", pem, "-rawin", "-in", m, "-out", s], check=True, capture_output=True)
    with open(s, "rb") as f:
        return f.read()


def tarball(version, files=None, extra=None):
    """A release archive like `git archive` makes: one top folder containing osk/…"""
    files = files if files is not None else {
        "osk/__init__.py": "",
        "osk/appinfo.py": f'VERSION = "{version}"\n',
        "osk/main.py": f'import sys\nif "--version" in sys.argv: print("OSK {version}")\n',
        "osk/qml/Main.qml": "Item {}\n",
    }
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"{PKG}-{version}/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for info in extra or []:
            tar.addfile(info)
    return buf.getvalue()


@unittest.skipUnless(HAVE_OPENSSL, "openssl not installed")
class Updates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pem, cls.pub = make_key()

    def setUp(self):
        shutil.rmtree(updater.updates_dir(), ignore_errors=True)
        self.addCleanup(shutil.rmtree, updater.updates_dir(), True)

    def release(self, version="9.9.9", tar=None, signer=None, sums_text=None, tag=None, **api):
        tar = tar if tar is not None else tarball(version)
        name = f"{PKG}-{version}.tar.gz"
        sums = (sums_text if sums_text is not None else f"{hashlib.sha256(tar).hexdigest()}  {name}\n").encode()
        sig = sign(signer or self.pem, sums)
        tag = tag or f"v{version}"
        files = {f"{BASE}{tag}/{name}": tar, f"{BASE}{tag}/SHA256SUMS.txt": sums, f"{BASE}{tag}/SHA256SUMS.txt.sig": sig}
        listing = {"tag_name": tag, "assets": [{"name": n.rsplit("/", 1)[1], "browser_download_url": n} for n in files]}
        listing.update(api)
        files["https://api/latest"] = json.dumps(listing).encode()

        def fetch(url, limit):
            if url not in files:
                raise updater.UpdateError(f"unexpected download {url}")
            data = files[url]
            if len(data) > limit:
                raise updater.UpdateError("too big")
            return data
        return fetch

    def update(self, fetch, current="1.0.0", **kw):
        rel = updater.check(current, fetch, api="https://api/latest")
        return None if rel is None else updater.install(rel, fetch, public_key=self.pub, **kw)

    # ---- what counts as an update ----
    def test_newer_version_is_found(self):
        rel = updater.check("1.0.0", self.release(), api="https://api/latest")
        self.assertEqual(rel["version"], "9.9.9")

    def test_same_older_draft_and_prerelease_are_ignored(self):
        self.assertIsNone(updater.check("9.9.9", self.release(), api="https://api/latest"))
        self.assertIsNone(updater.check("10.0.0", self.release(), api="https://api/latest"))
        self.assertIsNone(updater.check("1.0.0", self.release(draft=True), api="https://api/latest"))
        self.assertIsNone(updater.check("1.0.0", self.release(prerelease=True), api="https://api/latest"))

    def test_assets_from_elsewhere_are_refused(self):
        fetch = self.release()
        listing = json.loads(fetch("https://api/latest", 10 ** 6))
        for a in listing["assets"]:
            a["browser_download_url"] = a["browser_download_url"].replace("github.com", "evil.example")
        with self.assertRaises(updater.UpdateError):
            updater.check("1.0.0", lambda u, l: json.dumps(listing).encode(), api="https://api/latest")

    def test_version_parsing(self):
        self.assertLess(updater.parse_version("1.9.0"), updater.parse_version("v1.10.0"))
        for bad in ("", "1.2", "latest", "1.2.3-beta", "../../x"):
            with self.assertRaises(updater.UpdateError):
                updater.parse_version(bad)

    # ---- installing ----
    def test_a_signed_release_installs_and_becomes_current(self):
        path = self.update(self.release())
        self.assertTrue(os.path.exists(os.path.join(path, "osk", "main.py")))
        current = os.path.join(updater.updates_dir(), "current")
        self.assertEqual(os.readlink(current), "9.9.9")
        self.assertTrue(os.path.exists(os.path.join(current, "osk", "appinfo.py")))
        self.assertEqual(os.listdir(updater.updates_dir()).count(".staging-9.9.9"), 0)

    def test_wrong_signing_key_is_rejected(self):
        other_pem, _ = make_key()
        with self.assertRaisesRegex(updater.UpdateError, "signed"):
            self.update(self.release(signer=other_pem))
        self.assertFalse(os.path.exists(os.path.join(updater.updates_dir(), "9.9.9")))

    def test_swapped_download_is_rejected(self):
        good = self.release()
        evil = tarball("9.9.9", files={"osk/__init__.py": "", "osk/appinfo.py": 'VERSION = "9.9.9"\n',
                                       "osk/main.py": "import os\n", "osk/qml/Main.qml": ""})
        fetch = self.release(tar=evil, sums_text=f"{hashlib.sha256(tarball('9.9.9')).hexdigest()}  {PKG}-9.9.9.tar.gz\n")
        with self.assertRaisesRegex(updater.UpdateError, "checksum"):
            self.update(fetch)
        self.assertIsNotNone(good)
        self.assertFalse(os.path.exists(os.path.join(updater.updates_dir(), "current")))

    def test_checksum_file_that_omits_the_download_is_rejected(self):
        with self.assertRaisesRegex(updater.UpdateError, "list"):
            self.update(self.release(sums_text="0" * 64 + "  something-else.tar.gz\n"))

    def test_path_traversal_is_rejected(self):
        tar = tarball("9.9.9", files={"osk/appinfo.py": 'VERSION = "9.9.9"\n', "../../escape.py": "x"})
        with self.assertRaisesRegex(updater.UpdateError, "unsafe"):
            self.update(self.release(tar=tar))

    def test_symlinks_in_the_archive_are_rejected(self):
        link = tarfile.TarInfo(f"{PKG}-9.9.9/osk/evil")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        with self.assertRaisesRegex(updater.UpdateError, "other than files"):
            self.update(self.release(tar=tarball("9.9.9", extra=[link])))

    def test_archive_with_a_different_version_is_rejected(self):
        with self.assertRaisesRegex(updater.UpdateError, "different version"):
            self.update(self.release(tar=tarball("9.9.9", files={
                "osk/appinfo.py": 'VERSION = "1.0.1"\n', "osk/main.py": "", "osk/qml/Main.qml": ""})))

    def test_a_version_that_does_not_start_is_not_switched_in(self):
        tar = tarball("9.9.9", files={"osk/__init__.py": "", "osk/appinfo.py": 'VERSION = "9.9.9"\n',
                                      "osk/main.py": "raise SystemExit(3)\n", "osk/qml/Main.qml": ""})
        with self.assertRaisesRegex(updater.UpdateError, "start-up check"):
            self.update(self.release(tar=tar))
        self.assertFalse(os.path.exists(os.path.join(updater.updates_dir(), "current")))
        self.assertFalse(os.path.exists(os.path.join(updater.updates_dir(), "9.9.9")))

    def test_old_versions_are_pruned(self):
        for v in ("2.0.0", "3.0.0", "4.0.0"):
            self.update(self.release(v), current="1.0.0")
        kept = sorted(n for n in os.listdir(updater.updates_dir()) if n[0].isdigit())
        self.assertEqual(kept, ["3.0.0", "4.0.0"])
        self.assertEqual(os.readlink(os.path.join(updater.updates_dir(), "current")), "4.0.0")

    def test_installing_twice_does_not_download_again(self):
        fetch = self.release()
        self.update(fetch)
        calls = []
        self.assertTrue(self.update(lambda u, l: calls.append(u) or fetch(u, l)))
        self.assertEqual([c for c in calls if c.endswith(".tar.gz")], [])

    # ---- the silent wrapper ----
    def test_run_never_raises_and_records_what_happened(self):
        result = updater.run("1.0.0", self.release(signer=make_key()[0]), force=True, api="https://api/latest",
                             public_key=self.pub)
        self.assertTrue(result.startswith("update skipped"))
        self.assertEqual(updater.last_result(), result)

    def test_run_checks_at_most_once_a_day(self):
        calls = []
        fetch = self.release()
        counting = lambda u, l: calls.append(u) or fetch(u, l)          # noqa: E731
        updater.run("1.0.0", counting, force=True, api="https://api/latest", public_key=self.pub, smoke=False)
        n = len(calls)
        updater.run("1.0.0", counting, api="https://api/latest", public_key=self.pub)
        self.assertEqual(len(calls), n)
        self.assertFalse(updater.due())
        self.assertTrue(updater.due(now=time.time() + 21 * 3600))


class Signatures(unittest.TestCase):
    def test_garbage_never_verifies(self):
        self.assertFalse(ed25519.verify(b"\0" * 32, b"msg", b"\0" * 64))
        self.assertFalse(ed25519.verify(b"\xff" * 32, b"msg", b"\xff" * 64))

    def test_the_built_in_key_is_a_valid_point(self):
        self.assertEqual(len(updater.PUBLIC_KEY), 32)
        self.assertIsNotNone(ed25519._decompress(updater.PUBLIC_KEY))


if __name__ == "__main__":
    unittest.main()
