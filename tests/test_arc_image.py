# test_arc_image.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""arc_image (B11), the compiler and degradation half: a room's `arc_image <id>`
property holds a numeric resource id (the author's own number, or a constant
that folds to one), the room describer draws it behind a runtime
pictures-available guard, and the whole path folds away in a game with no
pictures. The id IS the resource slot, so there is no name manifest: an aware
interpreter loads <id>.png. The story stays a conformant z5 file: it runs
unchanged, text-only, on a standard interpreter (dfrotz would HALT if it decoded
the custom opcode, so a clean run proves the guard keeps it unreachable).
Rendering is Actaea's GUI, tested there."""

import os
import shutil
import subprocess

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze

# 0xBE is the extended-opcode marker; 0x80 is draw_image's EXT number (in the
# 128-255 range the Standard reserves for private extensions). The pair is the
# opcode's on-disk signature, so its presence/absence in the story bytes is a
# direct check of the compile-time fold.
DRAW_IMAGE = b"\xbe\x80"

# Ids named by constants (the readable way authors write them): cellar is slot
# 1, forest is slot 2, so the interpreter loads 1.png and 2.png.
IMG = (
    'constant cellar = 1\n'
    'constant forest = 2\n'
    'game\n    title "Img"\n    author "T"\n    start hall\n'
    'room hall\n    name "The Hall"\n    desc "A bare hall."\n'
    '    arc_image cellar\n    north yard\n'
    'room yard\n    name "The Yard"\n    desc "Open sky."\n'
    '    arc_image forest\n    south hall\n'
    'thing coin in hall\n    name "coin"\n    words coin\n'
)

NO_IMG = (
    'game\n    title "Plain"\n    author "T"\n    start hall\n'
    'room hall\n    name "The Hall"\n    desc "A bare hall."\n    north yard\n'
    'room yard\n    name "The Yard"\n    desc "Open sky."\n    south hall\n'
)


def _compile(src):
    return generate(analyze(cosmos.combined_program(parse(src))))


def _frotz():
    return shutil.which("dfrotz") or shutil.which("frotz")


def test_image_id_is_the_authors_number():
    from arcturus import ast
    w = analyze(cosmos.combined_program(parse(IMG)))
    assert w.uses_images is True
    # The slot holds the id the author gave (through a constant), a plain number,
    # not a first-seen-assigned id and not a string address.
    hall = w.objects["hall"].props["arc_image"].values[0]
    yard = w.objects["yard"].props["arc_image"].values[0]
    assert isinstance(hall, ast.Number) and hall.value == 1
    assert isinstance(yard, ast.Number) and yard.value == 2
    assert w.properties["arc_image"].type == "number"


def test_image_id_accepts_a_bare_number():
    src = (
        'game\n    title "N"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "x"\n    arc_image 8\n'
    )
    w = analyze(cosmos.combined_program(parse(src)))
    assert w.objects["hall"].props["arc_image"].values[0].value == 8
    assert w.uses_images is True


def test_a_string_image_is_a_clear_error():
    from arcturus.errors import ArcError
    src = (
        'game\n    title "Bad"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "x"\n    arc_image "cellar"\n'
    )
    with pytest.raises(ArcError, match="picture id"):
        analyze(cosmos.combined_program(parse(src)))


def test_image_id_zero_is_rejected():
    from arcturus.errors import ArcError
    src = (
        'game\n    title "Bad"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "x"\n    arc_image 0\n'
    )
    with pytest.raises(ArcError, match="1 or more"):
        analyze(cosmos.combined_program(parse(src)))


def test_pay_for_use_no_opcode_without_images():
    # A game with no arc_image carries no draw_image opcode at all: the whole
    # picture path folds out (any_images = 0) and DCE drops it.
    assert DRAW_IMAGE not in _compile(NO_IMG)
    # A game that uses arc_image does carry it (behind the guard).
    assert DRAW_IMAGE in _compile(IMG)


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_conformant_z5_plays_text_only_on_frotz(tmp_path):
    story = tmp_path / "img.z5"
    story.write_bytes(_compile(IMG))
    out = subprocess.run(
        [_frotz(), "-p", "-w", "200", str(story)],
        input="look\nnorth\nlook\nsouth\nquit\ny\n",
        capture_output=True, text=True, timeout=15,
    ).stdout
    # It played the rooms and never faulted on the custom opcode (dfrotz would
    # print a fatal/illegal-opcode message and stop).
    assert "The Hall" in out and "The Yard" in out
    for bad in ("fatal", "illegal", "Illegal", "abort", "undefined opcode"):
        assert bad not in out


