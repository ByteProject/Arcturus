# test_pictures.py
# part of Actaea, the Arcturus project's reference Z-machine interpreter.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""Mode 0 sizes and JPEG, without a window (docs/08 point 2a). The same rules
in the real window: test_gui_mode0.py."""

import io
import struct
import sys
import types

import pytest

from actaea import pictures as p


def test_the_height_limit():
    # Two thirds of a large window.
    assert p.height_limit(1200, 20, 20, 24) == 800
    # A small one: eight lines of text and the status line come first.
    assert p.height_limit(400, 20, 20, 24) == 400 - 20 - 20 - 8 * 24
    # No room beside the text: no picture at all.
    assert p.height_limit(240, 20, 20, 24) == 0


@pytest.mark.parametrize("size, room, want", [
    ((200, 200), (880, 733), (600, 600)),       # whole steps: 3x
    ((640, 480), (880, 733), (640, 480)),       # 1x, not stretched to 880
    ((440, 100), (880, 733), (880, 200)),       # exactly 2x
    ((300, 900), (880, 733), (244, 733)),       # too tall: shrinks whole
    ((4000, 3000), (880, 733), (880, 660)),     # too wide: shrinks whole
    ((5000, 2), (880, 733), (880, 1)),          # never thinner than a pixel
])
def test_the_size_keeps_the_proportions(size, room, want):
    assert p.free_size(*size, *room) == want


def test_no_room_no_picture():
    assert p.free_size(100, 100, 880, 0) is None


def test_tk_alone_never_overshoots():
    for iw, ih in ((200, 200), (640, 480), (4000, 3000), (9000, 100), (3, 5)):
        for room in ((880, 733), (700, 120), (301, 90)):
            w, h = p.free_size(iw, ih, *room)
            zoom, sub = p.tk_ratio(iw, ih, w, h)
            assert iw * zoom // sub <= w and ih * zoom // sub <= h
            assert zoom >= 1 and sub >= 1


def _blorb(pictures, arci=True, cover=None):
    """A Blorb of {number: bytes}."""
    def chunk(tag, body):
        return tag + struct.pack(">I", len(body)) + body + b"\0" * (len(body) & 1)
    front = b""
    if arci:
        front += chunk(b"ARCI", b"\x01\x00")
    if cover is not None:
        front += chunk(b"Fspc", struct.pack(">I", cover))
    at = 12 + 8 + 4 + 12 * len(pictures) + len(front)
    index, body = struct.pack(">I", len(pictures)), b""
    for n, data in pictures.items():
        index += struct.pack(">4sII", b"Pict", n, at + len(body))
        body += chunk(b"JPEG" if p.is_jpeg(data) else b"PNG ", data)
    inner = b"IFRS" + chunk(b"RIdx", index) + front + body
    return b"FORM" + struct.pack(">I", len(inner)) + inner


JPG, PNG = b"\xff\xd8\xff\xe0rest", b"\x89PNG\r\n\x1a\nrest"


def test_which_games_need_pillow(tmp_path):
    f = tmp_path / "g.blorb"

    def asks(**kw):
        f.write_bytes(_blorb(**kw))
        return p.brings_jpeg(None, str(f), False)

    assert asks(pictures={1: PNG, 2: JPG})
    assert not asks(pictures={1: PNG})
    # A cover nobody draws, and a Blorb that promises no pictures in play.
    assert not asks(pictures={1: JPG, 2: PNG}, cover=1)
    assert asks(pictures={1: JPG, 2: JPG}, cover=1)
    assert not asks(pictures={1: JPG}, arci=False)
    # Loose files count only beside a game that uses pictures.
    (tmp_path / "3.jpeg").write_bytes(JPG)
    assert p.brings_jpeg(str(tmp_path), None, True)
    assert not p.brings_jpeg(str(tmp_path), None, False)
    f.write_bytes(b"FORM")
    assert not p.brings_jpeg(None, str(f), True)


def test_a_failed_install_names_the_command(monkeypatch):
    monkeypatch.setattr(sys, "executable", "/opt/py/bin/python3")
    homebrew = "error: externally-managed-environment"
    assert p.by_hand(homebrew, "darwin") == (
        "/opt/py/bin/python3 -m pip install --user --break-system-packages "
        "Pillow")
    assert "apt install python3-pil" in p.by_hand(homebrew, "linux")
    assert "apt install python3-pil" in p.by_hand("No module named pip", "linux")
    assert "ensurepip" in p.by_hand("No module named pip", "win32")
    assert p.by_hand("no network", "win32") == \
        "/opt/py/bin/python3 -m pip install Pillow"
    ran = []

    def refused(cmd, **kw):
        ran.append(cmd)
        return types.SimpleNamespace(stdout="no network", returncode=1)

    ok, cmd = p.install_pillow(refused)
    assert not ok and cmd.endswith("-m pip install Pillow")
    assert ran == [["/opt/py/bin/python3", "-m", "pip", "install", "Pillow"]]


def test_without_pillow_a_jpeg_is_just_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "PIL", None)
    assert p.pillow() is None
    assert p.open_image(JPG) is None


def test_a_jpeg_opens_upright_and_resizes():
    image = pytest.importorskip("PIL.Image")
    exif = image.Exif()
    exif[0x0112] = 6                            # stored sideways by a phone
    buf = io.BytesIO()
    image.new("RGB", (60, 40), (200, 10, 10)).save(buf, "JPEG", exif=exif)
    img = p.open_image(buf.getvalue())
    assert img.size == (40, 60) and img.mode == "RGB"
    assert p.resized(img, 80, 120).size == (80, 120)
    assert p.png_bytes(p.resized(img, 20, 30))[:4] == b"\x89PNG"
    assert p.open_image(b"\xff\xd8\xffbroken") is None
