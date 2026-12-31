# test_get_idioms.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""The English GET idioms (field report: GET IN X ran take, not enter).
"get" stays a take synonym, but with a direction word it is movement or
boarding, the classic reading: GET IN/INTO X enters, GET ON X enters (the
take+on particle), GET OUT OF X and GET OFF X-you-are-in exit, a bare GET
IN/OUT/UP/DOWN walks, and GET OFF HAT stays the wearing verb. All of it
lives in the English pack's remap_action/compound (idioms are language);
German and Spanish are untouched."""

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.io import CaptureIO
from actaea.loader import load
from actaea.vm import VM

GAME = (
    'game\n    title "T"\n    start farm\n'
    'room farm\n    name "Farm"\n    desc "A farm."\n'
    '    up loft\n'
    'room loft\n    name "Loft"\n    desc "The loft."\n    down farm\n'
    'thing lamp in farm\n    name "lamp"\n    words lamp\n'
    'thing hat in farm\n    name "hat"\n    words hat\n    wearable\n'
    'thing box of container in farm\n    occupiable\n    name "box"\n    words box\n    open\n'
    'thing cart of supporter in farm\n    occupiable\n    name "cart"\n    words cart\n'
    'thing haystack of container in farm\n    occupiable\n'
    '    name "haystack"\n    words haystack\n    scenery\n    open\n'
    '    on enter self\n        say "PLUNGE."\n'
)

_STORY = None


def _play(cmds):
    global _STORY
    if _STORY is None:
        _STORY = generate(analyze(cosmos.combined_program(parse(GAME))))
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(_STORY), io).run(max_steps=40_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    return io.text


def _reply(cmds):
    text = _play(cmds)
    last = cmds[-1]
    at = text.rindex(">" + last)
    return text[at:].split("\n")[1]


def test_plain_get_is_still_take():
    assert "You take the" in _reply(["get lamp"])


def test_get_in_and_into_are_enter():
    assert "PLUNGE." in _reply(["get in haystack"])
    assert "PLUNGE." in _reply(["get into haystack"])


def test_get_on_is_enter():
    # A supporter: boarding it is the default enter.
    assert "You get on" in _reply(["get on cart"])


def test_get_out_of_and_get_off_are_exit():
    assert "You get out of" in _reply(["get in box", "get out of box"])
    assert "You get off" in _reply(["get on cart", "get off cart"])


def test_bare_get_up_and_down_walk():
    text = _play(["get up"])
    assert "Loft" in text
    text = _play(["get up", "get down"])
    assert text.count("Farm") >= 2


def test_get_off_a_worn_thing_stays_take_off():
    assert "Off it comes." in _reply(["wear hat", "get off hat"])


def test_put_into_splits_the_nouns():
    assert "You put " in _reply(["put lamp into box"])


def test_bare_get_out_while_nested_is_exit():
    # GET OUT / GET UP with no noun, while inside or on something, means
    # getting off it, never a walk (the adopter's crate answered "There's
    # no exit in that direction"). Un-nested, the walk stays a walk (the
    # test above covers it).
    assert "You get out of" in _reply(["get in box", "get out"])
    assert "You get off" in _reply(["get on cart", "get up"])


def test_exit_with_a_noun_respects_it():
    # The author's own `exit noun` grammar (the adopter's recipe): leaving
    # the named thing works, leaving a thing you are not in refuses, and
    # naming an unrelated object while nested does NOT dump you out.
    game = GAME + 'verb "leave"\n    exit noun\n    exit\n'
    from arcturus import cosmos
    from arcturus.codegen import generate
    from arcturus.parser import parse
    from arcturus.sema import analyze
    import shutil
    import subprocess
    if not (shutil.which("dfrotz") or shutil.which("frotz")):
        import pytest
        pytest.skip("no Frotz interpreter on PATH")
    import tempfile, os
    story = os.path.join(tempfile.mkdtemp(), "e.z5")
    open(story, "wb").write(generate(analyze(cosmos.combined_program(parse(game)))))
    frotz = shutil.which("dfrotz") or shutil.which("frotz")
    out = subprocess.run(
        [frotz, "-p", "-w", "80", story],
        input="leave box\nget in box\nleave lamp\nleave box\n",
        capture_output=True, text=True, timeout=15,
    ).stdout
    assert "You aren't in that." in out          # not in it yet; and lamp
    assert out.count("You aren't in that.") == 2
    assert "You get into the box." in out        # get in box
    assert "You get out of the box." in out      # the real leave


def test_drop_lands_where_the_player_is():
    # Charles's report: dropping while in a container or on a supporter
    # left the item in the room. It lands in the enclosure now, and the
    # message says where (the house manner).
    text = _reply(["take lamp", "get in box", "drop lamp"])
    assert "into the box" in text
    text = _play(["take lamp", "get in box", "drop lamp", "get out", "look"])
    assert "box (contains" in text and "lamp" in text
    text = _reply(["take lamp", "get on cart", "drop lamp"])
    assert "onto the cart" in text
