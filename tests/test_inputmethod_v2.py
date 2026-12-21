import socket
import struct
import unittest

from PyQt6.QtCore import QCoreApplication

from osk import inputmethod as v1
from osk import inputmethod_v2 as v2

app = QCoreApplication.instance()


def msg(obj, opcode, payload=b""):
    return struct.pack("<II", obj, ((8 + len(payload)) << 16) | opcode) + payload


def pump():
    for _ in range(10):
        app.processEvents()


def drain(sock):
    sock.setblocking(False)
    try:
        return sock.recv(65536)
    except BlockingIOError:
        return b""


def global_event(registry, name, interface, version=1):
    return msg(registry, 0, struct.pack("<I", name) + v1._string(interface) + struct.pack("<I", version))


class Fake(unittest.TestCase):
    """A pretend wlroots compositor on the other end of a socketpair."""

    def setUp(self):
        self.comp, ours = socket.socketpair()
        self.addCleanup(self.comp.close)
        self.im = v2.InputMethodV2(ours)
        self.addCleanup(self.im.close)
        self.events = []
        self.im.activated.connect(lambda: self.events.append("activated"))
        self.im.deactivated.connect(lambda: self.events.append("deactivated"))
        self.im.contentPurpose.connect(lambda p: self.events.append(("purpose", p)))
        self.im.surroundingText.connect(lambda t: self.events.append(("before", t)))
        self.im.failed.connect(lambda m: self.events.append(("failed", m)))
        pump()
        self.first = drain(self.comp)

    def announce(self, seat=True, manager=True):
        if seat:
            self.comp.sendall(global_event(self.im.registry, 1, "wl_seat", 8))
        if manager:
            self.comp.sendall(global_event(self.im.registry, 2, "zwp_input_method_manager_v2"))
        self.comp.sendall(msg(self.im.callback, 0, struct.pack("<I", 0)))   # sync done
        pump()
        return drain(self.comp)

    def bring_up(self):
        sent = self.announce()
        self.assertIsNotNone(self.im.im)
        return sent

    def field(self, purpose=0, before="", serial_events=1):
        self.comp.sendall(msg(self.im.im, v2.ACTIVATE))
        self.comp.sendall(msg(self.im.im, v2.CONTENT_TYPE, struct.pack("<II", 0, purpose)))
        self.comp.sendall(msg(self.im.im, v2.SURROUNDING_TEXT,
                              v1._string(before) + struct.pack("<II", len(before.encode()), len(before.encode()))))
        self.comp.sendall(msg(self.im.im, v2.DONE))
        pump()


class Startup(Fake):
    def test_asks_for_registry_and_sync(self):
        self.assertIn(struct.pack("<II", 1, (12 << 16) | 1), self.first)       # get_registry
        self.assertIn(struct.pack("<II", 1, (12 << 16) | 0), self.first)       # sync

    def test_binds_seat_and_manager_then_requests_input_method(self):
        sent = self.bring_up()
        self.assertIn(b"wl_seat", sent)
        self.assertIn(b"zwp_input_method_manager_v2", sent)
        self.assertIn(struct.pack("<I", self.im.im), sent[-4:])                 # get_input_method(seat, new id)

    def test_reports_a_compositor_without_input_methods(self):
        self.announce(manager=False)
        self.assertTrue(any(e[0] == "failed" and "support" in e[1] for e in self.events if isinstance(e, tuple)))
        self.assertIsNone(self.im.im)

    def test_unavailable_when_another_input_method_runs(self):
        self.bring_up()
        self.comp.sendall(msg(self.im.im, v2.UNAVAILABLE))
        pump()
        self.assertTrue(any(isinstance(e, tuple) and e[0] == "failed" for e in self.events))


