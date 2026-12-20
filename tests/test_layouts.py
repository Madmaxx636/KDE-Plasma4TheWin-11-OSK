import json
import os
import shutil
import subprocess
import unittest

QML = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "osk", "qml")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class Layouts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        script = ("const fs=require('fs');"
                  "const src=n=>fs.readFileSync(n,'utf8').replace('.pragma library','');"
                  "eval(src('layouts.js')+';globalThis.L={touch,symbols,full,small,smallSymbols,split,gamepad,gamepadSymbols}');"
                  "eval(src('themes.js')+';globalThis.T=list');"
                  "console.log(JSON.stringify({L,T}))")
        out = subprocess.run(["node", "-e", script], cwd=QML, capture_output=True, text=True, check=True).stdout
        cls.data = json.loads(out)

    def test_rows_fill_their_width(self):
        for name, layout in self.data["L"].items():
            for i, row in enumerate(layout["rows"]):
                width = sum(0 if k.get("spacer") else k.get("gap", k.get("w", 1)) for k in row)
                self.assertAlmostEqual(width, layout["units"], msg=f"{name} row {i}")

    def test_every_key_does_something(self):
        for name, layout in self.data["L"].items():
            for row in layout["rows"]:
                for k in row:
                    if k.get("spacer") or "gap" in k:
                        continue
                    self.assertTrue(any(f in k for f in ("c", "k", "mod", "cmd")), (name, k))

    def test_themes_are_complete(self):
        need = {"id", "name", "bg", "key", "fnKey", "text", "hint", "accent", "accentText", "pressed", "keyBorder"}
        ids = [t["id"] for t in self.data["T"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 12)
        for t in self.data["T"]:
            self.assertFalse(need - set(t), t["id"])


if __name__ == "__main__":
    unittest.main()
