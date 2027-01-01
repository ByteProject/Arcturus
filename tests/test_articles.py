# test_articles.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""Articles. The `named` attribute suppresses the article entirely (Linda, not
"The Linda"); the indefinite article auto-picks a/an from the name's first letter
("a gold coin", "an iron sword"). Driven on Frotz."""

import shutil
import subprocess

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze

GAME = (
    'game\n    title "P"\n    start hall\n'
    'room hall\n    name "The Hall"\n    desc "A hall."\n'
    'thing linda of character in hall\n    name "Linda"\n    words linda\n    named\n'
    'thing sword in hall\n    name "iron sword"\n    words iron, sword\n'
    'thing coin in hall\n    name "gold coin"\n    words gold, coin\n'
)


def test_compiles():
    assert generate(analyze(cosmos.combined_program(parse(GAME))))[0x00] == 5


def _frotz():
    return shutil.which("dfrotz") or shutil.which("frotz")


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_named_suppresses_article_on_frotz(tmp_path):
    story = tmp_path / "p.z5"
    story.write_bytes(generate(analyze(cosmos.combined_program(parse(GAME)))))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],
        input="push linda\npush sword\n",  # msg_push names the noun
        capture_output=True, text=True, timeout=15,
    ).stdout
    assert "You give Linda a bit of a push." in out  # named: no article
    assert "You give the iron sword a bit of a push." in out  # ordinary: keeps the article
    assert "The Linda" not in out  # the bug this prevents


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_indefinite_a_an_on_frotz(tmp_path):
    story = tmp_path / "p.z5"
    story.write_bytes(generate(analyze(cosmos.combined_program(parse(GAME)))))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],  # the room listing uses ${a obj}
        input="look\n", capture_output=True, text=True, timeout=15,
    ).stdout
    # The combined listing sentence (Cosmos 1.5.0): every plain item in one
    # line, each with its own derived article.
    assert "You can see Linda, an iron sword and a gold coin here." in out
    assert "a iron" not in out and "an gold" not in out


def test_the_vowel_class_covers_accents_and_ligatures():
    # The Latin vowels as a class (auraes's oeuf, 2026-09-10): accented
    # initials and the ligatures derive the `an` bit too, so a French pack
    # reads it for elision; `an false` still overrides (a unicorn).
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "V"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "A hall."\n'
        'thing oeuf in hall\n    name "œuf"\n    words oeuf\n'
        'thing etoile in hall\n    name "étoile"\n    words etoile\n'
        'thing unicorn in hall\n    name "unicorn"\n    words unicorn\n'
        '    an false\n'
    )
    io = CaptureIO(script=["look", "quit", "y"])
    try:
        VM(load(generate(analyze(cosmos.combined_program(parse(game))))),
           io).run(max_steps=30_000_000)
    except IndexError:
        pass
    assert "an œuf" in io.text
    assert "an étoile" in io.text
    assert "a unicorn" in io.text


def test_a_hand_set_article_opens_a_sentence_with_its_capital():
    # A stored article cannot be uppercased at print time, so the compiler
    # packs the first character's two ZSCII codes beside the shared tail
    # and the art blocks print the right case. Doctrine (docs/01 chapter
    # 5): measure phrases live in `indefinite`; `article` is for real
    # definite articles (the Spanish las below).
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM

    def run(game, cmds):
        io = CaptureIO(script=list(cmds) + ["quit", "y"])
        try:
            VM(load(generate(analyze(cosmos.combined_program(parse(game))))),
               io).run(max_steps=30_000_000)
        except IndexError:
            pass
        return io.text

    game = (
        'game\n    title "G"\n    start cellar\n'
        'room cellar\n    name "Cellar"\n    desc "A cellar."\n'
        'thing gnats in cellar\n    name "restless gnats"\n    words gnats\n'
        '    indefinite "a cloud of"\n    pluribus\n'
        '    on examine\n        say "${A gnats} rise from the crate."\n'
        '        stop\n'
    )
    out = run(game, ["look", "x gnats"])
    # Mid-sentence lowercase in the listing, the capital when the author's
    # own sentence opens with the indefinite.
    assert "You can see a cloud of restless gnats here." in out
    assert "A cloud of restless gnats rise from the crate." in out
    es = (
        'summon.language "spanish"\n'
        'game\n    title "T"\n    start sala\n'
        'room sala\n    name "Sala"\n    desc "Nada."\n'
        'thing tijeras in sala\n    name "tijeras"\n    words tijeras\n'
        '    article "las"\n'
    )
    out = run(es, ["come tijeras"])
    assert "Las tijeras no está en el menú." in out


# The article words live in the language layer (art_the / art_a blocks), so a game
# (or a language pack) can override them, and the compiler derives `feminine` from
# a name ending in -a for a gendered language to read.
GENDER_GAME = (
    'game\n    title "G"\n    start sala\n'
    'room sala\n    name "Sala"\n    desc "Una sala."\n'
    'thing lampara in sala\n    name "lampara"\n    words lampara\n'
    '    on examine\n        say "${The lampara}, ${a lampara}."\n        stop\n'
    'thing libro in sala\n    name "libro"\n    words libro\n'
    '    on examine\n        say "${The libro}, ${a libro}."\n        stop\n'
    'block art_the(o, c)\n    if o is feminine\n        show("la ")\n'
    '    else\n        show("el ")\n    print_name(o)\n'
    'block art_a(o, c)\n    if o is feminine\n        show("una ")\n'
    '    else\n        show("un ")\n    print_name(o)\n'
)


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_gender_articles_override_on_frotz(tmp_path):
    story = tmp_path / "g.z5"
    story.write_bytes(generate(analyze(cosmos.combined_program(parse(GENDER_GAME)))))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],
        input="examine lampara\nexamine libro\n",
        capture_output=True, text=True, timeout=15,
    ).stdout
    assert "la lampara, una lampara." in out  # -a name: feminine, from art_the/art_a
    assert "el libro, un libro." in out  # default masculine


# A three-gender, case-inflected language (German) declares gender with the article
# der/die/das on the object, and asks for a case with ${the:acc noun}. The gender
# maps to feminine/neutral attributes; the case reaches art_the as a third argument.
# ${the noun} with no tag calls art_the with two arguments, so its third local
# defaults to 0 (nominative). A masculine noun ending in -a ("Gorilla") must stay
# masculine: spelling derivation is off for German.
GERMAN_GAME = (
    'game\n    title "D"\n    start raum\n'
    'summon.language "german"\n'
    'room raum\n    name "Raum"\n    desc "Ein Raum."\n'
    'thing kiste in raum\n    name "Kiste"\n    words kiste\n    die\n'
    '    on examine\n        say "${the kiste}/${the:acc kiste}/${the:dat kiste}"\n        stop\n'
    'thing buch in raum\n    name "Buch"\n    words buch\n    das\n'
    '    on examine\n        say "${the buch}/${the:acc buch}/${the:dat buch}"\n        stop\n'
    'thing gorilla in raum\n    name "Gorilla"\n    words gorilla\n    der\n'
    '    on examine\n        say "${the gorilla}/${the:acc gorilla}/${a:acc gorilla}"\n        stop\n'
)


def _german_lib():
    # The game selects summon.language "german", so a german.granule must be found.
    # Point the resolver at the bundled cosmos/ directory.
    import os
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "cosmos")


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_german_gender_and_case_on_frotz(tmp_path):
    story = tmp_path / "d.z5"
    prog = cosmos.combined_program(
        parse(GERMAN_GAME), lib_dirs=(_german_lib(),), story_dir=_german_lib()
    )
    story.write_bytes(generate(analyze(prog)))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],
        input="x kiste\nx buch\nx gorilla\n",  # x is the German examine verb too
        capture_output=True, text=True, timeout=15,
    ).stdout
    assert "die Kiste/die Kiste/der Kiste" in out  # feminine: nom/acc same, dat der
    assert "das Buch/das Buch/dem Buch" in out  # neutral: nom/acc das, dat dem
    assert "der Gorilla/den Gorilla/einen Gorilla" in out  # masculine, not feminine


OVERRIDES = (
    'game\n    title "O"\n    start r\n'
    'room r\n    name "R"\n    desc "A room."\n'
    'thing water in r\n    name "water"\n    words water\n    fixed\n'
    '    indefinite "some"\n'
    'thing box of container in r\n    name "pine box"\n    words pine, box\n'
    '    openable\n    open false\n'
)


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_article_override_and_closed_qualifier_on_frotz(tmp_path):
    # `indefinite "some"` overrides the derived a/an (Pablo Martinez's request:
    # per-object articles), and a closed openable announces itself in the
    # listing, the PunyInform qualifier.
    story = tmp_path / "o.z5"
    story.write_bytes(generate(analyze(cosmos.combined_program(parse(OVERRIDES)))))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],
        input="open box\nlook\n",
        capture_output=True, text=True, timeout=15,
    ).stdout
    # The combined sentence carries the override and the qualifier inline.
    assert "You can see some water and a pine box (closed)." in out
    assert "You can see some water and a pine box here." in out  # after: gone


# `article` replaces "the", `indefinite` replaces "a" (docs/01 chapter 15). The
# compiler points an English author who mixed them up to the right one
# (improvmonster's report, Stefan's ruling, 2027-01-01).
SHORTS = (
    'game\n    title "P"\n    start hall\n'
    'room hall\n    name "The Hall"\n    desc "A hall."\n'
    'thing shorts in player\n    name "shorts"\n    words shorts\n'
)


@pytest.mark.parametrize("text", ["a pair of", "an", "some", "A bag of"])
def test_an_indefinite_in_the_article_slot_is_noted(text, capsys):
    analyze(cosmos.combined_program(parse(SHORTS + f'    article "{text}"\n')))
    err = capsys.readouterr().err
    assert "`article` on 'shorts'" in err
    assert f'to say "{text}"' in err and "use `indefinite`" in err


@pytest.mark.parametrize("line", [
    'article "the"', 'article "those"', 'article "another"',
    'indefinite "a pair of"', 'indefinite "the"'])
def test_a_proper_article_is_not_noted(line, capsys):
    analyze(cosmos.combined_program(parse(SHORTS + f"    {line}\n")))
    assert "`article`" not in capsys.readouterr().err


def test_a_kind_is_noted_once(capsys):
    src = SHORTS + ('kind pairs\n    article "a pair of"\n'
                    'thing gloves of pairs in hall\n    name "gloves"\n'
                    'thing socks of pairs in hall\n    name "socks"\n')
    analyze(cosmos.combined_program(parse(src)))
    assert capsys.readouterr().err.count("`article` on 'pairs'") == 1


def test_another_language_is_left_alone(capsys):
    src = 'summon.language "spanish"\n' + SHORTS + '    article "a"\n'
    analyze(cosmos.combined_program(parse(src)))
    assert "`article`" not in capsys.readouterr().err


def test_the_two_forms_in_play():
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    src = SHORTS + ('    indefinite "a pair of"\n    pluribus\n'
                    '    on push\n        say "${A shorts}, ${the shorts}."\n')
    io = CaptureIO(script=["i", "push shorts", "drop shorts", "take shorts"])
    try:
        VM(load(generate(analyze(cosmos.combined_program(parse(src))))), io).run(
            max_steps=20_000_000)
    except IndexError:
        pass  # script exhausted at the next prompt
    assert " a pair of shorts" in io.text
    assert "A pair of shorts, the shorts." in io.text
    assert "You take the shorts with you." in io.text
