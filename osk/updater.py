"""Silent self-updates, with no prompts, notifications or passwords.

System packages can only be changed by root, so updates go into the user's own data folder instead:

    ~/.local/share/kde-plasma4thewin-11-osk/updates/<version>/     one folder per downloaded version
    ~/.local/share/kde-plasma4thewin-11-osk/updates/current        symlink to the newest good one

The launcher runs that copy instead of the installed one whenever it is newer. The package manager still
owns the installed copy and keeps working as usual.

What makes it safe to do unattended:
  * the release's checksum file must carry a valid Ed25519 signature from the project's release key
    (the public key is built into the app), and the download must match the signed checksum;
  * the archive is unpacked by hand (no links, no absolute paths, size limits) into a staging folder;
  * the new version must start (`--version`) before it is switched in; and a version that was started
    but never reached a working window is marked bad by the launcher and skipped from then on;
  * only strictly newer versions are accepted, one check a day, and two old versions are kept.
"""
import fcntl
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time

from . import appinfo, dictionaries, ed25519

REPO = "Madmaxx636/KDE-Plasma4TheWin-11-OSK"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
TRUSTED_PREFIX = f"https://github.com/{REPO}/releases/download/"
# Ed25519 public key that release checksums must be signed with (see .github/workflows/release.yml)
PUBLIC_KEY = bytes.fromhex(appinfo.UPDATE_PUBLIC_KEY)

CHECK_EVERY = 20 * 3600          # seconds between checks
MAX_API = 1_000_000
MAX_SUMS = 65_536
MAX_TARBALL = 30_000_000
MAX_UNPACKED = 150_000_000
MAX_FILES = 5_000
KEEP = 2


class UpdateError(Exception):
    pass


def parse_version(text):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (text or "").strip())
    if not m:
        raise UpdateError(f"not a release version: {text!r}")
    return tuple(int(g) for g in m.groups())


def updates_dir():
    return os.path.join(appinfo.DATA_DIR, "updates")


def installed_dir():
    """The folder holding the osk/ package that is running now."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def disabled_by_packager():
    """A distribution can ship an empty NO_UPDATE file next to osk/ to switch self-updates off."""
    return os.path.exists(os.path.join(installed_dir(), "NO_UPDATE"))


def default_fetch(url, limit):
    return dictionaries.default_fetch(url, limit)


# ---- 1. is there something newer? ----
def check(current, fetch=default_fetch, api=API, trusted=TRUSTED_PREFIX):
    """The latest release if it is newer than `current`, as {'version', 'urls'}; otherwise None."""
    try:
        data = json.loads(fetch(api, MAX_API))
    except ValueError as e:
        raise UpdateError(f"bad release information: {e}") from e
    if data.get("draft") or data.get("prerelease"):
        return None
    version = data.get("tag_name", "")
    if parse_version(version) <= parse_version(current):
        return None
    ver = version.lstrip("v")
    names = {"tar": f"{appinfo.PKG}-{ver}.tar.gz", "sums": "SHA256SUMS.txt", "sig": "SHA256SUMS.txt.sig"}
    assets = {a.get("name"): a.get("browser_download_url", "") for a in data.get("assets", [])}
    urls = {}
    for key, name in names.items():
        url = assets.get(name)
        if not url:
            raise UpdateError(f"release {version} has no {name}")
        if not url.startswith(trusted):
            raise UpdateError(f"{name} is not hosted where expected")
        urls[key] = url
    return {"version": ver, "urls": urls, "names": names}


# ---- 2. download, verify, unpack, test, switch ----
def _unpack(tar_bytes, dest):
    """Unpack into `dest`, dropping the archive's top folder. Refuses anything but plain files and folders."""
    total = count = 0
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
        for m in tar:
            parts = [p for p in m.name.split("/") if p not in ("", ".")]
            if m.name.startswith("/") or ".." in parts:
                raise UpdateError(f"unsafe path in archive: {m.name}")
            if len(parts) <= 1 and not m.isdir():
                continue                                   # files beside the top folder (pax headers)
            rel = parts[1:]
            if not rel:
                continue
            count += 1
            total += max(m.size, 0)
            if count > MAX_FILES or total > MAX_UNPACKED:
                raise UpdateError("archive is too large")
            target = os.path.join(dest, *rel)
            if m.isdir():
                os.makedirs(target, exist_ok=True)
            elif m.isfile():
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with tar.extractfile(m) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)
                os.chmod(target, 0o755 if m.mode & 0o111 else 0o644)
            else:
                raise UpdateError(f"archive contains something other than files: {m.name}")