def test_runs_on_actaea_headless():
    # Actaea's headless front-end reports no picture support, so the guard skips
    # the draw and the story plays as pure text (the console/build-tools path).
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    io = CaptureIO(script=["look", "north", "look", "south", "quit", "y"])
    vm = VM(load(_compile(IMG)), io)
    vm.run(max_steps=2_000_000)
    assert "The Hall" in io.text and "The Yard" in io.text


def _run(io_cls, script):
    from actaea.loader import load
    from actaea.vm import VM
    io = io_cls(script=list(script))
    vm = VM(load(_compile(IMG)), io)
    vm.run(max_steps=2_000_000)
    return vm


def test_picture_requested_only_when_the_interpreter_can_show_it():
    # The whole capability gate, headless: a front-end that advertises picture
    # support (the header bit) makes the room draw its picture into the screen
    # model; one that does not never touches it. Same story, opposite outcome.
    from actaea.io import CaptureIO

    class PicIO(CaptureIO):
        supports_pictures = True

    # With pictures available: ending in the yard, its picture (forest = id 2)
    # is the one on screen; the mode is the game default, 9 (Infocom).
    assert _run(PicIO, ["north", "quit", "y"]).screen.image == (2, 9)
    # Back in the hall, its own picture (cellar = id 1).
    assert _run(PicIO, ["north", "south", "quit", "y"]).screen.image == (1, 9)
    # Without picture support, nothing is ever drawn.
    assert _run(CaptureIO, ["north", "quit", "y"]).screen.image is None


def test_arc_mode_flows_to_the_opcode():
    # The game's arc_mode reaches the interpreter in the draw_image mode operand,
    # so the band is sized from the mode and not the picture. `constant arc_mode
    # = 12` (DAAD) overrides the default 9 (Infocom).
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    class PicIO(CaptureIO):
        supports_pictures = True

    story = load(_compile("constant arc_mode = 12\n" + IMG))
    vm = VM(story, PicIO(script=["quit", "y"]))
    vm.run(max_steps=2_000_000)
    # Started in the hall (cellar = id 1), drawn in DAAD mode 12.
    assert vm.screen.image == (1, 12)


def test_arc_mode_zero_is_the_pictures_own_size():
    # Mode 0 (docs/08 point 2a): no fixed band, a modern interpreter reads the
    # size from the picture. The 0 goes out with the draw, and on an
    # interpreter without pictures the game never draws at all.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    class PicIO(CaptureIO):
        supports_pictures = True

    data = _compile("constant arc_mode = 0\n" + IMG)
    vm = VM(load(data), PicIO(script=["quit", "y"]))
    vm.run(max_steps=2_000_000)
    assert vm.screen.image == (1, 0)
    vm = VM(load(data), CaptureIO(script=["quit", "y"]))
    vm.run(max_steps=2_000_000)
    assert vm.screen.image is None


def test_arc_mode_zero_costs_nothing():
    # Only the number in the opcode differs from a band mode.
    assert len(_compile("constant arc_mode = 0\n" + IMG)) == \
        len(_compile("constant arc_mode = 12\n" + IMG))


def test_arc_mode_must_be_a_valid_mode():
    from arcturus.errors import ArcError
    with pytest.raises(ArcError, match="arc_mode must be 9"):
        analyze(cosmos.combined_program(parse("constant arc_mode = 7\n" + IMG)))


def test_no_resource_sidecar_is_written(tmp_path):
    # The id is the resource slot, so the compiler writes NO manifest or pack
    # beside the story: pictures are delivered separately, as a --images
    # directory of numbered PNGs or a Blorb pack that arcimg builds.
    import sys
    src = tmp_path / "g.storyarc"
    src.write_text(IMG)
    story = tmp_path / "g.z5"
    subprocess.run(
        [sys.executable, "-m", "arcturus.cli", str(src), "-o", str(story)],
        capture_output=True, text=True, check=True,
    )
    assert story.exists()
    assert not (tmp_path / "g.blorb").exists()


