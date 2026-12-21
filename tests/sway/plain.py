"""A GTK4 window with no text field, to take focus away from the one in gtk_entry.py."""
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402


def activate(app):
    win = Gtk.ApplicationWindow(application=app, title="plain")
    win.set_child(Gtk.Label(label="no text field here"))
    win.present()


app = Gtk.Application(application_id="test.plain")
app.connect("activate", activate)
app.run([])