def _check_layout(root, version):
    try:
        with open(os.path.join(root, "osk", "appinfo.py")) as f:
            found = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M)
    except OSError as e:
        raise UpdateError(f"archive has no osk/appinfo.py: {e}") from e
    if not found or found.group(1) != version:
        raise UpdateError("archive contains a different version than the release")
    for rel in ("osk/main.py", "osk/qml/Main.qml"):
        if not os.path.exists(os.path.join(root, rel)):
            raise UpdateError(f"archive is missing {rel}")


def _smoke_test(root, version, python=None):
    try:
        r = subprocess.run([python or sys.executable, "-m", "osk.main", "--version"], cwd=root,
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise UpdateError(f"the new version would not start: {e}") from e
    if r.returncode != 0 or version not in r.stdout:
        raise UpdateError("the new version failed its start-up check")


def _switch(updates, version):
    tmp = os.path.join(updates, ".current.tmp")
    if os.path.lexists(tmp):
        os.remove(tmp)
    os.symlink(version, tmp)                               # relative, so the folder can be moved
    os.replace(tmp, os.path.join(updates, "current"))


def _prune(updates, keep_version):
    versions = []
    for name in os.listdir(updates):
        try:
            versions.append((parse_version(name), name))
        except UpdateError:
            continue
    versions.sort(reverse=True)
    for _, name in versions[KEEP:]:
        if name != keep_version:
            shutil.rmtree(os.path.join(updates, name), ignore_errors=True)


def install(release, fetch=default_fetch, public_key=PUBLIC_KEY, python=None, smoke=True):
    """Download, verify and activate `release` (from check()). Returns the folder it was installed to."""
    version, urls, names = release["version"], release["urls"], release["names"]
    updates = updates_dir()
    final = os.path.join(updates, version)
    if os.path.isdir(final):
        return final                                       # already downloaded; takes effect on the next start
    os.makedirs(updates, exist_ok=True)
    lock = open(os.path.join(updates, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        raise UpdateError("another update is already running") from e
    staging = os.path.join(updates, f".staging-{version}")
    try:
        sums, sig = fetch(urls["sums"], MAX_SUMS), fetch(urls["sig"], 128)
        if not ed25519.verify(public_key, sums, sig):
            raise UpdateError("the release checksums are not signed by the project's key")
        expected = None
        for line in sums.decode("utf-8", "replace").splitlines():
            digest, _, name = line.partition("  ")
            if name.strip() == names["tar"]:
                expected = digest.strip().lower()
        if not expected or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise UpdateError("the signed checksums do not list the download")
        tar_bytes = fetch(urls["tar"], MAX_TARBALL)
        import hashlib
        if hashlib.sha256(tar_bytes).hexdigest() != expected:
            raise UpdateError("the download does not match its signed checksum")
        shutil.rmtree(staging, ignore_errors=True)
        os.makedirs(staging)
        _unpack(tar_bytes, staging)
        _check_layout(staging, version)
        if smoke:
            _smoke_test(staging, version, python)
        os.replace(staging, final)
        _switch(updates, version)
        _prune(updates, version)
        return final
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        lock.close()


# ---- 3. when to check ----
def _state_path():
    return os.path.join(updates_dir(), "state.json")


def due(now=None):
    try:
        with open(_state_path()) as f:
            return (now or time.time()) - float(json.load(f).get("checked", 0)) >= CHECK_EVERY
    except (OSError, ValueError, TypeError):
        return True


def _remember(result, now=None):
    os.makedirs(updates_dir(), exist_ok=True)
    with open(_state_path(), "w") as f:
        json.dump({"checked": now or time.time(), "result": result}, f)


def last_result():
    try:
        with open(_state_path()) as f:
            return json.load(f).get("result", "")
    except (OSError, ValueError):
        return ""


def run(current=None, fetch=default_fetch, force=False, **kwargs):
    """One complete, silent update attempt. Returns a short status string; never raises."""
    current = current or appinfo.VERSION
    if not force and not due():
        return last_result() or "up to date"
    try:
        release = check(current, fetch, **{k: v for k, v in kwargs.items() if k in ("api", "trusted")})
        if release is None:
            result = "up to date"
        else:
            install(release, fetch, **{k: v for k, v in kwargs.items() if k in ("public_key", "python", "smoke")})
            result = f"{release['version']} downloaded; it will be used the next time the keyboard starts"
    except (UpdateError, dictionaries.DictionaryError, OSError, tarfile.TarError) as e:
        result = f"update skipped: {e}"
    _remember(result)
    return result
