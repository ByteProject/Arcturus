# test_extendedverbs.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""The extendedverbs granule (B5.5b v1): the E-side verbs parse and speak their
defaults when summoned; SEARCH works on any object with a neutral default the
author overrides per object (a real search reveals by making something
reachable); an object overrides a default; ask addresses a living thing.
Unsummoned, the verbs are unknown. Driven on Frotz."""

import shutil
import subprocess

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze

ROOMS = (
    'room cell\n    name "The Cell"\n    desc "A bare cell."\n'
    'thing chest of container in cell\n    name "iron chest"\n    words iron, chest\n    open\n'
    'thing coin in chest\n    name "gold coin"\n    words gold, coin\n'
    'thing pebble in cell\n    name "grey pebble"\n    words grey, pebble\n'
    'thing guard of character in cell\n    name "burly guard"\n    words burly, guard\n'
)
# The guard's `on rub` override is only valid when extendedverbs defines `rub`.
GUARD_OVERRIDE = '    on rub\n        say "The guard does not enjoy that."\n'
WITH = 'game\n    title "EV"\n    start cell\nsummon.extendedverbs\n' + ROOMS + GUARD_OVERRIDE
WITHOUT = 'game\n    title "EV"\n    start cell\n' + ROOMS


def _build(src):
    return generate(analyze(cosmos.combined_program(parse(src))))


def test_with_and_without_compile():
    assert _build(WITH)[0x00] == 5
    assert _build(WITHOUT)[0x00] == 5


def _frotz():
    return shutil.which("dfrotz") or shutil.which("frotz")


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_extended_verbs_on_frotz(tmp_path):
    story = tmp_path / "e.z5"
    story.write_bytes(_build(WITH))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],
        input="search chest\ndig\nthink\nrub pebble\nask guard about pebble\nrub guard\n",
        capture_output=True, text=True, timeout=15,
    ).stdout
    assert "You find a gold coin." in out  # search lists an open container's contents
    assert "it would achieve nothing." in out  # an intransitive flavor verb (dig)
    assert "A fine idea. Nothing comes of it." in out  # think
    assert "You give the grey pebble a thorough buffing." in out  # rub default on an object
    # With no conversation granule, asking IS talking: the shared brush-off
    # (the richer flat defaults exist only in infocom_talking games).
    assert "doesn't seem up for a conversation" in out
    assert "The guard does not enjoy that." in out  # the guard's own on rub overrides


@pytest.mark.skipif(_frotz() is None, reason="no Frotz interpreter on PATH")
def test_unsummoned_verbs_are_unknown_on_frotz(tmp_path):
    story = tmp_path / "e.z5"
    story.write_bytes(_build(WITHOUT))
    out = subprocess.run(
        [_frotz(), "-p", str(story)],
        input="dig\n", capture_output=True, text=True, timeout=15,
    ).stdout
    assert "keeps its secrets" not in out  # the dig verb is not in the build
    assert "don't add up" in out  # the standard unknown-verb reply


def test_search_defaults_by_object_type():
    # SEARCH's shape (two field reports via Charles Moore Jr., and Stefan's
    # ruling of 2026-07-19): search tells you what is there, and makes
    # findable what wasn't. A living thing gets the social rebuff, a shut
    # container keeps its secrets, an empty thing gets the neutral line, an
    # open container LISTS its contents, and a plain thing's authored cache
    # is listed, marked seen, and spilled to the room so it is truly
    # takeable. search_loot is the same engine public, for the compliant
    # frisk of a still-animate character.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "T"\n    start hall\nsummon.extendedverbs\n'
        'room hall\n    name "Hall"\n    desc "A hall."\n'
        'thing statue in hall\n    name "statue"\n    words statue\n'
        'thing box of container in hall\n    name "shut box"\n    words shut, box\n'
        'thing guard of character in hall\n    name "guard"\n    words guard\n'
        'thing corpse in hall\n    name "corpse"\n    words corpse\n'
        'thing coin in corpse\n    name "gold coin"\n    words coin, gold\n'
        'thing warden of character in hall\n    name "warden"\n    words warden\n'
        '    on search\n'
        '        search_loot(self)\n'
        'thing pass in warden\n    name "stamped pass"\n    words pass, stamped\n'
    )
    story = generate(analyze(cosmos.combined_program(parse(game))))
    io = CaptureIO(script=["search statue", "search box", "frisk guard",
                           "search corpse", "take coin",
                           "search warden", "take pass",
                           "search corpse"])
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    out = io.text
    assert "nothing new to see here" in out        # empty thing: neutral line
    assert "Schroedinger" in out                   # a shut container
    assert "look that says" in out                 # a living thing: the rebuff
    assert "You find a gold coin." in out          # the cache lists itself
    assert "You take the" in out.split("take coin")[-1]  # ... and is truly takeable
    assert "You find a stamped pass." in out       # search_loot on an animate
    assert "You take the" in out.split("take pass")[-1]
    # The emptied corpse searches clean the second time.
    assert "nothing new to see here" in out.split("search corpse")[-1]


def test_search_alter_rewords_but_the_loot_still_lands():
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "T"\n    start hall\nsummon.extendedverbs\n'
        'room hall\n    name "Hall"\n    desc "A hall."\n'
        'thing corpse in hall\n    name "corpse"\n    words corpse\n'
        '    on search\n'
        '        alter "A quick professional pat-down."\n'
        '        continue\n'
        'thing coin in corpse\n    name "gold coin"\n    words coin, gold\n'
    )
    story = generate(analyze(cosmos.combined_program(parse(game))))
    io = CaptureIO(script=["search corpse", "take coin"])
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    out = io.text
    assert "A quick professional pat-down." in out
    assert "You find" not in out                   # the default report stayed silent
    assert "You take the" in out.split("take coin")[-1]  # the mechanics ran anyway


def test_search_rebuff_beats_an_alter_on_a_living_character():
    # A living character's rebuff wins over an author's alter, and does so on
    # purpose (Stefan's ruling, 2026-07-21): a conscious person should almost
    # always refuse to be frisked, so the default speaks and the alter stays
    # unspoken. `continue` therefore does NOT reword a search on someone who
    # is still `animate`; the way past the rebuff is search_loot(self), which
    # runs the success path and honours the alter (the test above). Pinned
    # here because the two halves each pass in isolation and their crossing
    # does not, which is how a wrong recipe reached an adopter.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "T"\n    start hall\nsummon.extendedverbs\n'
        'room hall\n    name "Hall"\n    desc "A hall."\n'
        'thing sentry of character in hall\n    name "sentry"\n    words sentry\n'
        '    on search\n'
        '        alter "His coat gives up a leather wallet."\n'
        '        continue\n'
        'thing wallet in sentry\n    name "leather wallet"\n    words wallet, leather\n'
    )
    story = generate(analyze(cosmos.combined_program(parse(game))))
    io = CaptureIO(script=["search sentry", "take wallet"])
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    out = io.text
    assert "look that says" in out                  # the rebuff spoke
    assert "leather wallet" not in out.split("take wallet")[0]  # the alter did not
    # ... and no loot moved: the wallet is still out of reach.
    assert "You take the" not in out.split("take wallet")[-1]


def test_search_leaves_components_alone():
    # A `component` is an attached part, not loot (the field report: a
    # component was listed, yielded to the room, and then answered "that's
    # part of the Dock" on take). Search neither lists nor moves it; a body
    # whose only content is a component searches clean.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "T"\n    start hall\nsummon.extendedverbs\n'
        'room hall\n    name "Hall"\n    desc "A hall."\n'
        'thing sleeper in hall\n    name "sleeper"\n    words sleeper\n'
        'thing scar in sleeper\n    name "long scar"\n    words scar, long\n'
        '    component\n'
    )
    story = generate(analyze(cosmos.combined_program(parse(game))))
    io = CaptureIO(script=["search sleeper", "take scar"])
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    out = io.text
    assert "nothing new to see here" in out
    assert "You find" not in out


def test_sit_is_standard_and_means_enter():
    # SIT/REST moved to the standard set mapped onto enter (the field
    # request: SIT ON X is common IF currency). No granule needed; the
    # particle machinery swallows ON/IN like GET ON always did.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "T"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "H."\n'
        'thing chair of supporter in hall\n    occupiable\n    name "chair"\n    words chair\n'
    )
    story = generate(analyze(cosmos.combined_program(parse(game))))
    io = CaptureIO(script=["sit on chair", "exit", "rest on chair"])
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    # SIT and REST sit (the posture, Stefan 2026-08-25), and the
    # sitter gets up rather than off.
    assert io.text.count("You sit down on the chair.") == 2
    assert "You get up from the chair." in io.text


def test_stand_is_standard_exit_and_boarding():
    # STAND completes the pair (Stefan's go): bare STAND and STAND UP leave
    # the seat through exit's ordinary path; STAND ON X boards it like SIT
    # ON; standing on solid ground gets exit's normal refusal.
    from actaea.io import CaptureIO
    from actaea.loader import load
    from actaea.vm import VM
    game = (
        'game\n    title "T"\n    start hall\n'
        'room hall\n    name "Hall"\n    desc "H."\n'
        'thing stool of supporter in hall\n    occupiable\n    name "stool"\n    words stool\n'
    )
    story = generate(analyze(cosmos.combined_program(parse(game))))
    io = CaptureIO(script=["stand on stool", "stand up", "sit on stool",
                           "stand", "stand"])
    try:
        VM(load(story), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    out = io.text
    # STAND ON stands, SIT ON sits, and each leaves in its own
    # words (the posture, Stefan 2026-08-25).
    assert "You stand on the stool." in out
    assert "You get off the stool." in out
    assert "You sit down on the stool." in out
    assert "You get up from the stool." in out
    assert "You're already standing up." in out


# POUR IS NOT A SYNONYM OF FILL: "fill X with Y" fills X, "pour X into Y"
# fills Y. The pour declaration binds the same fill action through a
# reversed prepositional line (`fill noun with noun reverse`, docs/01
# chapter 14), so the roles swap in the grammar, the vessel's ordinary
# `on fill` serves both phrasings, and the granule's guarded default
# answers where no object does. Found by checking Hibernated 2's
# invisiclues against the game (2026-08-22): the reservoir's handler was
# written for exactly the pairing the old shared declaration could never
# deliver. Driven on the Actaea core.
POUR_GAME = (
    'game\n    title "PV"\n    start cell\n%s'
    'room cell\n    name "The Cell"\n    desc "A bare cell."\n'
    'thing jug in cell\n    name "clay jug"\n    words clay, jug\n'
    '    on fill\n'
    '        if second is trough\n'
    '            say "The trough takes water from the jug, not the other'
    ' way."\n'
    '            stop\n'
    '        say "Nothing here fills the jug."\n'
    'thing trough in cell\n    name "stone trough"\n'
    '    words stone, trough\n    fixed\n'
    '    on fill\n'
    '        if second is jug\n'
    '            say "You pour the jug out into the trough."\n'
    '            stop\n'
    '        say "The trough wants the jug."\n'
)


def _play(story_bytes, cmds):
    from actaea.io import CaptureIO
    from actaea.loader import load as actaea_load
    from actaea.vm import VM
    io = CaptureIO(script=list(cmds) + ["quit", "y"])
    try:
        VM(actaea_load(story_bytes), io).run(max_steps=20_000_000)
    except IndexError:
        pass
    return io.text


def test_pour_fills_the_vessel_not_the_source():
    out = _play(_build(POUR_GAME % "summon.extendedverbs\n"),
                ["pour jug into trough", "fill trough with jug",
                 "fill jug with trough", "spill jug into trough",
                 "pour jug"])
    # Both phrasings reach the VESSEL's handler...
    assert out.count("You pour the jug out into the trough.") == 3
    # ...the inverted fill still speaks the source's own refusal...
    assert "not the other way" in out
    # ...and bare POUR keeps bare fill's meaning (the noun's default arm).
    assert "Nothing here fills the jug." in out


def test_selective_summon_of_fill_keeps_pour():
    # The family is the ACTION (summon.extendedverbs fill), and pour's
    # lines name fill, so a selection that worked before the split keeps
    # working: Hibernated 2 summons exactly this way.
    out = _play(_build(POUR_GAME % "summon.extendedverbs fill\n"),
                ["pour jug into trough"])
    assert "You pour the jug out into the trough." in out