def test_interpreter_resolves_dir_then_pack(tmp_path):
    # How a front-end finds the pictures: an explicit --images directory wins;
    # else a sibling .blorb pack; else the story's own directory. (The
    # .arcres zip was retired, 2026-07-31; the Blorb is the one pack.)
    from actaea.__main__ import _resolve_images
    story = str(tmp_path / "g.z5")
    (tmp_path / "g.z5").write_bytes(b"x")
    # No pack, no --images: the story's own directory (the loose debug default).
    d, z = _resolve_images(story, None)
    assert d == os.path.dirname(os.path.abspath(story)) and z is None
    # A sibling .blorb pack is picked up when present.
    (tmp_path / "g.blorb").write_bytes(b"FORM\x00\x00\x00\x04IFRS")
    d, z = _resolve_images(story, None)
    assert d is None and z == os.path.splitext(story)[0] + ".blorb"
    # An explicit --images directory always wins over the pack.
    d, z = _resolve_images(story, "/some/dir")
    assert d == "/some/dir" and z is None


# --- darkness and the live band (arc_image_dark; Stefan's rulings 2026-07-21) --

DARK_GAME = (
    'game\n    title "Dark"\n    author "T"\n    start yard\n'
    'constant arc_mode = 12\n'
    'constant arc_image_dark = 7\n'
    'room yard\n    name "Yard"\n    desc "A yard."\n'
    '    arc_image 1\n    north cellar\n'
    'room cellar\n    name "Cellar"\n    desc "A cellar."\n'
    '    lit false\n    arc_image 2\n    south yard\n'
    'thing lantern in yard\n    name "lantern"\n    words lantern\n    lit\n'
)


def _spy_run(src, script):
    """Compile, run with a picture-capable pipe, and return the draw stream:
    every (id, mode) the game sent, in order. This is the exact traffic an
    interpreter sees, so the tests below assert on the wire, not on internals."""
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    class PicIO(CaptureIO):
        supports_pictures = True

    io = PicIO(script=list(script))
    vm = VM(load(_compile(src)), io)
    calls = []
    orig = vm.screen.set_image

    def spy(i, m):
        calls.append((i, m))
        orig(i, m)

    vm.screen.set_image = spy
    try:
        vm.run(max_steps=20_000_000)
    except IndexError:
        pass
    return calls, vm, io


def test_darkness_with_images_requires_a_dark_picture():
    from arcturus.errors import ArcError
    src = DARK_GAME.replace('constant arc_image_dark = 7\n', '')
    with pytest.raises(ArcError, match="arc_image_dark"):
        analyze(cosmos.combined_program(parse(src)))


def test_runtime_lit_clearing_also_requires_the_dark_picture():
    from arcturus.errors import ArcError
    src = (
        'game\n    title "T"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "x"\n    arc_image 1\n'
        'verb "douse"\n    douse\n'
        'on douse\n    now hall is not lit\n    say "Dark now."\n'
    )
    with pytest.raises(ArcError, match="arc_image_dark"):
        analyze(cosmos.combined_program(parse(src)))


def test_arc_image_dark_zero_is_rejected():
    from arcturus.errors import ArcError
    src = DARK_GAME.replace('arc_image_dark = 7', 'arc_image_dark = 0')
    with pytest.raises(ArcError, match="arc_image_dark"):
        analyze(cosmos.combined_program(parse(src)))


def test_darkness_draws_the_dark_picture_and_light_restores_the_scene():
    # The full walk: boot reset, the yard, the dark cellar showing the DARK
    # picture (not the cellar's own, not the yard's stale one), the yard again,
    # then the cellar WITH the lantern showing its real picture.
    calls, _, _ = _spy_run(
        DARK_GAME, ["north", "south", "take lantern", "north"])
    assert calls == [(0, 12), (1, 12), (7, 12), (1, 12), (2, 12)]


def test_look_never_redraws():
    calls, _, _ = _spy_run(DARK_GAME, ["look", "look", "look"])
    assert calls == [(0, 12), (1, 12)]  # boot reset + one draw, three LOOKs free


def test_a_changed_image_repaints_the_same_turn():
    # Garry's door: the author moves the room's picture and the band follows
    # at the END OF THAT TURN, no LOOK needed. The room declares an initial
    # arc_image (the property write needs the slot to exist).
    src = (
        'game\n    title "Cond"\n    start hall\n'
        'constant closed_img = 1\n'
        'constant open_img = 2\n'
        'room hall\n    name "Hall"\n    desc "A door is here."\n'
        '    arc_image closed_img\n'
        'thing door_thing in hall\n    name "carved door"\n    words door, carved\n'
        '    on open\n'
        '        change hall.arc_image to open_img\n'
        '        say "The door swings wide."\n'
    )
    calls, _, io = _spy_run(src, ["open door"])
    assert calls == [(0, 9), (1, 9), (2, 9)]
    assert "swings wide" in io.text


