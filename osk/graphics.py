"""Keep the keyboard on the built-in graphics of a laptop that also has an NVIDIA chip.

Starting an OpenGL program loads NVIDIA's library next to Mesa's, and NVIDIA's opens the NVIDIA GPU
even if nothing is ever drawn on it. The library that plays the key clicks also looks for video
hardware, NVIDIA's included. The keyboard runs all session, so anything it opens stays open all
session, and on a Surface Book a GPU pulled away with the base while a program has it open stays
missing until a restart.
"""
import glob
import json
import os
import re

NVIDIA = "0x10de"
VENDOR_DIRS = ("/etc/glvnd/egl_vendor.d", "/usr/share/glvnd/egl_vendor.d")
PRIME_MODE = "/etc/prime-discrete"      # Ubuntu's prime-select: "on" means everything runs on NVIDIA
ASKED_FOR_NVIDIA = ("OSK_ALLOW_NVIDIA", "__NV_PRIME_RENDER_OFFLOAD")
EGL_CHOICE = ("__EGL_VENDOR_LIBRARY_FILENAMES", "__EGL_VENDOR_LIBRARY_DIRS")
VIDEO_PROBES = ("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", "QT_FFMPEG_ENCODING_HW_DEVICE_TYPES")


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def _screen_gpu(sys_root):
    """PCI vendor of the GPU that drives the built-in screen, or "" if it can't be told."""
    for card in glob.glob(os.path.join(sys_root, "class", "drm", "card*")):
        if (re.fullmatch(r"card\d+", os.path.basename(card))      # not card1-eDP-1 and friends
                and _read(os.path.join(card, "device", "boot_vga")) == "1"):
            return _read(os.path.join(card, "device", "vendor"))
    return ""


def _egl_drivers(folders):
    """(JSON file, library it names) for each installed EGL driver."""
    for folder in folders:
        for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
            try:
                with open(path) as f:
                    yield path, str(json.load(f)["ICD"]["library_path"])
            except (OSError, ValueError, KeyError, TypeError):
                continue


def use_built_in_graphics(environ=os.environ, sys_root="/sys", vendor_dirs=VENDOR_DIRS,
                          prime_mode=PRIME_MODE):
    """Call before Qt starts, to keep it off the NVIDIA chip. Returns True if that was arranged.

    Only where it is clearly safe: NVIDIA's driver is installed, another GPU drives the screen and
    nobody has asked for NVIDIA. The chip itself need not be there, so a keyboard started while the
    base is detached stays off it when the base comes back."""
    if any(environ.get(name) for name in ASKED_FOR_NVIDIA) or _read(prime_mode) == "on":
        return False
    if _screen_gpu(sys_root) in ("", NVIDIA):
        return False
    drivers = list(_egl_drivers(vendor_dirs))
    mesa = [path for path, library in drivers if "mesa" in library]
    if not mesa or not any("nvidia" in library for _path, library in drivers):
        return False
    if not any(environ.get(name) for name in EGL_CHOICE):
        environ["__EGL_VENDOR_LIBRARY_FILENAMES"] = ":".join(mesa)
    for name in VIDEO_PROBES:
        environ.setdefault(name, ",")          # Qt's way of writing "no video hardware"
    return True
