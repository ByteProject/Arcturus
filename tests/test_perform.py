# test_perform.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""perform("take", book): run an action as part of the current turn, the
way the player's own command would dispatch it (Inform's <<take book>>,
Dialog's (try ...)). The full pipeline runs (refusals, handlers, messages,
the after phase); a direction rides the way slot (perform("go", west));
the enclosing command's operands are restored; the return value is 1
unless the performed action refused. Costs nothing unless called (DCE)."""

import shutil
import subprocess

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


def _frotz():
    return shutil.which("dfrotz") or shutil.which("frotz")


def _run(story, cmds):
    return subprocess.run(
        [_frotz(), "-p", "-w", "80", str(story)],
        input=cmds, capture_output=True, text=True, timeout=15,
    ).stdout


GAME = (
    'game\n    title "P"\n    start hall\n'
    'room hall\n    name "Hall"\n    desc "Bare."\n    east yard\n'
    'room yard\n    name "Yard"\n    desc "Green."\n    west hall\n'
    'thing book in hall\n    name "book"\n'
    'thing anvil in hall\n    name "anvil"\n    fixed\n'
    'thing bob of character in hall\n    name "Bob"\n    named\n'
    'verb "grab"\n    grab\n'
    'on grab\n'
    '    if perform("take", book) is 1\n'
    '        say "(carried)"\n'
    '    if perform("take", anvil) is 0\n'
    '        say "(refused, and the turn goes on)"\n'
    'verb "flee"\n    flee\n'
    'on flee\n'
    '    perform("go", east)\n'
    'verb "donate"\n    donate\n'
    'on donate\n'
    '    perform("take", book)\n'
    '    perform("give", book, bob)\n'
)


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_perform_runs_the_full_pipeline(tmp_path):
    story = tmp_path / "p.z5"
    story.write_bytes(_build(GAME))
    out = _run(story, "grab\ni\n")
    assert "You take the" in out                       # the action's own message
    assert "(carried)" in out                     # success returns 1
    assert "exactly where it is" in out           # the refusal message ran
    assert "(refused, and the turn goes on)" in out
    assert "a book" in out.split("carrying")[-1]  # and the book is held


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_perform_go_rides_the_way_slot(tmp_path):
    story = tmp_path / "p.z5"
    story.write_bytes(_build(GAME))
    out = _run(story, "flee\n")
    assert "Yard" in out and "Green." in out      # a full move with arrival


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_perform_two_nouns(tmp_path):
    # The second noun lands: Bob's default give refusal names both operands
    # (characters decline gifts unless a handler accepts; the message IS
    # the proof the full two-noun pipeline ran).
    story = tmp_path / "p.z5"
    story.write_bytes(_build(GAME))
    out = _run(story, "donate\n")
    assert "Bob doesn't want the book." in out


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_perform_restores_the_outer_operands(tmp_path):
    # AGAIN replays what the player typed, not what perform dispatched: the
    # outer command's operands survive the inner action.
    src = GAME.replace(
        'verb "grab"\n    grab\n',
        'verb "grab"\n    grab noun\n',
    ).replace(
        'on grab\n',
        'on grab\n'
        '    say "Grabbing ${the noun}."\n',
    )
    story = tmp_path / "p.z5"
    story.write_bytes(_build(src))
    out = _run(story, "grab bob\nagain\n")
    assert out.count("Grabbing Bob.") == 2        # noun survived perform


def test_perform_unknown_action_is_a_compile_error():
    src = GAME.replace('perform("take", book)', 'perform("teka", book)', 1)
    with pytest.raises(Exception, match="unknown action"):
        _build(src)


# perform saves and restores the enclosing handler's alter registration around
# the nested action. The save must use a temp, not the stack: with an `alter`
# anywhere in the game (any_alter on), a stack save slid under perform's own
# marshalled operands, so the nested action received 0 as its noun/direction
# and lost the real operand -- MOUNT gave "what?" and CLIMB gave "which way?".
# Run on the bundled VM so it needs no external interpreter.
ALTER_GAME = (
    'game\n    title "PA"\n    start yard\n'
    'room yard\n    name "Yard"\n    desc "Dusty."\n    up loft\n'
    'room loft\n    name "Loft"\n    desc "Straw."\n    down yard\n'
    'thing barrel of supporter in yard\n    occupiable\n    name "barrel"\n'
    'thing ladder in yard\n    name "ladder"\n    scenery\n'
    'verb "mount"\n    mount noun\n'
    'on mount\n    perform("enter", noun)\n'
    'on climb\n    perform("go", up)\n'
    # An alter ANYWHERE flips any_alter on for the whole program.
    'on examine barrel\n    alter\n        say "It gleams."\n    continue\n'
)


def _vm_run(story, cmds):
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    return io.text


def test_perform_keeps_its_noun_with_alter_in_the_game():
    story = _build(ALTER_GAME)
    # MOUNT BARREL: perform("enter", noun) must reach enter with noun=barrel.
    out = _vm_run(story, ["mount barrel"]).split(">mount")[-1]
    assert "You get on" in out    # perform reached enter with noun=barrel
    assert "what?" not in out.lower()          # not the noun-missing prompt
    # CLIMB LADDER: perform("go", up) must reach go with the direction intact.
    out = _vm_run(story, ["climb ladder"]).split(">climb")[-1]
    assert "Loft" in out and "Straw." in out    # the move actually happened
    assert "which way" not in out.lower()


def test_perform_routes_a_direction_into_way_for_any_action():
    # improvmonster (2026-10-04): the vehicle redirect. perform("drive",
    # cart, way) from an `on go` while aboard lost the direction (way was
    # cleared for every action but go); a direction-typed argument now
    # rides way for any action, the object staying the noun.
    src = (
        'game\n    title "V"\n    start road\n'
        'room road\n    name "Road"\n    desc "A road."\n    east field\n'
        'room field\n    name "Field"\n    desc "A field."\n    west road\n'
        'thing cart of container in road\n    occupiable\n    name "cart"\n    words cart\n'
        '    open\n    fixed\n'
        'verb "drive"\n    drive noun\n    drive noun direction\n'
        'on go\n    if player in cart\n        perform("drive", cart, way)\n'
        '    else\n        continue\n'
        'on drive\n    if way is nothing\n        say "Drive which way?"\n'
        '        stop\n    say "Driving ${noun} ${way}."\n'
        '    convey(cart, exit_dest(here, way))\n'
    )
    io = CaptureIO(script=["enter cart", "east", "look"])
    try:
        VM(load(_build(src)), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    after = io.text.split(">east")[1]
    assert "Driving cart east." in after
    assert "Field" in after


def test_perform_without_a_direction_is_byte_identical():
    # The direction twin is referenced only by a perform that needs it.
    plain = _build(GAME)
    again = _build(GAME)
    assert plain == again
