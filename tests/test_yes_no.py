# test_yes_no.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""`yes_no` reads the answer to a question (docs/01 chapter 15; improvmonster's
request, Stefan's ruling, 2026-12-31): the first letter decides, and anything
that is neither yes nor no is asked again, in all three languages."""

import os

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze
from actaea.io import CaptureIO
from actaea.loader import load
from actaea.vm import VM

EXAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                       "examples", "features", "yes-no.storyarc")

GAME = '''game
    title "T"
    start pier
room pier
    name "Pier"
    desc "Planks."
thing bell in pier
    name "bell"
    words bell
    on examine
        say "Sure?"
        if yes_no
            say "AYE ${noun}."
        else
            say "NAY ${noun}."
'''
LANGS = {
    "en": ("", "x bell", "A simple yes or no will do."),
    "de": ('summon.language "german"\n', "x bell", "Ein einfaches Ja oder Nein genügt."),
    "es": ('summon.language "spanish"\n', "x bell", "Basta con un sí o un no."),
}


def _run(src, cmds):
    io = CaptureIO(script=list(cmds))
    try:
        VM(load(generate(analyze(cosmos.combined_program(parse(src))))), io).run(
            max_steps=20_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    return [part.split(">")[0] for part in io.text.split("\n>")[1:]]


def _ask(lang, *answers):
    head, cmd, ask = LANGS[lang]
    out = _run(head + GAME, [cmd, *answers])
    return out[0], out[0].count(ask)


@pytest.mark.parametrize("lang,answer,word", [
    ("en", "yes", "AYE"), ("en", "Y", "AYE"), ("en", "yes please", "AYE"),
    ("en", "no", "NAY"), ("en", "N", "NAY"), ("en", "nope", "NAY"),
    ("de", "ja", "AYE"), ("de", "J", "AYE"), ("de", "nein", "NAY"), ("de", "N", "NAY"),
    ("es", "sí", "AYE"), ("es", "S", "AYE"), ("es", "no", "NAY"), ("es", "N", "NAY"),
])
def test_the_first_letter_decides(lang, answer, word):
    text, asked = _ask(lang, answer)
    assert f"{word} bell." in text  # the noun survives the reading
    assert asked == 0


@pytest.mark.parametrize("lang,other,yes", [
    ("en", "ja", "y"), ("de", "yes", "j"), ("es", "yes", "s")])
def test_anything_else_is_asked_again(lang, other, yes):
    text, asked = _ask(lang, "what?", "", other, yes)
    assert asked == 3
    assert "AYE bell." in text and "NAY" not in text


def test_quit_insists_on_an_answer():
    out = _run(GAME, ["quit", "hm", "n", "look", "quit", "y"])
    assert "A simple yes or no will do." in out[0]
    assert "Planks." in out[1]
    assert "We'll leave it there." in out[2]


def test_restart_insists_on_an_answer():
    out = _run(GAME, ["take bell", "restart", "hm", "n", "i"])
    assert "A simple yes or no will do." in out[1]
    assert "bell" in out[2]


def test_again_asks_again():
    out = _run(GAME, ["x bell", "y", "again", "n"])
    assert "AYE bell." in out[0]
    assert "NAY bell." in out[1]


def test_a_queued_command_dies_with_the_question():
    out = _run(GAME, ["x bell then take bell", "y", "i"])
    assert "AYE bell." in out[0] and "Taken" not in out[0]
    assert "bell" not in out[1]


def test_a_game_can_reword_it():
    out = _run(GAME + 'block msg_yes_or_no()\n    say "Well?"\n', ["x bell", "hm", "y"])
    assert "Well?" in out[0] and "will do" not in out[0]


def test_the_showcase_plays():
    with open(EXAMPLE, encoding="utf-8") as fh:
        out = _run(fh.read(), ["push bell", "perhaps", "no", "push bell", "y"])
    assert "A simple yes or no will do." in out[0]
    assert "You leave the bell alone." in out[0]
    assert "a dozen sleepers curse you." in out[1]
