"""A GTK4 window with one text field; writes the field's text to a file so the test can read it."""
import sys

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

out = sys.argv[1]


def activate(app):
    win = Gtk.ApplicationWindow(application=app, title="entry-test", default_width=400, default_height=100)
    entry = Gtk.Entry()
    win.set_child(entry)
    win.present()
    entry.grab_focus()

    def dump():
        with open(out, "w") as f:
            f.write(entry.get_text())
        return True
    GLib.timeout_add(200, dump)


app = Gtk.Application(application_id="test.entry")
app.connect("activate", activate)
app.run([])
