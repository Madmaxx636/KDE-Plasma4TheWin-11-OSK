"""Offline handwriting recognition: render ink strokes to an image and read it with Tesseract (libtesseract via ctypes)."""
import ctypes

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

PSM_SINGLE_LINE = 7


class Recognizer:
    def __init__(self):
        self.api = None
        try:
            lib = ctypes.CDLL("libtesseract.so.5")
        except OSError:
            return
        lib.TessBaseAPICreate.restype = ctypes.c_void_p
        lib.TessBaseAPIInit3.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        lib.TessBaseAPISetPageSegMode.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.TessBaseAPISetImage.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int,
                                            ctypes.c_int, ctypes.c_int]
        lib.TessBaseAPIGetUTF8Text.argtypes = [ctypes.c_void_p]
        lib.TessBaseAPIGetUTF8Text.restype = ctypes.c_void_p
        lib.TessDeleteText.argtypes = [ctypes.c_void_p]
        api = lib.TessBaseAPICreate()
        if lib.TessBaseAPIInit3(api, None, b"eng") != 0:
            return
        lib.TessBaseAPISetPageSegMode(api, PSM_SINGLE_LINE)
        self.lib, self.api = lib, api

    def close(self):
        if self.api:
            self.lib.TessBaseAPIEnd(ctypes.c_void_p(self.api))
            self.lib.TessBaseAPIDelete(ctypes.c_void_p(self.api))
            self.api = None

    @property
    def available(self):
        return self.api is not None

    @staticmethod
    def render(strokes, target_h=72, pad=24):
        """Draw strokes black-on-white, cropped to the ink and scaled so writing is ~target_h px tall."""
        pts = [p for s in strokes for p in s]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        box = QRectF(min(xs), min(ys), max(max(xs) - min(xs), 1), max(max(ys) - min(ys), 1))
        scale = target_h / max(box.height(), 30)
        w = int(box.width() * scale) + 2 * pad
        h = int(box.height() * scale) + 2 * pad
        img = QImage(w, h, QImage.Format.Format_Grayscale8)
        img.fill(QColor("white"))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("black"), max(3.0, target_h / 14), Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for s in strokes:
            path = QPainterPath()
            pts = [QPointF((x - box.x()) * scale + pad, (y - box.y()) * scale + pad) for x, y in s]
            path.moveTo(pts[0])
            for q in pts[1:] or [pts[0] + QPointF(0.5, 0.5)]:
                path.lineTo(q)
            p.drawPath(path)
        p.end()
        return img

    def read(self, strokes):
        if not self.api or not strokes:
            return ""
        img = self.render(strokes)
        data = bytes(img.constBits().asstring(img.sizeInBytes()))
        self.lib.TessBaseAPISetImage(self.api, data, img.width(), img.height(), 1, img.bytesPerLine())
        ptr = self.lib.TessBaseAPIGetUTF8Text(self.api)
        if not ptr:
            return ""
        text = ctypes.string_at(ptr).decode("utf-8", "replace")
        self.lib.TessDeleteText(ptr)
        return " ".join(text.split())
