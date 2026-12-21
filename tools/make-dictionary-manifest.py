#!/usr/bin/env python3
"""Maintainer tool: pins the downloadable spelling dictionaries to one commit of wooorm/dictionaries.

    tools/make-dictionary-manifest.py [commit]      writes data/dictionaries.json

The app downloads only files whose SHA-256 is listed in that manifest, so a dictionary can never change
under users without a new release of this app. Run it again (with a newer commit) to refresh them.
"""
import concurrent.futures
import hashlib
import json
import os
import sys
import urllib.request

REPO = "wooorm/dictionaries"
API = f"https://api.github.com/repos/{REPO}"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "dictionaries.json")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "kde-plasma4thewin-11-osk-tools"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    commit = sys.argv[1] if len(sys.argv) > 1 else json.loads(get(f"{API}/commits/main"))["sha"]
    base = f"https://raw.githubusercontent.com/{REPO}/{commit}/dictionaries/"
    folders = [e["name"] for e in json.loads(get(f"{API}/contents/dictionaries?ref={commit}")) if e["type"] == "dir"]

    def fetch(item):
        lang, kind = item
        data = get(f"{base}{lang}/index.{kind}")
        return lang, kind, {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}

    langs = {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for lang, kind, info in pool.map(fetch, [(l, k) for l in folders for k in ("aff", "dic")]):
            langs.setdefault(lang, {})[kind] = info
    manifest = {"source": f"https://github.com/{REPO}", "commit": commit, "base": base,
                "note": "Hunspell dictionaries; each language keeps its own upstream licence.",
                "languages": dict(sorted(langs.items()))}
    with open(OUT, "w") as f:
        json.dump(manifest, f, indent=1)
        f.write("\n")
    total = sum(v["size"] for l in langs.values() for v in l.values())
    print(f"{len(langs)} languages, {total / 1e6:.1f} MB in total, commit {commit[:10]} -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()