class Fields(Fake):
    def setUp(self):
        super().setUp()
        self.bring_up()

    def test_state_applies_only_on_done(self):
        self.comp.sendall(msg(self.im.im, v2.ACTIVATE))
        pump()
        self.assertEqual(self.events, [])
        self.comp.sendall(msg(self.im.im, v2.DONE))
        pump()
        self.assertEqual(self.events, ["activated"])
        self.assertTrue(self.im.active)

    def test_field_details_are_reported(self):
        self.field(purpose=3, before="héllo wor")
        self.assertEqual(self.events[0], "activated")
        self.assertIn(("purpose", 3), self.events)
        self.assertIn(("before", "héllo wor"), self.events)

    def test_commit_quotes_the_done_count(self):
        self.assertFalse(self.im.commit("x"))                                  # nothing focused yet
        self.field()
        drain(self.comp)
        self.assertTrue(self.im.commit("é😀"))
        sent = drain(self.comp)
        obj, word = struct.unpack_from("<II", sent)
        self.assertEqual((obj, word & 0xFFFF), (self.im.im, v2.COMMIT_STRING))
        self.assertIn("é😀".encode(), sent)
        _, last = struct.unpack_from("<II", sent, len(sent) - 12)
        self.assertEqual(last & 0xFFFF, v2.COMMIT)
        self.assertEqual(struct.unpack_from("<I", sent, len(sent) - 4)[0], 1)   # one done so far
        self.field()                                                            # focus again: serial grows
        import time
        time.sleep(0.06)
        pump()                                                                  # let the settle delay pass
        drain(self.comp)
        self.im.commit("a")
        sent = drain(self.comp)
        self.assertEqual(struct.unpack_from("<I", sent, len(sent) - 4)[0], 2)   # two done events now

    def test_commits_wait_for_the_next_done(self):
        self.field()
        drain(self.comp)
        self.im.commit("a")
        self.im.commit("b")                      # typed before the compositor answered
        self.im.commit("c")
        first = drain(self.comp)
        self.assertIn(b"a\0", first)                  # only "a" was sent so far
        self.assertNotIn(b"b", first[8:])
        self.comp.sendall(msg(self.im.im, v2.DONE) + msg(self.im.im, v2.DONE))   # answered, twice (as Sway does)
        pump()
        self.assertEqual(drain(self.comp), b"")       # still settling: a commit now would carry a stale serial
        import time
        time.sleep(0.06)
        pump()
        second = drain(self.comp)
        self.assertIn(b"bc", second)                  # queued text goes out together, with the new serial
        self.assertEqual(struct.unpack_from("<I", second, len(second) - 4)[0], 3)

    def test_queued_text_is_dropped_when_the_field_goes_away(self):
        self.field()
        drain(self.comp)
        self.im.commit("a")
        self.im.commit("b")
        drain(self.comp)
        self.comp.sendall(msg(self.im.im, v2.DEACTIVATE) + msg(self.im.im, v2.DONE))
        pump()
        self.assertEqual(drain(self.comp), b"")

    def test_deactivate(self):
        self.field()
        self.comp.sendall(msg(self.im.im, v2.DEACTIVATE))
        self.comp.sendall(msg(self.im.im, v2.DONE))
        pump()
        self.assertEqual(self.events.count("deactivated"), 1)
        self.assertFalse(self.im.active)
        self.assertFalse(self.im.commit("x"))

    def test_refocus_without_deactivate_does_not_reactivate(self):
        self.field()
        self.field(before="more")
        self.assertEqual(self.events.count("activated"), 1)
        self.assertIn(("before", "more"), self.events)

    def test_closing_while_focused_deactivates(self):
        self.field()
        self.im.close()
        self.assertIn("deactivated", self.events)

    def test_messages_split_across_reads(self):
        data = msg(self.im.im, v2.ACTIVATE) + msg(self.im.im, v2.DONE)
        self.comp.sendall(data[:7])
        pump()
        self.assertEqual(self.events, [])
        self.comp.sendall(data[7:])
        pump()
        self.assertEqual(self.events, ["activated"])


class Socket(unittest.TestCase):
    def test_socket_path(self):
        import os
        old = {k: os.environ.get(k) for k in ("WAYLAND_DISPLAY", "XDG_RUNTIME_DIR")}
        try:
            os.environ.update(WAYLAND_DISPLAY="wayland-1", XDG_RUNTIME_DIR="/run/user/1000")
            self.assertEqual(v2.socket_path(), "/run/user/1000/wayland-1")
            os.environ["WAYLAND_DISPLAY"] = "/tmp/x"
            self.assertEqual(v2.socket_path(), "/tmp/x")
            del os.environ["WAYLAND_DISPLAY"]
            self.assertIsNone(v2.socket_path())
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


if __name__ == "__main__":
    unittest.main()