def test_undo_repaints_the_band_from_truth():
    # The undone turn drew the cellar's dark picture; memory rewinds to the
    # yard but the physical band would keep showing the dark one. The undo
    # path clears and repaints: ... dark (7), then undo -> clear (0) + yard (1).
    calls, _, io = _spy_run(DARK_GAME, ["north", "undo"])
    if "undo" not in io.text.lower():
        pytest.skip("interpreter without undo")
    assert calls == [(0, 12), (1, 12), (7, 12), (0, 12), (1, 12)]


def test_always_lit_game_never_carries_the_dark_branch():
    w = analyze(cosmos.combined_program(parse(IMG)))
    assert w.uses_darkness is False
    dark = analyze(cosmos.combined_program(parse(DARK_GAME)))
    assert dark.uses_darkness is True


def test_restore_brings_back_the_saved_picture(tmp_path):
    # Stefan's question on the door recipe: open the door (picture 4), SAVE,
    # close it again (3), RESTORE. The property is dynamic memory so the open
    # door rides in the save file, and the restore path clears and repaints
    # from the restored state: the band ends on the open-door picture.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    src = (
        'game\n    title "Door"\n    start gatehouse\n'
        'constant door_shut = 3\n'
        'constant door_open = 4\n'
        'room gatehouse\n    name "Gatehouse"\n    desc "A door."\n'
        '    arc_image door_shut\n'
        'thing studded_door in gatehouse\n    name "studded door"\n'
        '    words door, studded\n    fixed\n'
        '    on open\n        change gatehouse.arc_image to door_open\n'
        '        say "The door grinds open."\n'
        '    on close\n        change gatehouse.arc_image to door_shut\n'
        '        say "It thuds shut."\n'
    )
    save_file = str(tmp_path / "door.qzl")

    class PicIO(CaptureIO):
        supports_pictures = True

        def save_path(self, default):
            return save_file

        def restore_path(self, default):
            return save_file

    io = PicIO(script=["open door", "save", "close door", "restore"])
    vm = VM(load(_compile(src)), io)
    calls = []
    orig = vm.screen.set_image

    def spy(i, m):
        calls.append((i, m))
        orig(i, m)

    vm.screen.set_image = spy
    try:
        vm.run(max_steps=20_000_000)
    except IndexError:
        pass
    assert calls == [(0, 9), (3, 9), (4, 9), (3, 9), (0, 9), (4, 9)]
    assert vm.screen.image == (4, 9)


def test_the_demo_walkthrough_draws_the_documented_sequence():
    """The Demo of Rabenstein is the interpreter author's test game: its
    source header documents the expected picture for every step, and this
    test pins that exact draw sequence (traversal, darkness as 21, the
    pictureless lawn clearing to 0, SLEEP repainting the bedchamber in
    place, repeatably) plus the no-reload rule: the LOOK steps in the script must
    add no draws at all."""
    import os
    path = os.path.join(
        os.path.dirname(__file__), "..", "examples", "arc_image",
        "rabenstein.storyarc")
    with open(path, "r", encoding="utf-8") as fh:
        game = fh.read()
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    story = load(generate(analyze(cosmos.combined_program(parse(game)))))

    class PicIO(CaptureIO):
        supports_pictures = True

    io = PicIO(script=[
        "north", "north", "north", "look", "south", "south",
        "take lantern", "light lantern", "north", "north", "look",
        "sleep", "sleep", "sleep", "south"])
    vm = VM(story, io)
    draws = []
    orig = vm.screen.set_image

    def spy(img, mode):
        draws.append(img)
        return orig(img, mode)

    vm.screen.set_image = spy
    try:
        vm.run(max_steps=40_000_000)
    except IndexError:
        pass
    assert draws == [0, 8, 1, 0, 21, 0, 1, 0, 7, 9, 7, 9]
    assert "You have survived the night of Rabenstein" in io.text


def test_the_cloak_demo_draws_mode_9_throughout():
    """The mode 9 twin (Arthur bands, 320x72): Cloak of Darkness dressed for
    arc_image. The plot is the darkness test: the bar's own dark painting is
    the game's arc_image_dark, and hanging the cloak reveals the lit bar on
    the next visit. Every draw must carry mode 9."""
    import os
    path = os.path.join(
        os.path.dirname(__file__), "..", "examples", "arc_image",
        "cloak-of-darkness.storyarc")
    with open(path, "r", encoding="utf-8") as fh:
        game = fh.read()
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    story = load(generate(analyze(cosmos.combined_program(parse(game)))))

    class PicIO(CaptureIO):
        supports_pictures = True

    io = PicIO(script=["south", "north", "west", "hang cloak on hook",
                       "east", "south", "x message"])
    vm = VM(story, io)
    draws = []
    orig = vm.screen.set_image

    def spy(img, mode):
        draws.append((img, mode))
        return orig(img, mode)

    vm.screen.set_image = spy
    try:
        vm.run(max_steps=30_000_000)
    except IndexError:
        pass
    assert draws == [(0, 9), (1, 9), (4, 9), (1, 9), (2, 9), (1, 9), (3, 9)]
    assert "You have won" in io.text


