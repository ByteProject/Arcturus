# test_gui_mode0.py
# part of Actaea, the Arcturus project's reference Z-machine interpreter.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""Mode 0 pictures in the real window (docs/08 point 2a): a game walked
through rooms whose pictures all differ in size and shape, PNG and JPEG,
with Pillow and without it. It opens real windows, so it runs only when
asked for:

    ACTAEA_WINDOW_TESTS=1 pytest tests/actaea/unit/test_gui_mode0.py

Each case is a process of its own (one Tk root per process, see test_gui).
The rules themselves are tested without a window in test_pictures.py."""

import json
import os
import subprocess
import sys

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("ACTAEA_WINDOW_TESTS"),
    reason="opens windows; set ACTAEA_WINDOW_TESTS=1")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

# room: picture id, file name, size. Room 5 has no picture; 6 names one that
# does not exist.
ART = {1: ("1.png", 640, 400), 2: ("2.png", 200, 200),
       3: ("3.jpg", 300, 900), 4: ("4.jpg", 2000, 1500)}

CHILD = r'''
import json, os, sys
art, shape, pillow, answer = sys.argv[1:5]
if pillow == "no":
    sys.modules["PIL"] = None
from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.loader import load
from actaea import pictures
from actaea.gui.app import ActaeaApp
rooms = ["a", "b", "c", "d", "e", "f"]
src = ("constant arc_mode = 0\nsummon.statusline\n"
       'game\n    title "Shapes"\n    start ra\n')
for i, r in enumerate(rooms):
    src += ('room r%s\n    name "Room %s"\n    desc "A room."\n' % (r, r))
    if r != "e":
        src += "    arc_image %d\n" % {"f": 77}.get(r, i + 1)
    src += "    east r%s\n" % rooms[(i + 1) % 6]
app = ActaeaApp(load(generate(analyze(cosmos.combined_program(parse(src))))),
                "shapes", images_dir=art, story_path="/tmp/shapes.z5")
if shape == "classic":
    app._aspect_var.set("classic"); app._apply_geometry()
pictures.install_pillow = lambda: (False, "the command")
seen, asked, shrunk, turns = [], [], [], ["east"] * 13

def dialog(w, out):
    for c in w.winfo_children():
        if c.winfo_class() == "Button":
            out[c.cget("text")] = c
        dialog(c, out)
    return out

def pump():
    win = getattr(app, "_pillow_dialog", None)
    if win is not None and win.winfo_exists():
        b = dialog(win, {})
        text = " ".join(c.cget("text") for c in win.winfo_children()
                        if c.winfo_class() == "Label")
        if answer == "install" and not asked:
            asked.append(text); b["Install Pillow"].invoke()
        elif answer == "install" and "could not" not in text:
            pass
        else:
            asked.append(text); b["Play without these pictures"].invoke()
    elif app._reading_key:
        app._key_code = 32; app._key.set(" ")
    elif app._reading_line:
        app.root.update_idletasks()
        if len(turns) == 1 and not shrunk:  # the last stop: a small window
            shrunk.append(1)
            app.root.geometry("%dx%d" % (app.root.winfo_width(), 380))
            app.root.after(300, pump)       # once it has settled
            return
        photo = None
        img = app.vm.screen.image
        if img:
            photo = app._scaled_cache.get((img[0], "free"), (0, None))[1]
        seen.append(dict(
            id=img[0] if img else 0, window=app.root.winfo_height(),
            band=app._band_h, rows=app._text_rows, line=app.line_h,
            cell=app.cell_h, width=app._band_width(),
            size=[photo.width(), photo.height()] if photo else None,
            prompt=app.text.bbox("end-1c") is not None))
        if not turns:
            app._on_close(); return
        app.text.insert("end-1c", turns.pop(0)); app._on_return(None)
    app.root.after(25, pump)

app.root.after(200, pump)
app.root.after(25000, app._on_close)
app.run()
print(json.dumps(dict(seen=seen, asked=asked)))
'''


def _walk(tmp_path, shape="modern", pillow="yes", answer="skip"):
    image = pytest.importorskip("PIL.Image")
    art = tmp_path / "art"
    art.mkdir()
    for name, w, h in ART.values():
        image.new("RGB", (w, h), (40, 90, 160)).save(str(art / name))
    env = dict(os.environ, XDG_CONFIG_HOME=str(tmp_path), PYTHONPATH=ROOT)
    got = subprocess.run(
        [sys.executable, "-c", CHILD, str(art), shape, pillow, answer],
        capture_output=True, text=True, env=env, timeout=50, cwd=ROOT)
    if "TclError" in got.stderr and "display" in got.stderr:
        pytest.skip("no display for tkinter")
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout.strip().splitlines()[-1])


def _check(seen, readable):
    assert len(seen) == 14
    assert seen[12]["window"] == seen[13]["window"] == 380
    full = seen[:12]
    assert len({s["window"] for s in full}) == 1, "the window crept"
    for s in seen:
        assert s["prompt"], s
        if s["id"] not in readable:
            assert s["size"] is None and s["band"] == 0, s
            continue
        assert s["rows"] >= 8, s
        if s["size"] is None:
            assert s["band"] == 0, s
            continue
        w, h = s["size"]
        iw, ih = ART[s["id"]][1:]
        assert w <= s["width"] and h <= s["window"] * 2 // 3, s
        assert abs(w / h - iw / ih) < 0.03, s
        assert h <= s["band"] < h + s["line"], s


@pytest.mark.parametrize("shape", ["modern", "classic"])
def test_pictures_of_every_shape(tmp_path, shape):
    got = _walk(tmp_path, shape)
    assert got["asked"] == []
    _check(got["seen"], {1, 2, 3, 4})
    small = got["seen"][1]["size"]
    assert small[0] % 200 == 0 and small[0] >= 400      # whole steps


@pytest.mark.parametrize("answer", ["skip", "install"])
def test_without_pillow_the_game_plays_and_says_so(tmp_path, answer):
    got = _walk(tmp_path, pillow="no", answer=answer)
    assert "This game has JPEG pictures" in got["asked"][0]
    assert len(got["asked"]) == (2 if answer == "install" else 1)
    _check(got["seen"], {1, 2})                          # the PNGs still show
