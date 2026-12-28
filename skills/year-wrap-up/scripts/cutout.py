"""Cut a person or animal out of a clip with the free tool built into macOS. Nothing is uploaded."""
import sys

import numpy as np
from PIL import Image


def available():
    if sys.platform != "darwin":
        return False
    try:
        import Quartz, Vision  # noqa: F401
        return True
    except ImportError:
        return False


def _nsdata(im):
    import io
    from Foundation import NSData
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return NSData.dataWithBytes_length_(b.getvalue(), len(b.getvalue()))


def _pixels(buf):
    import Quartz
    Quartz.CVPixelBufferLockBaseAddress(buf, 1)
    w, h, row = Quartz.CVPixelBufferGetWidth(buf), Quartz.CVPixelBufferGetHeight(buf), Quartz.CVPixelBufferGetBytesPerRow(buf)
    raw = np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(buf).as_buffer(row * h), np.uint8)[:row * h].copy()
    Quartz.CVPixelBufferUnlockBaseAddress(buf, 1)
    if row >= 4 * w:
        return raw.view(np.float32).reshape(h, row // 4)[:, :w]
    return raw.reshape(h, row)[:, :w].astype(np.float32) / 255


def mask(frame, person=True):
    """0-1 mask of the main subject. person=False also finds animals and objects."""
    import objc
    import Vision
    im = Image.fromarray(frame)
    with objc.autorelease_pool():
        h = Vision.VNImageRequestHandler.alloc().initWithData_options_(_nsdata(im), None)
        if person:
            r = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
            r.setQualityLevel_(0)
            r.setOutputPixelFormat_(1278226488)
            ok, _ = h.performRequests_error_([r], None)
            if not ok or not r.results():
                return np.zeros(frame.shape[:2], np.float32)
            m = _pixels(r.results()[0].pixelBuffer())
        else:
            r = Vision.VNGenerateForegroundInstanceMaskRequest.alloc().initWithCompletionHandler_(None)
            ok, _ = h.performRequests_error_([r], None)
            if not ok or not r.results():
                return np.zeros(frame.shape[:2], np.float32)
            o = r.results()[0]
            buf, _ = o.generateScaledMaskForImageForInstances_fromRequestHandler_error_(o.allInstances(), h, None)
            m = _pixels(buf)
    if m.shape != frame.shape[:2]:
        m = np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).resize(im.size, Image.BICUBIC)).astype(np.float32) / 255
    return np.clip(m, 0, 1)


def faces(im):
    """Face boxes in a photo as (centre x, centre y, height), all 0-1. Finds faces, never who they are."""
    if not available():
        return []
    import objc
    import Vision
    small = im.copy()
    small.thumbnail((1200, 1200))
    with objc.autorelease_pool():
        r = Vision.VNDetectFaceRectanglesRequest.alloc().initWithCompletionHandler_(None)
        h = Vision.VNImageRequestHandler.alloc().initWithData_options_(_nsdata(small), None)
        h.performRequests_error_([r], None)
        out = []
        for f in r.results() or []:
            b = f.boundingBox()
            out.append((b.origin.x + b.size.width / 2, 1 - b.origin.y - b.size.height / 2, b.size.height))
    return [f for f in out if f[2] > 0.03]