# --- the op-order contract (Stefan's rule: the bar settles AFTER the band) --

def _op_stream(path, script):
    """The traffic an interpreter sees, tagged: IMAGE draws, upper-window
    selections (a bar paint), and full erases, consecutive duplicates
    collapsed. The two invariants (docs/08): every full-screen erase and
    every real image change is immediately followed by a bar paint, so the
    bar always seats itself after the band moves and before text flows."""
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    class PicIO(CaptureIO):
        supports_pictures = True

    io = PicIO(script=list(script))
    vm = VM(load(_compile(open(path).read())), io)
    log = []
    orig_img = vm.screen.set_image
    vm.screen.set_image = lambda i, m: (log.append("IMAGE"), orig_img(i, m))
    orig_sel = vm.screen.select
    vm.screen.select = lambda n: (log.append("BAR") if n == 1 else None,
                                  orig_sel(n))[1]
    orig_er = vm.screen.erase_window
    vm.screen.erase_window = lambda n: (log.append("ERASE"), orig_er(n))
    try:
        vm.run(max_steps=20_000_000)
    except IndexError:
        pass
    out = []
    for tag in log:
        if out and out[-1] == tag:
            continue
        out.append(tag)
    return out


def test_every_erase_and_image_is_followed_by_a_bar_paint():
    import os
    demo_dir = os.path.join(os.path.dirname(__file__), "..", "examples",
                            "arc_image")
    demos = [
        (os.path.join(demo_dir, "rabenstein.storyarc"), ["north", "north"]),
        (os.path.join(demo_dir, "cloak-of-darkness.storyarc"),
         ["west", "east"]),
    ]
    for path, script in demos:
        stream = _op_stream(path, script)
        # The boot latch (the CPC flash fix): the bar first paints at the
        # first prompt, so boot-time erases and the opening image draw are
        # followed by a silent row reserve, not a paint. The seat-after
        # rule binds from the first bar paint on, when there is a bar the
        # player has actually seen.
        live = stream.index("BAR") if "BAR" in stream else len(stream)
        assert live < len(stream), (path, "the bar never painted", stream)
        for i, tag in enumerate(stream[:-1]):
            if i >= live and tag in ("IMAGE", "ERASE"):
                assert stream[i + 1] == "BAR", (path, i, stream)


def test_the_opcode_stands_alone_in_its_own_routine():
    # The custom opcode is never in the same routine as the guard that decides
    # whether to issue it. Interpreters that compile a whole basic block before
    # running any of it (the JIT-style web engines: ZVM, and so Lectrote,
    # Parchment and Borogove) decode every instruction in the block, including
    # the ones the runtime guard would have skipped, and halt on an opcode they
    # do not know. A routine, though, is decoded only when it is actually
    # called, so the opcode lives alone in draw_band, reached only after
    # pictures_available said yes. A text-only interpreter never decodes it.
    story = _compile(IMG)
    sites = [i for i in range(len(story) - 1) if story[i:i + 2] == DRAW_IMAGE]
    assert sites, "the picture game carries no draw_image opcode"
    for site in sites:
        # The byte in front of it is the routine header (the local count), and
        # a z5 routine begins on a 4-byte boundary (the packed-address unit):
        # the opcode is the routine's FIRST instruction, nothing before it.
        assert (site - 1) % 4 == 0, site
        assert story[site - 1] <= 15, (site, story[site - 1])
    # Both call sites share the one leaf routine, so the opcode appears once.
    assert len(sites) == 1


def test_story_requests_pictures_in_flags2_only_when_it_draws():
    # Sijnstra's Balances (2026-10-06): an interpreter whose pictures are
    # loose files beside the story cannot know whether a story has any, and
    # setting Flags 1 bit 1 for every game trips Inform 6.10's clock veneer.
    # The story says it itself: Flags 2 bit 3 (the Standard's "game wants to
    # use pictures") is set exactly when the story uses draw_image.
    assert _compile(IMG)[0x11] & 0x08
    assert not _compile(NO_IMG)[0x11] & 0x08
