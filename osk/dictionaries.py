"""Downloadable spelling dictionaries.

Hunspell dictionaries for 90+ languages are fetched on demand, silently, from the pinned commit of
wooorm/dictionaries listed in data/dictionaries.json. A file is only kept if its size and SHA-256 match
the manifest, so what lands on disk is exactly what was reviewed when the manifest was made.

Dictionaries the system already provides (/usr/share/hunspell) are preferred and never downloaded.
"""
import hashlib
import json
import os
import urllib.request

from . import appinfo

SYSTEM_DIRS = ("/usr/share/hunspell", "/usr/share/myspell", "/usr/local/share/hunspell")
HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 30


class DictionaryError(Exception):
    pass


def manifest_path():
    for rel in ("dictionaries.json", os.path.join("data", "dictionaries.json")):
        path = os.path.join(os.path.dirname(HERE), rel)
        if os.path.exists(path):
            return path
    return None


def load_manifest(path=None):
    try:
        with open(path or manifest_path()) as f:
            return json.load(f)
    except (OSError, TypeError, ValueError):
        return {"base": "", "languages": {}}


def store_dir():
    return os.path.join(appinfo.DATA_DIR, "dictionaries")


def candidates(locale_name):
    """Manifest folder names to try for a locale like 'pt_BR' or 'de_AT.UTF-8': most specific first."""
    base = (locale_name or "").split(".")[0].split("@")[0].replace("_", "-")
    if not base:
        return []
    out = [base]
    if "-" in base:
        out.append(base.split("-")[0])
    return out


def pick(locale_name, manifest=None):
    """The manifest language that best matches a locale, or None."""
    langs = (manifest or load_manifest())["languages"]
    for name in candidates(locale_name):
        if name in langs:
            return name
        for key in langs:                               # "en-US" -> "en" is handled above; "sr" -> "sr-Latn" is not wanted
            if key.lower() == name.lower():
                return key
    return None


def system_dictionary(locale_name):
    """(aff, dic) paths of a dictionary the distribution already installed, or None."""
    for name in candidates(locale_name):
        for variant in (name.replace("-", "_"), name):
            for d in SYSTEM_DIRS:
                aff, dic = os.path.join(d, variant + ".aff"), os.path.join(d, variant + ".dic")
                if os.path.exists(aff) and os.path.exists(dic):
                    return aff, dic
    return None


def downloaded_paths(lang):
    d = os.path.join(store_dir(), lang)
    return os.path.join(d, "index.aff"), os.path.join(d, "index.dic")


def is_downloaded(lang):
    return all(os.path.exists(p) for p in downloaded_paths(lang))


def find(locale_name, manifest=None):
    """(aff, dic, source) for a locale: 'system' or 'downloaded'; None if neither is available."""
    sysd = system_dictionary(locale_name)
    if sysd:
        return sysd[0], sysd[1], "system"
    lang = pick(locale_name, manifest)
    if lang and is_downloaded(lang):
        aff, dic = downloaded_paths(lang)
        return aff, dic, "downloaded"
    return None


def default_fetch(url, limit):
    """Read at most `limit` bytes from an https (or file) URL; raises DictionaryError otherwise."""
    if not url.startswith(("https://", "file://")):
        raise DictionaryError(f"refusing to fetch {url}")
    req = urllib.request.Request(url, headers={"User-Agent": f"{appinfo.PKG}/{appinfo.VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = r.read(limit + 1)
    except (OSError, ValueError) as e:
        raise DictionaryError(str(e)) from e
    if len(data) > limit:
        raise DictionaryError("download is larger than the manifest says")
    return data


def download(lang, manifest=None, fetch=default_fetch):
    """Download and verify both files of `lang`, then move them into place (all or nothing)."""
    manifest = manifest or load_manifest()
    entry = manifest["languages"].get(lang)
    if not entry or not manifest.get("base"):
        raise DictionaryError(f"no dictionary for {lang}")
    target = os.path.join(store_dir(), lang)
    staging = target + ".part"
    os.makedirs(staging, exist_ok=True)
    try:
        for kind in ("aff", "dic"):
            info = entry[kind]
            data = fetch(f"{manifest['base']}{lang}/index.{kind}", info["size"])
            if len(data) != info["size"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
                raise DictionaryError(f"{lang}/index.{kind} does not match the manifest")
            with open(os.path.join(staging, f"index.{kind}"), "wb") as f:
                f.write(data)
        os.makedirs(store_dir(), exist_ok=True)
        old = target + ".old"
        if os.path.exists(target):
            os.replace(target, old)
        os.replace(staging, target)
        _rmtree(old)
    finally:
        _rmtree(staging)


def remove(lang):
    _rmtree(os.path.join(store_dir(), lang))


def _rmtree(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)
