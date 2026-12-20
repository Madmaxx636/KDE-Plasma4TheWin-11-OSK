import socket
import struct
import unittest

from PyQt6.QtCore import QCoreApplication

from osk import inputmethod as imod

app = QCoreApplication.instance() or QCoreApplication([])


def msg(obj, opcode, payload=b""):
    return struct.pack("<II", obj, ((8 + len(payload)) << 16) | opcode) + payload


def pump(n=10):
    for _ in range(n):
        app.processEvents()


def read_all(sock):
    sock.setblocking(False)
    try:
        return sock.recv(65536)
    except BlockingIOError:
        return b""


class Protocol(unittest.TestCase):
    def setUp(self):
        self.compositor, ours = socket.socketpair()
        self.addCleanup(self.compositor.close)
        self.im = imod.InputMethod(ours.detach())
        self.addCleanup(self.im.sock.close)
        self.events = []
        self.im.activated.connect(lambda: self.events.append("activated"))
        self.im.deactivated.connect(lambda: self.events.append("deactivated"))
        self.im.contentPurpose.connect(lambda p: self.events.append(("purpose", p)))
        self.im.surroundingText.connect(lambda t: self.events.append(("before", t)))
        pump()
        read_all(self.compositor)        # get_registry request
        # announce the input method global (name 7) and let it bind
        self.compositor.sendall(msg(self.im.registry, 0, struct.pack("<I", 7) + imod._string("zwp_input_method_v1")
                                    + struct.pack("<I", 1)))
        pump()
        self.bind = read_all(self.compositor)

    def test_binds_only_the_input_method_global(self):
        self.assertIn(b"zwp_input_method_v1", self.bind)
        self.assertIsNotNone(self.im.im)

    def test_ignores_other_globals(self):
        c, o = socket.socketpair()
        other = imod.InputMethod(o.detach())
        pump()
        read_all(c)
        c.sendall(msg(other.registry, 0, struct.pack("<I", 3) + imod._string("wl_compositor") + struct.pack("<I", 6)))
        pump()
        self.assertIsNone(other.im)
        self.assertEqual(read_all(c), b"")

    def test_activate_commit_deactivate(self):
        self.assertFalse(self.im.commit("x"))                     # no field yet
        ctx = 50
        self.compositor.sendall(msg(self.im.im, 0, struct.pack("<I", ctx)))
        self.compositor.sendall(msg(ctx, 2, struct.pack("<II", 0, 3)))      # content_type: number purpose
        self.compositor.sendall(msg(ctx, 4, struct.pack("<I", 9)))          # commit_state serial 9
        pump()
        self.assertEqual(self.events[0], "activated")
        self.assertIn(("purpose", 3), self.events)
        self.assertTrue(self.im.active)
        read_all(self.compositor)
        self.assertTrue(self.im.commit("é😀"))
        sent = read_all(self.compositor)
        obj, word = struct.unpack_from("<II", sent)
        self.assertEqual((obj, word & 0xFFFF), (ctx, 1))                    # commit_string
        self.assertEqual(struct.unpack_from("<I", sent, 8)[0], 9)           # carries the serial
        self.assertIn("é😀".encode(), sent)
        self.compositor.sendall(msg(self.im.im, 1, struct.pack("<I", ctx)))
        pump()
        self.assertIn("deactivated", self.events)
        self.assertFalse(self.im.active)
        self.assertFalse(self.im.commit("x"))

    def test_surrounding_text_uses_byte_cursor(self):
        ctx = 51
        self.compositor.sendall(msg(self.im.im, 0, struct.pack("<I", ctx)))
        text = "héllo wor"
        self.compositor.sendall(msg(ctx, 0, imod._string(text) + struct.pack("<II", len(text.encode()), len(text.encode()))))
        pump()
        self.assertIn(("before", text), self.events)

    def test_split_messages_are_reassembled(self):
        ctx = 52
        data = msg(self.im.im, 0, struct.pack("<I", ctx))
        self.compositor.sendall(data[:5])
        pump()
        self.assertNotIn("activated", self.events)
        self.compositor.sendall(data[5:])
        pump()
        self.assertIn("activated", self.events)


class Socket(unittest.TestCase):
    def test_take_socket_fd(self):
        import os
        os.environ.pop("WAYLAND_SOCKET", None)
        self.assertIsNone(imod.take_socket_fd())
        os.environ["WAYLAND_SOCKET"] = "oops"
        self.assertIsNone(imod.take_socket_fd())
        self.assertNotIn("WAYLAND_SOCKET", os.environ)


if __name__ == "__main__":
    unittest.main()
