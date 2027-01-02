# pictures.py
# part of Actaea, the Arcturus project's reference Z-machine interpreter.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""What the window needs to know about pictures before any window exists:
the size of a mode 0 picture (docs/08 point 2a), and everything about JPEG.

Actaea needs nothing but Python. PNG is read by tkinter itself. JPEG is a
valid Blorb picture that tkinter cannot read, so it takes Pillow, which is
used when the machine has it and offered when a game brings JPEG pictures
and it is missing (Stefan's ruling, 2027-01-02). No tkinter is imported
here, so all of it is tested without opening a window."""

import importlib
import io
import os
import re
import subprocess
import sys

from .errors import StoryFormatError
from .loader import blorb_arc_image, blorb_resources

# The height rule of docs/08 point 2a: a picture takes at most two thirds of
# the window, and at least this many lines of text stay below the status line.
TEXT_LINES = 8

_JPEG_FILE = re.compile(r"^\d+\.jpe?g$", re.IGNORECASE)


# -- the size of a mode 0 picture ----------------------------------------------

def height_limit(window_h: int, margins: int, status_h: int,
                 line_h: int) -> int:
    """The tallest a mode 0 picture may be, in pixels. 0 when the window is
    too small to show one beside the text at all."""
    limit = min(window_h * 2 // 3,
                window_h - margins - status_h - TEXT_LINES * line_h)
    return limit if limit >= line_h else 0


def free_size(iw: int, ih: int, max_w: int, max_h: int):
    """(width, height) to show an iw x ih picture at, inside max_w x max_h,
    in its own proportions. A picture that fits grows in whole steps only
    (2x, 3x), so pixel art stays crisp; one that does not fit shrinks to the
    room there is. None when there is no room."""
    if min(iw, ih, max_w, max_h) < 1:
        return None
    k = min(max_w // iw, max_h // ih)
    if k >= 1:
        return iw * k, ih * k
    if max_w * ih <= max_h * iw:                # the width is what binds
        return max_w, max(1, max_w * ih // iw)
    return max(1, max_h * iw // ih), max_h


def tk_ratio(iw: int, ih: int, w: int, h: int):
    """(zoom, subsample) for tkinter's own scaler, which knows whole factors
    only: the largest picture it can make that stays inside w x h. This is
    the path without Pillow."""
    if w >= iw and h >= ih:
        return max(1, min(w // iw, h // ih)), 1
    best = None
    for b in range(1, 9):
        a = min(b * w // iw, b * h // ih)
        if a < 1 or iw * a > 8192:              # keep the zoom's memory sane
            continue
        if best is None or a * best[1] > best[0] * b:
            best = (a, b)
    return best or (1, max(-(-iw // w), -(-ih // h)))


# -- JPEG ------------------------------------------------------------------------

def is_jpeg(data: bytes) -> bool:
    return data[:3] == b"\xff\xd8\xff"


def pillow():
    """Pillow's Image module, or None when this Python does not have it."""
    try:
        from PIL import Image
        return Image
    except ImportError:
        return None


def open_image(data: bytes):
    """The picture as a Pillow image, upright (a phone stores its photographs
    sideways with a note to turn them). None without Pillow, or when the
    bytes are not a picture."""
    image = pillow()
    if image is None:
        return None
    try:
        from PIL import ImageOps
        img = ImageOps.exif_transpose(image.open(io.BytesIO(data)))
        alpha = "A" in img.getbands() or "transparency" in img.info
        return img.convert("RGBA" if alpha else "RGB")
    except Exception:
        return None                 # presentation, never a reason to stop


def resized(img, w: int, h: int):
    """Smooth when shrinking, hard pixels when growing."""
    if img.size == (w, h):
        return img
    image = pillow()
    grow = w > img.size[0]
    return img.resize((w, h), image.NEAREST if grow else image.LANCZOS)


def png_bytes(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


def _frontispiece(data: bytes):
    """The number of the cover picture a Blorb names (Fspc), or None."""
    pos = 12
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos + 4:pos + 8], "big")
        if data[pos:pos + 4] == b"Fspc" and length >= 4:
            return int.from_bytes(data[pos + 8:pos + 12], "big")
        pos += 8 + length + (length & 1)
    return None


def brings_jpeg(images_dir, pack, wants_pictures: bool) -> bool:
    """Does this game come with JPEG pictures it may draw? A Blorb counts only
    when it declares arc_image pictures, and its cover does not count: many
    old games carry a JPEG cover and never draw it. Loose files count only
    beside a story whose header says it uses pictures."""
    if pack:
        try:
            with open(pack, "rb") as fh:
                data = fh.read()
            if blorb_arc_image(data) is None:
                return False
            cover = _frontispiece(data)
            return any(usage == b"Pict" and number != cover
                       and is_jpeg(data[start:start + 3])
                       for (usage, number), (start, _n)
                       in blorb_resources(data).items())
        except (OSError, StoryFormatError, IndexError):
            return False
    if images_dir and wants_pictures:
        try:
            return any(_JPEG_FILE.match(n) for n in os.listdir(images_dir))
        except OSError:
            return False
    return False


# -- getting Pillow ----------------------------------------------------------------

def install_pillow(run=subprocess.run):
    """Ask pip for Pillow. Returns (True, "") when it can be used right away,
    else (False, the command to run by hand)."""
    try:
        done = run([sys.executable, "-m", "pip", "install", "Pillow"],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   stdin=subprocess.DEVNULL, text=True)
        said, ok = done.stdout or "", done.returncode == 0
    except OSError as exc:
        said, ok = str(exc), False
    if ok:
        # A user folder that did not exist when Python started is not on the
        # path yet.
        import site
        user = site.getusersitepackages()
        if os.path.isdir(user):
            site.addsitedir(user)
        importlib.invalidate_caches()
        if pillow() is not None:
            return True, ""
    return False, by_hand(said)


def by_hand(said: str, platform: str = sys.platform) -> str:
    """The command that gets Pillow where pip just failed, going by what pip
    said. Homebrew and the Linux systems guard their Python and refuse a
    plain install."""
    py = f'"{sys.executable}"' if " " in sys.executable else sys.executable
    guarded = "externally-managed" in said or "externally managed" in said
    if platform.startswith("linux") and (guarded or "No module named pip"
                                         in said):
        return ("sudo apt install python3-pil\n"
                "(on Fedora: sudo dnf install python3-pillow)")
    if guarded:
        return f"{py} -m pip install --user --break-system-packages Pillow"
    if "No module named pip" in said:
        return f"{py} -m ensurepip --user\n{py} -m pip install --user Pillow"
    return f"{py} -m pip install Pillow"
