# test_slot_again.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""What the player typed into an input slot outlives the line it was typed on
(docs/01 chapter 14; improvmonster's phone, Stefan's go, 2027-01-02): AGAIN
repeats the number or the words, and a yes_no question does not lose them.
perform refuses a number where an object belongs, and a slot line without a
noun refuses the wrong input without naming one."""

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.errors import ArcError
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.io import CaptureIO
from actaea.loader import load
from actaea.vm import VM

GAME = '''game
    title "T"
    start lab
verb "dial"
    dial number
    dial number on noun
verb "ring"
    ring number on noun
verb "type"
    type anychar into noun
verb "mutter"
    mutter letters
room lab
    name "Lab"
    desc "White."
    north hall
room hall
    name "Hall"
    desc "Long."
    south lab
thing phone in lab
    name "phone"
    words phone
    on dial
        say "Dialed ${number}."
    on ring
        say "Ring ${number}?"
        if yes_no
            say "Rang ${number}."
    on type
        if anychar is "blue cat"
            say "Access."
        else
            say "Typed ${anychar}."
on dial
    say "No phone for ${number}."
on mutter
    if letters is "open sesame"
        say "Rumble."
    else
        say "Muttered ${letters}."
'''


def _build(src):
    return generate(analyze(cosmos.combined_program(parse(src))))


def _run(src, cmds):
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(_build(src)), io).run(max_steps=20_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    return [part.split(">")[0] for part in io.text.split("\n>")[1:]]


@pytest.mark.parametrize("cmd,want", [
    ("dial 1234 on phone", "Dialed 1234."),
    ("dial 42", "No phone for 42."),
    ("type 555-1234 into phone", "Typed 555-1234."),
    ("type red dog 7 into phone", "Typed red dog 7."),
    ("type blue cat into phone", "Access."),
    ("mutter open sesame", "Rumble."),
    ("mutter old rhymes of war", "Muttered old rhymes of war."),
])
def test_again_repeats_the_input(cmd, want):
    out = _run(GAME, [cmd, "again", "g"])
    assert [want in o for o in out[:3]] == [True] * 3


def test_again_in_a_chained_line():
    out = _run(GAME, ["dial 42 on phone then again", "again then look",
                      "dial 7 on phone", "g then dial 5 on phone then g"])
    assert out[0].count("Dialed 42.") == 2
    assert "Dialed 42." in out[1] and "White." in out[1]
    assert out[3].index("Dialed 7.") < out[3].index("Dialed 5.")
    assert out[3].count("Dialed 5.") == 2


def test_only_the_repeated_command_counts():
    # a refused command and a meta command in between are not repeated
    out = _run(GAME, ["dial 42 on phone", "dial 99 on piano", "score", "again",
                      "look", "again"])
    assert "Dialed 42." in out[3]
    assert "White." in out[5] and "Dialed" not in out[5]


def test_a_very_long_line():
    word = "a" * 100
    out = _run(GAME, [f"type {word} into phone", "again",
                      "again" + " then look" * 11, "look"])
    assert all(f"Typed {word}." in o for o in out[:3])
    assert "White." in out[3]


def test_yes_no_does_not_lose_the_input():
    out = _run(GAME, ["ring 42 on phone", "hm", "yes please", "again", "y"])
    assert "Rang 42." in out[0]
    assert "Ring 42?" in out[1] and "Rang 42." in out[1]


def test_again_after_undo():
    out = _run(GAME, ["dial 42 on phone", "dial 7 on phone", "undo", "again"])
    assert "Dialed 42." in out[3]


@pytest.mark.parametrize("lang,cmd,number,letters", [
    ("", "", "That only works with a number.", "That only works with letters."),
    ("german", "", "Das geht nur mit einer Zahl.", "Das geht nur mit Buchstaben."),
    ("spanish", "", "Eso solo funciona con un número.", "Eso solo funciona con letras."),
])
def test_no_noun_to_name(lang, cmd, number, letters):
    head = f'summon.language "{lang}"\n' if lang else ""
    out = _run(head + GAME, ["dial phone", "mutter 42"])
    assert number in out[0]
    assert letters in out[1]


def test_with_a_noun_it_is_named():
    out = _run(GAME, ["ring red on phone"])
    assert "The phone only accepts numbers." in out[0]


PHONE = ('game\n    title "T"\n    start lab\nglobal target = nothing\n'
         'verb "dial"\n    dial number\n    dial_on number on noun\n'
         'room lab\n    name "Lab"\n'
         'thing phone in lab\n    name "phone"\n    words phone\n'
         '    on dial_on\n        say "Dialed ${number}."\n'
         'on dial\n    perform("dial_on", %s)\n')


@pytest.mark.parametrize("args,text", [
    ("number, phone", "`number` is what the player typed"),
    ("phone, number", "`number` is what the player typed"),
    ("anychar", "`anychar` is what the player typed"),
    ("42", "not a number"), ("phone, 42", "not a number"),
    ("number + 1", "not a number"), ("turns mod 3", "not a number"),
])
def test_perform_refuses_a_number(args, text):
    with pytest.raises(ArcError) as e:
        _build(PHONE % args)
    assert text in str(e.value)


def test_perform_reads_the_input_by_itself():
    out = _run(PHONE % "phone", ["dial 1234", "again"])
    assert "Dialed 1234." in out[0] and "Dialed 1234." in out[1]


def test_a_local_or_global_may_hold_an_object():
    _build(PHONE % "target")
    _build((PHONE % "number").replace(
        "on dial\n", "on dial\n    let number = phone\n"))


def test_go_to_a_room_again():
    src = ('game\n    title "T"\n    start lab\nsummon.pathfinding\n'
           'room lab\n    name "Lab"\n    desc "White."\n')
    out = _run(src, ["go to cellar", "again"])
    assert out[0].replace("go to cellar", "") == out[1].replace("again", "")


def test_a_game_without_a_slot_pays_nothing():
    plain = 'game\n    title "T"\n    start lab\nroom lab\n    name "Lab"\n'
    w = analyze(cosmos.combined_program(parse(plain)))
    from arcturus.lower import _any_slot_memory
    assert _any_slot_memory(w) == 0
