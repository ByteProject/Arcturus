# test_free_as_player.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""Free-standing `on <verb> as player` (docs/01 chapter 13; improvmonster's
request, Stefan's ruling 2026-12-30): a rule about what the player does, in
any game, run before the thing acted on, the second noun, the room and the
free rules. In a maniacswap game the current body's own `as player` handlers
come first and `continue` passes to the free ones."""

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.errors import ArcError
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.io import CaptureIO
from actaea.loader import load
from actaea.vm import VM


def _build(src):
    return generate(analyze(cosmos.combined_program(parse(src))))


def _run(src, cmds):
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(_build(src)), io).run(max_steps=20_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    return [part.split(">")[0] for part in io.text.split("\n>")[1:]]


NUDGE = "Try opening the box."
GATE = (
    'game\n    title "T"\n    start hall\n'
    'room hall\n    name "Hall"\n    desc "A hall."\n    north yard\n'
    '    on jump\n        say "ROOM JUMP"\n'
    'room yard\n    name "Yard"\n    desc "Gravel."\n    south hall\n'
    'thing box of container in hall\n    name "box"\n    words box\n    openable\n'
    'thing coin in hall\n    name "coin"\n    words coin\n'
    '    on take\n        say "COIN HANDLER"\n        continue\n'
    '    on after take\n        say "COIN AFTER"\n'
    'verb "dance"\n    dance\n'
    'global lesson = 1\n'
    'on other as player when lesson is 1\n'
    '    if action is open and noun is box\n'
    '        change lesson to 2\n'
    '        continue\n'
    f'    say "{NUDGE}"\n'
    '    change refused to true\n'
)


def test_the_gate_answers_before_everything_else():
    out = _run(GATE, ["take coin", "jump", "north", "wait"])
    for reply in out[:4]:
        assert NUDGE in reply
    joined = "".join(out[:4])
    for silent in ("COIN HANDLER", "COIN AFTER", "ROOM JUMP", "Yard"):
        assert silent not in joined


def test_continue_hands_the_action_on_and_the_gate_ends():
    out = _run(GATE, ["open box", "take coin", "jump"])
    assert "Open." in out[0]
    assert "COIN HANDLER" in out[1] and "COIN AFTER" in out[1]
    assert "ROOM JUMP" in out[2]


def test_a_refused_gate_stops_a_chained_line():
    out = _run(GATE, ["take coin then open box", "take coin"])
    assert "Open." not in out[0]
    assert NUDGE in out[1]


def test_an_unclaimed_verb_still_gets_its_refusal():
    # an unguarded `on other as player` is a gate, never the action's rule:
    # the refusal tail must not fold away because of it
    src = GATE.replace(" when lesson is 1", "").replace(
        "    if action is open", "    if lesson is 2\n        continue\n"
        "    if action is open")
    out = _run(src, ["open box", "dance"])
    assert "You can't do that." in out[1]


def test_specific_verb_pattern_and_after_forms():
    src = GATE.split("global lesson")[0] + (
        'on take coin as player\n    say "FREE TAKE"\n    continue\n'
        'on other as player\n    say "FREE OTHER"\n    continue\n'
        'on after take as player\n    say "FREE AFTER"\n    continue\n'
    )
    out = _run(src, ["take coin", "take box"])
    assert out[0].index("FREE TAKE") < out[0].index("COIN HANDLER")
    assert "FREE OTHER" not in out[0]
    assert out[0].index("FREE AFTER") < out[0].index("COIN AFTER")
    assert "FREE OTHER" in out[1] and "FREE TAKE" not in out[1]


def test_out_of_world_commands_never_reach_it():
    out = _run(GATE, ["score", "take coin"])
    assert NUDGE not in out[0]
    assert NUDGE in out[1]


GRAINS = (
    GATE.replace('    desc "A hall."\n', '    desc "Dust."\n'
                 '    grains\n        examine, take "dust" say "GRAIN DUST."\n')
    + 'on after take as player\n    say "FREE AFTER"\n    continue\n'
)


def test_the_gate_comes_before_a_grain():
    # Stefan's ruling, 2026-12-30: grains have to happen afterwards
    out = _run(GRAINS, ["take dust", "x dust", "again",
                        "take dust then open box", "open box",
                        "take dust", "again", "x dust"])
    for reply in out[:4]:
        assert NUDGE in reply and "GRAIN DUST" not in reply
    assert "Open." not in out[3]
    assert "Open." in out[4]
    for reply in out[5:8]:
        assert "GRAIN DUST." in reply and NUDGE not in reply
        assert "FREE AFTER" not in reply  # a grain turn takes no after pass


def test_noun_is_nothing_on_a_grain_turn_and_the_guard_passes_it_on():
    # the handbook's guard (chapter 13): a property read needs a real noun
    src = GRAINS.split("global lesson")[0] + (
        'thing anvil in hall\n    name "anvil"\n    words anvil\n    heavy\n'
        'on take as player\n'
        '    if noun is nothing\n        continue\n'
        '    if noun is heavy\n        say "${The noun} won\'t budge."\n'
        '        change refused to true\n        stop\n'
        '    continue\n'
    )
    out = _run(src, ["take dust", "take anvil", "take coin"])
    assert "GRAIN DUST." in out[0]
    assert "The anvil won't budge." in out[1]
    assert "COIN HANDLER" in out[2]


BODIES = (
    'summon.maniacswap\n'
    'game\n    title "T"\n    start hall\n    body henrik\n'
    'room hall\n    name "Hall"\n    desc "A hall."\n'
    'thing henrik of character in hall\n    name "Henrik"\n    named\n    words henrik\n'
    '    playable\n'
    '    on take as player\n        say "BODY TAKE"\n        continue\n'
    '    on jump as player\n        say "BODY JUMP"\n'
    # a body named `free` must not collide with the free rules' routine
    'thing free of character in hall\n    name "Maren"\n    named\n    words maren\n'
    '    playable\n'
    '    on wait as player\n        say "MAREN WAIT"\n'
    'thing coin in hall\n    name "coin"\n    words coin\n'
    'on other as player\n    say "FREE OTHER"\n    change refused to true\n'
    'on take as player\n    say "FREE TAKE"\n    continue\n'
)


def test_the_bodys_own_handler_runs_first_then_the_free_rule():
    out = _run(BODIES, ["take coin", "jump", "wait"])
    assert out[0].index("BODY TAKE") < out[0].index("FREE TAKE")
    assert "BODY JUMP" in out[1] and "FREE OTHER" not in out[1]
    assert "FREE OTHER" in out[2]


def test_a_bodys_limits_come_before_a_grain():
    src = BODIES.replace('    desc "A hall."\n', '    desc "Dust."\n'
                         '    grains\n        take, examine "dust" say "GRAIN DUST."\n')
    out = _run(src, ["take dust", "become maren", "take dust"])
    assert (out[0].index("BODY TAKE") < out[0].index("FREE TAKE")
            < out[0].index("GRAIN DUST."))
    assert "BODY TAKE" not in out[2] and "GRAIN DUST." in out[2]


def test_the_free_catch_all_never_swallows_become():
    out = _run(BODIES, ["become maren", "wait", "jump"])
    assert "You are now Maren." in out[0]
    assert "FREE OTHER" not in out[0]
    assert "MAREN WAIT" in out[1]
    assert "FREE OTHER" in out[2]


@pytest.mark.parametrize("event", ["start", "each_turn"])
def test_a_life_cycle_event_is_nothing_the_player_does(event):
    with pytest.raises(ArcError, match="is not one"):
        _build(GATE + f'on {event} as player\n    say "x"\n')
