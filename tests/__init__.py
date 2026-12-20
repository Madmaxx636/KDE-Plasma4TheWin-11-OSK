"""Tests run against a throwaway HOME so they never touch real settings, caches or learned words."""
import os
import sys
import tempfile

_HOME = tempfile.mkdtemp(prefix="osk-test-home-")
os.environ.update(HOME=_HOME, XDG_CONFIG_HOME=os.path.join(_HOME, ".config"),
                  XDG_CACHE_HOME=os.path.join(_HOME, ".cache"), QT_QPA_PLATFORM="offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:                      # one shared Qt application for every test module (core-only apps have no screen)
    from PyQt6.QtGui import QGuiApplication
    APP = QGuiApplication.instance() or QGuiApplication([])
except ImportError:
    APP = None
