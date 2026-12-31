# test_room_is_no_cargo.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""A room the player can name is fixed (EdwardianDuck's report, 2026-12-31):
GET PLATEAU put the plateau in the inventory, and with foresight left the
player standing in nothing. A room gets vocabulary from its own `words`, or
from its name under the pathfinding and debug granules."""

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.io import CaptureIO
from actaea.loader import load
from actaea.vm import VM

STAYS = "The Mountain plateau stays exactly where it is."
GAME = (
    'game\n    title "T"\n    start plateau\n'
    'room plateau\n    name "Mountain plateau"\n    desc "Bare and flat."\n'
    '    north cave\n'
    'room cave\n    name "Cave"\n    desc "Low."\n    south plateau\n'
    'thing flint in plateau\n    name "sharp flint"\n    words flint\n'
)
# something to climb into: only then are the enclosure guards compiled
BOX = ('thing box of container in plateau\n    name "box"\n    words box\n'
       '    openable\n    occupiable\n')
WORDS = GAME.replace("    north cave\n", "    words plateau\n    north cave\n")


def _run(src, cmds):
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(generate(analyze(cosmos.combined_program(parse(src))))),
           io).run(max_steps=20_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    return [part.split(">")[0] for part in io.text.split("\n>")[1:]]


@pytest.mark.parametrize("extra", ["", BOX], ids=["plain", "enterable"])
@pytest.mark.parametrize("src", [
    WORDS,
    "summon.pathfinding\n" + GAME,
    "summon.debug\n" + GAME,
    "summon.foresight\n" + WORDS,
    "summon.pathfinding\nsummon.foresight\n" + GAME,
], ids=["words", "pathfinding", "debug", "foresight", "both"])
def test_the_room_is_never_taken(src, extra):
    out = _run(src + extra, ["get plateau", "i", "take flint", "north", "i"])
    assert STAYS in out[0]
    assert "getting out" not in out[0]
    assert "plateau" not in out[1]
    assert "Cave" in out[3]           # the player still stands on the map
    assert "plateau" not in out[4]


def test_it_can_still_be_examined_and_walked_to():
    out = _run("summon.pathfinding\n" + GAME,
               ["x plateau", "north", "go to plateau"])
    assert "Bare and flat." in out[0]
    assert "Mountain plateau" in out[2]


def test_the_rooms_own_take_handler_words_it():
    src = WORDS.replace("    north cave\n", "    north cave\n    on take\n"
                        '        say "It is a mountain."\n'
                        "        change refused to true\n")
    out = _run(src, ["get plateau", "i"])
    assert "It is a mountain." in out[0] and STAYS not in out[0]


def test_a_room_without_words_is_still_no_noun():
    out = _run(GAME, ["get plateau"])
    assert "doesn't know the word" in out[0]


def test_the_author_may_say_fixed_false():
    src = WORDS.replace("    north cave\n", "    north cave\n    fixed false\n")
    out = _run(src, ["get plateau"])
    assert STAYS not in out[0]
