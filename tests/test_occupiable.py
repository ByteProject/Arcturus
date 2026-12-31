# test_occupiable.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""The player gets in or on what is `occupiable`, and on nothing else (docs/01
chapter 6; EdwardianDuck's and improvmonster's report, Stefan's ruling and
his word, 2026-12-31). A story's own code may still put the player anywhere.
The machinery for being inside something folds away in a game where that never
happens (any_enterable); the gate against putting a thing in itself does not
(any_holder)."""

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.io import CaptureIO
from actaea.loader import load
from actaea.vm import VM

HEAD = (
    'game\n    title "T"\n    start study\n'
    'room study\n    name "Study"\n    desc "Books."\n    north hall\n'
    'room hall\n    name "Hall"\n    desc "Long."\n    south study\n'
)
DESK = 'thing desk of supporter in study\n    name "desk"\n    words desk\n'
TIN = 'thing tin of container in study\n    name "tin"\n    words tin\n'
CHAIR = ('thing chair of supporter in study\n    name "chair"\n    words chair\n'
         '    occupiable\n')


def _build(src):
    return generate(analyze(cosmos.combined_program(parse(src))))


def _run(src, cmds):
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(_build(src)), io).run(max_steps=20_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    return [part.split(">")[0] for part in io.text.split("\n>")[1:]]


@pytest.mark.parametrize("extra", ["", CHAIR], ids=["none", "one"])
def test_plain_holders_refuse_the_player(extra):
    # both with the machinery folded away and with it compiled in
    out = _run(HEAD + DESK + TIN + extra,
               ["sit on desk", "stand on desk", "enter tin", "climb desk", "l"])
    assert "You can't get on the desk." in out[0]
    assert "You can't get on the desk." in out[1]
    assert "You can't get inside the tin." in out[2]
    assert "The desk isn't for climbing." in out[3]
    assert "Study (" not in out[4]


def test_a_refusal_leaves_the_player_seated():
    out = _run(HEAD + DESK + CHAIR, ["sit on chair", "sit on desk", "l"])
    assert "You sit down on the chair." in out[0]
    assert "You can't get on the desk." in out[1]
    assert "Study (on the chair)" in out[2]


def test_a_kind_carries_it_and_an_instance_takes_it_back():
    src = HEAD + (
        'kind seat of supporter\n    occupiable\n'
        'thing sofa of seat in study\n    name "sofa"\n    words sofa\n'
        'thing relic of seat in study\n    name "relic"\n    words relic\n'
        '    occupiable false\n')
    out = _run(src, ["sit on sofa", "stand", "sit on relic"])
    assert "You sit down on the sofa." in out[0]
    assert "You can't get on the relic." in out[2]


def test_it_changes_in_play():
    # never declared, only set by `now`: the fold must see it
    src = HEAD + DESK + ('verb "clear"\n    tidy noun\n'
                         'on tidy desk\n    now desk is occupiable\n'
                         '    say "Room enough."\n')
    out = _run(src, ["sit on desk", "clear desk", "sit on desk", "stand"])
    assert "You can't get on the desk." in out[0]
    assert "You sit down on the desk." in out[2]
    assert "You get up from the desk." in out[3]


@pytest.mark.parametrize("move", ["move player to desk", "teleport(desk)"])
def test_the_storys_own_code_seats_the_player_anywhere(move):
    src = HEAD + DESK + f'verb "faint"\n    faint\non faint\n    {move}\n'
    out = _run(src, ["faint", "l", "exit", "l", "faint", "north"])
    assert "Study (on the desk)" in out[1]
    assert "desk" in out[2]
    assert "Study (" not in out[3]
    assert "Hall" in out[5]


def test_a_body_may_start_in_a_plain_holder():
    src = ('summon.maniacswap\n' + HEAD.replace(
        "    start study\n", "    start study\n    body ann\n", 1)
        + DESK
        + 'thing ann of character in study\n    name "Ann"\n    named\n    words ann\n'
        + 'thing bob of character in desk\n    name "Bob"\n    named\n    words bob\n'
          '    playable\n')
    out = _run(src, ["become bob", "l", "north"])
    assert "Study (on the desk)" in out[1]
    assert "Hall" in out[2]


def test_an_unused_word_costs_nothing_and_the_cycle_gate_stays():
    plain, used = HEAD + DESK, HEAD + DESK + "    occupiable\n"
    assert len(_build(plain)) < len(_build(used)) - 300
    out = _run(plain, ["put desk on desk"])
    assert "You can't put the desk on top of itself." in out[0]


def test_the_refusal_in_the_other_languages_and_persons():
    out = _run("constant first_person = true\n" + HEAD + DESK, ["sit on desk"])
    assert "I can't get on the desk." in out[0]
    german = 'summon.language "german"\n' + HEAD + (
        'thing tisch of supporter in study\n    der\n    name "Tisch"\n'
        '    words tisch\n')
    out = _run(german, ["setz dich auf den tisch"])
    assert "Auf den Tisch kommst du nicht hinauf." in out[0]
    spanish = 'summon.language "spanish"\n' + HEAD + (
        'thing mesa of supporter in study\n    name "mesa"\n    words mesa\n')
    out = _run(spanish, ["siéntate en la mesa"])
    assert "No puedes subirte a la mesa." in out[0]


@pytest.mark.parametrize("line", [
    '    on exit\n        say "x"\n        continue\n',
    '    on after enter\n        say "x"\n',
    '    on enter\n        say "x"\n        continue\n',
])
def test_a_handler_for_getting_in_is_noted(line, capsys):
    _build(HEAD + DESK + line)
    err = capsys.readouterr().err
    assert "'desk' handles the player getting in or out" in err
    _build(HEAD + DESK + "    occupiable\n" + line)
    assert "getting in or out" not in capsys.readouterr().err


def test_a_refusing_enter_handler_is_left_alone(capsys):
    out = _run(HEAD + DESK + '    on enter\n        say "Mind the ink."\n',
               ["sit on desk"])
    assert "Mind the ink." in out[0]
    assert "getting in or out" not in capsys.readouterr().err


def test_the_other_notes(capsys):
    _build(HEAD + DESK + "    enterable\n")
    assert "`occupiable`" in capsys.readouterr().err
    _build(HEAD + 'thing rock in study\n    name "rock"\n    occupiable\n')
    assert "neither a container nor a supporter" in capsys.readouterr().err
