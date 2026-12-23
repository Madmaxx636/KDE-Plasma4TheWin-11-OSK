import json
import os
import tempfile
import unittest

from osk import graphics

INTEL, AMD, NVIDIA = "0x8086", "0x1002", graphics.NVIDIA


class BuiltInGraphics(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        self.vendors = os.path.join(self.root, "egl_vendor.d")
        os.makedirs(self.vendors)
        self.mesa = self.driver("50_mesa.json", "libEGL_mesa.so.0")

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def driver(self, name, library):
        return self.write(os.path.join(self.vendors, name),
                          json.dumps({"file_format_version": "1.0.0", "ICD": {"library_path": library}}))

    def card(self, name, vendor, boot_vga=None):
        device = os.path.join(self.root, "class", "drm", name, "device")
        self.write(os.path.join(device, "vendor"), vendor + "\n")
        if boot_vga is not None:
            self.write(os.path.join(device, "boot_vga"), boot_vga + "\n")

    def surface_book(self, base_attached=True):
        self.driver("10_nvidia.json", "libEGL_nvidia.so.0")
        self.card("card1", INTEL, boot_vga="1")
        os.makedirs(os.path.join(self.root, "class", "drm", "card1-eDP-1", "device"))
        if base_attached:
            self.card("card0", NVIDIA)

    def run_check(self, **environ):
        used = graphics.use_built_in_graphics(environ, sys_root=self.root, vendor_dirs=(self.vendors,),
                                              prime_mode=os.path.join(self.root, "prime-discrete"))
        return used, environ

    def expected(self, **kept):
        return {"__EGL_VENDOR_LIBRARY_FILENAMES": self.mesa,
                **{name: "," for name in graphics.VIDEO_PROBES}, **kept}

    def assert_untouched(self, **environ):
        before = dict(environ)
        self.assertEqual(self.run_check(**environ), (False, before))

    def test_only_mesa_and_no_video_probing_next_to_an_nvidia_chip(self):
        self.surface_book()
        self.assertEqual(self.run_check(), (True, self.expected()))

    def test_also_when_the_base_is_detached_at_start(self):
        self.surface_book(base_attached=False)
        self.assertTrue(self.run_check()[0])

    def test_amd_built_in_graphics(self):
        self.driver("10_nvidia.json", "libEGL_nvidia.so.0")
        self.card("card0", AMD, boot_vga="1")
        self.assertTrue(self.run_check()[0])

    def test_nvidia_driving_the_screen_is_left_alone(self):
        self.driver("10_nvidia.json", "libEGL_nvidia.so.0")
        self.card("card0", NVIDIA, boot_vga="1")
        self.card("card1", INTEL)
        self.assert_untouched()

    def test_without_nvidias_driver_nothing_changes(self):
        self.card("card0", INTEL, boot_vga="1")
        self.assert_untouched()

    def test_unknown_screen_gpu_changes_nothing(self):
        self.driver("10_nvidia.json", "libEGL_nvidia.so.0")
        self.assert_untouched()

    def test_prime_select_nvidia_is_respected(self):
        self.surface_book()
        self.write(os.path.join(self.root, "prime-discrete"), "on\n")
        self.assert_untouched()
        self.write(os.path.join(self.root, "prime-discrete"), "on-demand\n")
        self.assertTrue(self.run_check()[0])

    def test_asking_for_nvidia_is_respected(self):
        self.surface_book()
        for name in graphics.ASKED_FOR_NVIDIA:
            with self.subTest(name):
                self.assert_untouched(**{name: "1"})

    def test_settings_already_made_are_kept(self):
        self.surface_book()
        mine = {"__EGL_VENDOR_LIBRARY_FILENAMES": "/my/driver.json", graphics.VIDEO_PROBES[0]: "vaapi"}
        self.assertEqual(self.run_check(**mine), (True, {**mine, graphics.VIDEO_PROBES[1]: ","}))
        folders = {"__EGL_VENDOR_LIBRARY_DIRS": "/my/drivers"}
        self.assertNotIn("__EGL_VENDOR_LIBRARY_FILENAMES", self.run_check(**folders)[1])

    def test_broken_driver_files_are_skipped(self):
        self.surface_book()
        self.write(os.path.join(self.vendors, "20_broken.json"), "not json")
        self.write(os.path.join(self.vendors, "30_empty.json"), "{}")
        self.assertEqual(self.run_check()[1], self.expected())


if __name__ == "__main__":
    unittest.main()
